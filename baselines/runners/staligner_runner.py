"""STAligner baseline runner.

Env: modern_pyg (torch 2.1 + PyG 2.4, py3.10)

For single-slice use, STAligner reduces to the STAGATE training loop +
mclust (no MNN landmark step needed).
"""
from __future__ import annotations

import os
# WSL2 + torch 2.1 cu121 + STAGATE backward at epoch ~996/1000 reproducibly
# crashes with "handle_0 INTERNAL ASSERT FAILED at ../c10/cuda/driver_api.cpp:15".
# Forcing CPU sidesteps the driver assert; ~7-10 min on DLPFC.
if os.environ.get("SE_STALIGNER_ALLOW_CUDA", "").strip().lower() not in {"1", "true", "t", "yes", "y"}:
    os.environ["CUDA_VISIBLE_DEVICES"] = ""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, mclust_via_subprocess, runner_main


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


def _is_istbench_multislice(adata) -> bool:
    spatial_meta = adata.uns.get("spatial_metadata", {}) or {}
    return bool(
        str(spatial_meta.get("benchmark", "")).lower() == "istbench"
        and "slices" in adata.obs.columns
        and adata.obs["slices"].nunique(dropna=False) > 1
        and "original_domain" in adata.obs.columns
        and "spatial" in adata.obsm
    )


def _sort_slice_ids(values) -> list[str]:
    slice_ids = [str(value) for value in values]
    if all(value.isdigit() for value in slice_ids):
        return sorted(slice_ids, key=lambda value: int(value))
    return sorted(slice_ids)


def _staligner_device(torch_module):
    requested = os.environ.get("SE_STALIGNER_DEVICE", "").strip()
    if requested:
        return torch_module.device(requested)
    return torch_module.device("cuda" if torch_module.cuda.is_available() else "cpu")


def _cluster_embedding_with_mclust(adata, *, key: str, n_clusters: int, seed: int) -> str:
    import sys as _sys
    import scanpy as sc

    method = "mclust"
    try:
        labels = mclust_via_subprocess(
            adata.obsm[key],
            list(adata.obs_names),
            n_clusters=n_clusters,
            seed=seed,
            model_name="EEE",
        )
        adata.obs["mclust"] = labels.astype(str).values
    except Exception as exc:
        print(
            f"[STAligner] mclust failed ({type(exc).__name__}: {exc}); falling back to leiden",
            file=_sys.stderr,
        )
        sc.pp.neighbors(adata, use_rep=key, n_neighbors=15)
        sc.tl.leiden(adata, resolution=0.5, key_added="mclust", random_state=seed)
        method = "leiden"
    adata.obs["mclust"] = adata.obs["mclust"].astype(str).astype("category")
    return method


def _copy_trained_istbench_to_output(adata, trained, pred_col: str) -> None:
    import pandas as pd

    trained.uns.pop("edgeList", None)
    adata.obs = trained.obs.copy()
    for key in ("STAligner", "X_embedding", "spatial"):
        if key in trained.obsm:
            adata.obsm[key] = pd.DataFrame(
                trained.obsm[key],
                index=trained.obs_names,
            ).reindex(adata.obs_names).to_numpy()
    adata.obs[pred_col] = trained.obs[pred_col].astype(str).astype("category")
    adata.obs["domain"] = adata.obs[pred_col]
    adata.uns["spatial_metadata"] = {
        "benchmark": "istbench",
        "slice_col": "slices",
        "spatial_key": "spatial",
    }


def _run_istbench_multislice(adata, n_clusters: int, seed: int):
    """Mirror iSTBench Benchmark/RunModel/Run_STAligner.py for one sample group."""
    import anndata as ad
    import numpy as np
    import scanpy as sc
    import scipy.sparse as sp
    import torch
    import STAligner

    hvgs = _env_int("SE_STALIGNER_HVGS", 5000)
    radius = _env_int("SE_STALIGNER_RADIUS", 150)
    n_epochs = _env_int("SE_STALIGNER_EPOCHS", 1000)
    knn_neigh = _env_int("SE_STALIGNER_KNN_NEIGH", 50)
    run_normalization = _env_bool("SE_STALIGNER_NORMALIZE", True)
    device = _staligner_device(torch)

    np.random.seed(seed)
    slice_ids = _sort_slice_ids(adata.obs["slices"].astype(str).drop_duplicates().tolist())
    batch_list = []
    adj_list = []
    for slice_id in slice_ids:
        slice_adata = adata[adata.obs["slices"].astype(str) == slice_id].copy()
        slice_adata.var_names_make_unique(join="++")
        slice_adata.obs_names = slice_adata.obs_names.astype(str) + "_" + slice_id
        slice_adata.X = sp.csr_matrix(slice_adata.X)
        STAligner.Cal_Spatial_Net(slice_adata, rad_cutoff=radius)

        if run_normalization:
            sc.pp.highly_variable_genes(
                slice_adata,
                flavor="seurat_v3",
                n_top_genes=min(hvgs, slice_adata.n_vars),
            )
            sc.pp.normalize_total(slice_adata, target_sum=1e4)
            sc.pp.log1p(slice_adata)
            slice_adata = slice_adata[:, slice_adata.var["highly_variable"]].copy()

        adj_list.append(slice_adata.uns["adj"])
        batch_list.append(slice_adata)

    trained = ad.concat(batch_list, label="slice_name", keys=slice_ids)
    trained.obs["batch_name"] = trained.obs["slice_name"].astype("category")
    adj_concat = sp.block_diag(adj_list, format="coo")
    trained.uns["edgeList"] = (adj_concat.row, adj_concat.col)

    trained = STAligner.train_STAligner(
        trained,
        verbose=True,
        knn_neigh=knn_neigh,
        n_epochs=n_epochs,
        random_seed=seed,
        device=device,
    )
    cluster_method = _cluster_embedding_with_mclust(
        trained,
        key="STAligner",
        n_clusters=n_clusters,
        seed=seed,
    )

    pred_col = "staligner_domains"
    trained.obs[pred_col] = trained.obs["mclust"].astype(str).astype("category")
    trained.obs["predicted_domain"] = trained.obs[pred_col]
    trained.obsm["X_embedding"] = trained.obsm["STAligner"]
    _copy_trained_istbench_to_output(adata, trained, pred_col)
    return pred_col, (
        f"STAligner+iSTBench_{cluster_method}"
        f"(hvgs={hvgs},normalize={run_normalization},radius={radius},"
        f"knn_neigh={knn_neigh},epochs={n_epochs},device={device},"
        f"slice_order={','.join(slice_ids)})"
    )


