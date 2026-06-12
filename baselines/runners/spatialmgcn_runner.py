#!/usr/bin/env python
"""Spatial-MGCN baseline runner — runs in `legacy_pyg` conda env.

Spatial-MGCN (Wang et al. 2023, NAR/iMeta benchmark). Multi-view GCN
(feature graph + spatial graph) + ZINB decoder. Replicates the upstream
DLPFC_test.py workflow inline (config: k=14, radius=560, 200 epochs,
nhid 128/64, alpha=1 beta=10 gamma=0.1).

CUDA forced OFF (legacy_pyg torch 1.11 cu102 lacks sm_89 kernels for RTX 4090).

Invoke:
    conda run -n legacy_pyg python baselines/runners/spatialmgcn_runner.py \
        --dataset dlpfc_151673 --seed 42 --out outputs/baselines/dlpfc_151673/spatialmgcn
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
_SRC = _HERE.parent / "tools_src" / "Spatial-MGCN-master" / "Spatial-MGCN"
sys.path.insert(0, str(_SRC))

from _common import runner_main, ensure_raw_counts, mclust_via_subprocess


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import scanpy as sc
    import scipy.sparse as sp
    import torch
    import torch.optim as optim
    from scipy.sparse import issparse

    import utils as smgcn_utils
    from utils import (
        features_construct_graph, spatial_construct_graph1,
        normalize_sparse_matrix, sparse_mx_to_torch_sparse_tensor,
        regularization_loss, consistency_loss, ZINB,
    )
    from models import Spatial_MGCN

    torch.manual_seed(seed); np.random.seed(seed)

    # ── Preprocess (upstream normalize: filter, HVG seurat_v3 3000, scale) ──
    adata_m = ensure_raw_counts(adata)
    min_cells = min(100, max(1, int(adata_m.n_obs // 2)))
    sc.pp.filter_genes(adata_m, min_cells=min_cells)
    try:
        sc.pp.highly_variable_genes(adata_m, flavor="seurat_v3", n_top_genes=min(3000, adata_m.n_vars))
    except Exception as e:
        print(
            f"[Spatial-MGCN] seurat_v3 HVG failed ({type(e).__name__}: {e}); "
            "falling back to seurat HVG",
            file=sys.stderr,
        )
        sc.pp.highly_variable_genes(adata_m, flavor="seurat", n_top_genes=min(3000, adata_m.n_vars))
    if "highly_variable" in adata_m.var and bool(adata_m.var["highly_variable"].any()):
        adata_m = adata_m[:, adata_m.var["highly_variable"]].copy()
    sc.pp.normalize_total(adata_m, target_sum=1e4)
    sc.pp.log1p(adata_m)
    sc.pp.scale(adata_m, zero_center=False, max_value=10)

    X = adata_m.X
    X = X.toarray() if issparse(X) else np.asarray(X)
    features = torch.FloatTensor(X)
    fdim = X.shape[1]

    # ── Build feature + spatial graphs ──
    # spatial_construct_graph1 reads coords from adata.obsm['spatial'] or obs
    if "spatial" not in adata_m.obsm:
        for cx, cy in [("x_centroid", "y_centroid"), ("array_row", "array_col")]:
            if cx in adata_m.obs and cy in adata_m.obs:
                adata_m.obsm["spatial"] = adata_m.obs[[cx, cy]].to_numpy(dtype=float)
                break
    fadj = features_construct_graph(X, k=14)
    sadj, graph_nei, graph_neg = spatial_construct_graph1(adata_m, radius=560)

    nfadj = sparse_mx_to_torch_sparse_tensor(
        normalize_sparse_matrix(fadj + sp.eye(fadj.shape[0])))
    nsadj = sparse_mx_to_torch_sparse_tensor(
        normalize_sparse_matrix(sadj + sp.eye(sadj.shape[0])))
    graph_nei = torch.LongTensor(np.asarray(graph_nei))
    graph_neg = torch.LongTensor(np.asarray(graph_neg))

    # ── Model + train (CPU) ──
    model = Spatial_MGCN(nfeat=fdim, nhid1=128, nhid2=64, dropout=0.0)
    optimizer = optim.Adam(model.parameters(), lr=0.001, weight_decay=5e-4)
    alpha, beta, gamma, epochs = 1.0, 10.0, 0.1, 200

    print(f"[Spatial-MGCN] n_obs={X.shape[0]}, fdim={fdim}, K={n_clusters}, epochs={epochs} (CPU)")
    model.train()
    emb = None
    for ep in range(epochs):
        optimizer.zero_grad()
        com1, com2, emb, pi, disp, mean = model(features, nsadj, nfadj)
        zinb_loss = ZINB(pi, theta=disp, ridge_lambda=0).loss(features, mean, mean=True)
        reg_loss = regularization_loss(emb, graph_nei, graph_neg)
        con_loss = consistency_loss(com1, com2)
        loss = alpha * zinb_loss + beta * con_loss + gamma * reg_loss
        loss.backward()
        optimizer.step()
        if ep % 50 == 0:
            print(f"  epoch {ep}: loss={float(loss):.4f}")

    emb_np = pd.DataFrame(emb.cpu().detach().numpy()).fillna(0).values.astype(np.float64)

    # ── Cluster via mclust (repo standard) → fallback KMeans ──
    method_used = "mclust"
    try:
        labels = mclust_via_subprocess(
            emb_np, list(adata_m.obs_names), n_clusters, seed, model_name="EEE")
        labels = labels.astype(int).astype(str)
        labels = pd.Series(labels.values, index=adata_m.obs_names)
    except Exception as e:
        print(f"[Spatial-MGCN] mclust failed ({type(e).__name__}); KMeans", file=sys.stderr)
        from sklearn.cluster import KMeans
        km = KMeans(n_clusters=n_clusters, random_state=seed, n_init=10).fit(emb_np)
        labels = pd.Series(km.labels_.astype(str), index=adata_m.obs_names)
        method_used = "kmeans"

    col = "spatialmgcn_domains"
    adata.obs[col] = (
        labels.reindex(adata.obs_names).fillna("unassigned").astype("category"))
    return col, f"Spatial-MGCN+{method_used}"


if __name__ == "__main__":
    runner_main("spatialmgcn", run, tool_version="Spatial-MGCN")
