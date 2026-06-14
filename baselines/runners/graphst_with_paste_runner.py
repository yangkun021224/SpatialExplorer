#!/usr/bin/env python
"""GraphSTwithPASTE baseline runner for iSTBench-style multi-slice SDD.

This follows the local iSTBench `Run_GraphST-PASTE.py` protocol: split a
combined multi-slice AnnData by `obs['slices']`, run PASTE pairwise alignment,
stack slices, train GraphST on the aligned coordinates, and cluster the learned
embedding. It is intentionally separate from plain GraphST.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parent.parent
_SRC = _HERE.parent / "tools_src" / "GraphSTwithPASTE"
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_SRC / "GraphST"))
sys.path.insert(0, str(_SRC / "PASTE" / "src"))

from _common import mclust_via_subprocess, runner_main  # noqa: E402


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "t", "yes", "y"}


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    parsed = int(value)
    if parsed <= 0:
        raise ValueError(f"{name} must be positive, got {value!r}")
    return parsed


def _one_dimensional_counts(x):
    import numpy as np

    arr = x.sum(axis=1)
    return np.asarray(arr).reshape(-1)


def _prepare_graphst_paste_input(adata, *, hvgs: int, run_normalization: bool):
    import scanpy as sc

    adata = adata.copy()
    if "slices" not in adata.obs.columns:
        raise ValueError("GraphSTwithPASTE requires obs['slices']")
    if "spatial" not in adata.obsm:
        raise ValueError("GraphSTwithPASTE requires obsm['spatial']")
    adata.var_names_make_unique()
    adata.obs["data"] = adata.obs["slices"].astype(str)
    adata.obs_names = adata.obs_names.astype(str) + "_" + adata.obs["slices"].astype(str)

    if run_normalization:
        total_counts_per_cell = _one_dimensional_counts(adata.X)
        sc.pp.normalize_total(adata, target_sum=total_counts_per_cell)
        sc.pp.log1p(adata)
        sc.pp.scale(adata, max_value=10)
        sc.pp.highly_variable_genes(adata, n_top_genes=min(hvgs, adata.n_vars))
        adata = adata[:, adata.var["highly_variable"]].copy()
    elif "highly_variable" not in adata.var.columns:
        adata.var["highly_variable"] = True
    return adata


def _paste_stack_slices(adata, *, alpha: float):
    import anndata as ad
    import paste as pst

    slices_values = list(adata.obs["slices"].astype(str).drop_duplicates())
    if len(slices_values) < 2:
        raise ValueError("GraphSTwithPASTE requires at least two slices")
    layer_group = [adata[adata.obs["slices"].astype(str) == slice_id].copy() for slice_id in slices_values]

    pis = []
    for index in range(len(layer_group) - 1):
        first = layer_group[index]
        second = layer_group[index + 1]
        pi0 = pst.match_spots_using_spatial_heuristic(
            first.obsm["spatial"],
            second.obsm["spatial"],
            use_ot=True,
        )
        pis.append(
            pst.pairwise_align(
                first,
                second,
                alpha=alpha,
                G_init=pi0,
                norm=True,
                verbose=False,
                gpu_verbose=False,
            )
        )

    aligned = pst.stack_slices_pairwise(layer_group, pis)
    combined = ad.concat(aligned)
    combined.var = adata.var.copy()
    combined.uns = adata.uns.copy()
    return combined


def _cluster_graphst_embedding(adata, *, n_clusters: int, seed: int) -> str:
    import sys as _sys
    from sklearn.decomposition import PCA
    from GraphST.utils import clustering, refine_label

    method_used = "mclust"
    try:
        pca = PCA(n_components=min(20, adata.obsm["emb"].shape[1]), random_state=seed)
        emb_pca = pca.fit_transform(adata.obsm["emb"].copy())
        labels = mclust_via_subprocess(
            emb_pca,
            list(adata.obs_names),
            n_clusters=n_clusters,
            seed=seed,
            model_name="EEE",
        )
        adata.obs["domain"] = labels.astype(str).values
        adata.obs["domain"] = refine_label(adata, radius=50, key="domain")
    except Exception as exc:
        print(
            f"[GraphSTwithPASTE] mclust failed ({type(exc).__name__}: {exc}); falling back to leiden",
            file=_sys.stderr,
        )
        clustering(
            adata,
            n_clusters,
            method="leiden",
            start=0.1,
            end=2.0,
            increment=0.01,
        )
        method_used = "leiden"
    return method_used


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import torch
    from GraphST import GraphST

    hvgs = _env_int("SE_GRAPHST_PASTE_HVGS", 3000)
    run_normalization = _env_bool("SE_GRAPHST_PASTE_NORMALIZE", True)
    alpha = float(os.environ.get("SE_GRAPHST_PASTE_ALPHA", "0.1"))
    epochs = _env_int("SE_GRAPHST_PASTE_EPOCHS", 600)
    n_threads = _env_int("SE_GRAPHST_PASTE_THREADS", 10)
    device_name = os.environ.get("SE_GRAPHST_PASTE_DEVICE", "")
    device = torch.device(device_name or ("cuda" if torch.cuda.is_available() else "cpu"))
    torch.set_num_threads(n_threads)
    np.random.seed(seed)

    prepared = _prepare_graphst_paste_input(
        adata,
        hvgs=hvgs,
        run_normalization=run_normalization,
    )
    combined = _paste_stack_slices(prepared, alpha=alpha)
    model = GraphST.GraphST(combined, device=device, random_seed=seed, epochs=epochs)
    trained = model.train()
    method_used = _cluster_graphst_embedding(trained, n_clusters=n_clusters, seed=seed)

    pred_col = "graphst_with_paste_domains"
    adata._inplace_subset_obs(slice(None))
    adata.obs_names = trained.obs_names.astype(str)
    adata.obs[pred_col] = trained.obs["domain"].astype(str).astype("category")
    adata.obs["domain"] = adata.obs[pred_col]
    adata.obsm["emb"] = pd.DataFrame(
        trained.obsm["emb"],
        index=trained.obs_names,
    ).reindex(adata.obs_names).to_numpy()
    adata.obsm["X_embedding"] = adata.obsm["emb"]
    if "spatial" in trained.obsm:
        adata.obsm["spatial"] = pd.DataFrame(
            trained.obsm["spatial"],
            index=trained.obs_names,
        ).reindex(adata.obs_names).to_numpy()
    adata.uns["spatial_metadata"] = {
        "benchmark": "istbench",
        "slice_col": "slices",
        "spatial_key": "spatial",
    }
    return pred_col, (
        f"GraphSTwithPASTE+{method_used}"
        f"(alpha={alpha},hvgs={hvgs},normalize={run_normalization},"
        f"epochs={epochs},device={device},threads={n_threads})"
    )


if __name__ == "__main__":
    runner_main("graphst_with_paste", run, tool_version="GraphST+PASTE")
