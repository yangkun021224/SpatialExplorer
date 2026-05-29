"""CCST baseline runner.

Env: legacy_pyg (torch 1.11 + PyG 2.0, py3.8)

CCST = adjacency from spatial coords + DGI (Deep Graph Infomax) embedding
       + PCA + KMeans clustering with merge step.

Reuses functions from baselines/tools_src/CCST-main/CCST.py directly
(no file I/O dance — we construct adj in-memory and call the helpers).
"""
from __future__ import annotations

import os
# torch 1.11 cu102 wheels lack kernels for sm_86+ (RTX 4090=sm_89). Block CUDA
# at process startup so PyG default-device hooks can't pick up CUDA tensors.
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main

_CCST_SRC = (Path(__file__).resolve().parent.parent
             / "tools_src" / "CCST-main")
sys.path.insert(0, str(_CCST_SRC))


def run(adata, n_clusters: int, seed: int):
    import os
    import numpy as np
    import pandas as pd
    import scanpy as sc
    import scipy.linalg
    from scipy import sparse as sp
    import torch

    ensure_log_normalized(adata)

    # HVG selection — CCST runs on dense expression matrix
    sc.pp.highly_variable_genes(adata, n_top_genes=2000, flavor="seurat")
    X = adata[:, adata.var.highly_variable].X
    if sp.issparse(X):
        X = X.toarray()

    coords = np.asarray(adata.obsm["spatial"])
    n = coords.shape[0]

    # Build kNN-style adjacency with normalization
    from sklearn.neighbors import NearestNeighbors
    nbr = NearestNeighbors(n_neighbors=8).fit(coords)
    _, idx = nbr.kneighbors(coords)
    rows = np.repeat(np.arange(n), 8)
    cols = idx.flatten()
    data = np.ones_like(rows, dtype=np.float32)
    adj = sp.coo_matrix((data, (rows, cols)), shape=(n, n))
    adj = adj.maximum(adj.T).tocsr()
    # Normalize adjacency with self-loop
    adj_with_self = adj + sp.eye(n)
    deg = np.array(adj_with_self.sum(axis=1)).flatten()
    deg_inv_sqrt = sp.diags(1.0 / np.sqrt(deg))
    lambda_I = 0.3
    adj_norm = (deg_inv_sqrt @ adj_with_self @ deg_inv_sqrt).tocoo()

    # Build PyG graph
    from torch_geometric.data import Data
    edge_index = torch.tensor(np.vstack([adj_norm.row, adj_norm.col]),
                              dtype=torch.long)
    edge_attr = torch.tensor(adj_norm.data, dtype=torch.float)
    g = Data(x=torch.tensor(X, dtype=torch.float),
             edge_index=edge_index, edge_attr=edge_attr)

    # DGI training
    from torch_geometric.nn import DeepGraphInfomax
    import torch.nn as nn
    import CCST as ccst_mod  # type: ignore  # CCST.py top-level

    Encoder = ccst_mod.Encoder
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    def corruption(data):
        x = data.x[torch.randperm(data.x.size(0))]
        return ccst_mod.my_data(x, data.edge_index, data.edge_attr) \
            if hasattr(ccst_mod, "my_data") else \
            Data(x=x, edge_index=data.edge_index, edge_attr=data.edge_attr)

    hidden = 256
    # torch 1.11 cu102 wheels in legacy_pyg lack kernels for sm_86+ (RTX 4090 = sm_89);
    # force CPU even if CUDA is available.
    device = torch.device("cpu")
    DGI_model = DeepGraphInfomax(
        hidden_channels=hidden,
        encoder=Encoder(in_channels=X.shape[1], hidden_channels=hidden),
        summary=lambda z, *_: torch.sigmoid(z.mean(dim=0)),
        corruption=corruption,
    ).to(device)
    optimizer = torch.optim.Adam(DGI_model.parameters(), lr=1e-6)
    g = g.to(device)

    epochs = 2000
    for ep in range(epochs):
        DGI_model.train()
        optimizer.zero_grad()
        pos_z, neg_z, summary = DGI_model(g)
        loss = DGI_model.loss(pos_z, neg_z, summary)
        loss.backward()
        optimizer.step()
        if (ep + 1) % 500 == 0:
            print(f"[CCST] epoch {ep+1}/{epochs}: loss={loss.item():.4f}")

    DGI_model.eval()
    with torch.no_grad():
        Z, _, _ = DGI_model(g)
    Z = Z.cpu().numpy()

    # PCA + KMeans
    from sklearn.decomposition import PCA
    from sklearn.cluster import KMeans
    Z_pca = PCA(n_components=min(50, Z.shape[1])).fit_transform(Z)
    km = KMeans(n_clusters=n_clusters, n_init=20, random_state=seed).fit(Z_pca)
    labels = km.labels_.astype(str)

    adata.obs["ccst_domains"] = pd.Series(
        labels, index=adata.obs_names
    ).astype("category")
    return "ccst_domains", f"CCST+DGI+KMeans(k={n_clusters},lambda_I={lambda_I})"


if __name__ == "__main__":
    runner_main("ccst", run)
