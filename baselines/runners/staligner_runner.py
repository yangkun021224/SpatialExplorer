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
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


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

    ensure_log_normalized(adata)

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