def run(adata, n_clusters: int, seed: int):
    import scanpy as sc
    import torch
    import numpy as np
    import scipy.sparse as sp
    import STAligner
    # STAligner upstream uses Transfer_pytorch_Data without importing it;
    # inject one inline (same logic as STAGATE_pyG.utils.Transfer_pytorch_Data).
    from torch_geometric.data import Data as _PygData
    import STAligner.train_STAligner as _stl_train
    def _Transfer_pytorch_Data(adata_in):
        G_df = adata_in.uns["Spatial_Net"].copy()
        cells = np.array(adata_in.obs_names)
        cells_id_tran = dict(zip(cells, range(cells.shape[0])))
        G_df["Cell1"] = G_df["Cell1"].map(cells_id_tran)
        G_df["Cell2"] = G_df["Cell2"].map(cells_id_tran)
        G = sp.coo_matrix(
            (np.ones(G_df.shape[0]), (G_df["Cell1"], G_df["Cell2"])),
            shape=(adata_in.n_obs, adata_in.n_obs))
        G = G + sp.eye(G.shape[0])
        edgeList = np.nonzero(G)
        x = adata_in.X.todense() if not isinstance(adata_in.X, np.ndarray) else adata_in.X
        return _PygData(
            edge_index=torch.LongTensor(np.array([edgeList[0], edgeList[1]])),
            x=torch.FloatTensor(x),
        )
    _stl_train.Transfer_pytorch_Data = _Transfer_pytorch_Data
    from STAligner.train_STAligner import train_STAGATE
    # Belt-and-suspenders: also stick it into the function's globals.
    train_STAGATE.__globals__["Transfer_pytorch_Data"] = _Transfer_pytorch_Data
    # STAligner upstream bug: train_STAGATE references `save_loss` in body
    # without declaring it in signature. Inject as module-level False.
    train_STAGATE.__globals__.setdefault("save_loss", False)
    from STAligner import ST_utils

    if _is_istbench_multislice(adata):
        return _run_istbench_multislice(adata, n_clusters, seed)

    ensure_log_normalized(adata)
    # Cal_Spatial_Net calls adata.X.toarray(); a dense X (e.g. after normalisation) has no such method.
    if not sp.issparse(adata.X):
        adata.X = sp.csr_matrix(adata.X)

    STAligner.Cal_Spatial_Net(adata, rad_cutoff=150)
    mean_deg = float(adata.uns["Spatial_Net"].shape[0]) / float(adata.n_obs) \
        if "Spatial_Net" in adata.uns else 0
    if mean_deg < 3:
        STAligner.Cal_Spatial_Net(adata, rad_cutoff=200)

    sc.pp.highly_variable_genes(adata, flavor="seurat_v3", n_top_genes=5000)
    adata_hv = adata[:, adata.var["highly_variable"]].copy()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    adata_hv = train_STAGATE(adata_hv, hidden_dims=[512, 30],
                              n_epochs=1000, lr=1e-3,
                              random_seed=seed, device=device,
                              key_added="STAligner")
    adata.obsm["STAligner"] = adata_hv.obsm["STAligner"]

    method = "mclust"
    try:
        ST_utils.mclust_R(adata, num_cluster=n_clusters,
                          used_obsm="STAligner", random_seed=seed)
        labels = adata.obs["mclust"]
    except Exception as e:
        print(f"[STAligner] mclust failed ({e}); fallback to leiden")
        sc.pp.neighbors(adata, use_rep="STAligner", n_neighbors=15)
        sc.tl.leiden(adata, resolution=0.5, key_added="mclust",
                     random_state=seed)
        labels = adata.obs["mclust"]
        method = "leiden"

    adata.obs["staligner_domains"] = labels.astype(str).astype("category")
    return "staligner_domains", f"STAligner+{method}"


if __name__ == "__main__":
    runner_main("staligner", run)
