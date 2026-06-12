#!/usr/bin/env python
"""STAGATE_pyG baseline runner — paper-faithful, runs in `spatial-explorer` venv.

STAGATE + mclust (R). Visium → Radius(150, fallback 200 if low degree),
non-Visium → KNN(k=6). 1000 epochs, hidden=[512,30], lr=0.001.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _common import runner_main, ensure_raw_counts, mclust_via_subprocess


def run(adata, n_clusters: int, seed: int):
    import scanpy as sc
    import torch
    import pandas as pd
    import STAGATE_pyG

    # Match the standalone baseline path: select HVGs on raw counts, then
    # normalize/log1p for STAGATE. Running all 33k genes on large multi-slice
    # DLPFC is both memory-heavy and less faithful to the STAGATE tutorial.
    adata_st = ensure_raw_counts(adata)
    sc.pp.filter_genes(adata_st, min_cells=1)
    if adata_st.n_vars > 3000:
        try:
            sc.pp.highly_variable_genes(
                adata_st, n_top_genes=3000, flavor="seurat_v3"
            )
            if "highly_variable" in adata_st.var:
                adata_st = adata_st[:, adata_st.var["highly_variable"]].copy()
        except Exception as e:
            print(
                f"[STAGATE] HVG (seurat_v3 on raw) failed "
                f"({type(e).__name__}: {e}); using all filtered genes",
                file=sys.stderr,
            )
    sc.pp.normalize_total(adata_st, target_sum=1e4)
    sc.pp.log1p(adata_st)

    is_visium = "spatial" in adata.uns and any(
        isinstance(v, dict) and "images" in v
        for v in adata.uns.get("spatial", {}).values()
    )
    if is_visium:
        STAGATE_pyG.Cal_Spatial_Net(adata_st, rad_cutoff=150, model="Radius", verbose=True)
        mean_deg = float(adata_st.uns["Spatial_Net"].shape[0]) / float(adata_st.n_obs)
        if mean_deg < 3:
            STAGATE_pyG.Cal_Spatial_Net(adata_st, rad_cutoff=200, model="Radius", verbose=True)
    else:
        STAGATE_pyG.Cal_Spatial_Net(adata_st, k_cutoff=6, model="KNN", verbose=True)
    STAGATE_pyG.Stats_Spatial_Net(adata_st)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[STAGATE] device={device}, n_obs={adata_st.n_obs}, "
          f"n_vars={adata_st.n_vars}, n_clusters={n_clusters}")
    adata_st = STAGATE_pyG.train_STAGATE(
        adata_st, hidden_dims=[512, 30], n_epochs=1000, lr=0.001,
        key_added="STAGATE", random_seed=seed, device=device, verbose=True,
    )

    method_used = "mclust_subprocess"
    try:
        labels = mclust_via_subprocess(
            adata_st.obsm["STAGATE"], list(adata_st.obs_names),
            n_clusters=n_clusters, seed=seed, model_name="EEE",
        )
    except Exception as e:
        print(f"[STAGATE] mclust failed ({type(e).__name__}: {e}); "
              f"falling back to leiden", file=sys.stderr)
        sc.pp.neighbors(adata_st, use_rep="STAGATE", n_neighbors=15)
        best, best_diff = None, None
        for res in [0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 0.7, 1.0]:
            sc.tl.leiden(adata_st, resolution=res, key_added="_tmp")
            n = adata_st.obs["_tmp"].nunique()
            diff = abs(n - n_clusters)
            if best_diff is None or diff < best_diff:
                best, best_diff = adata_st.obs["_tmp"].copy(), diff
            if n == n_clusters:
                break
        labels = best
        method_used = "leiden"

    adata.obs["stagate_domains"] = (
        pd.Series(labels.astype(str).values, index=adata_st.obs_names)
        .reindex(adata.obs_names).fillna("unassigned").astype("category")
    )
    return "stagate_domains", f"STAGATE+{method_used}"


if __name__ == "__main__":
    try:
        import STAGATE_pyG
        ver = getattr(STAGATE_pyG, "__version__", None)
    except Exception:
        ver = None
    runner_main("stagate", run, tool_version=ver)
