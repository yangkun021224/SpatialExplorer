"""conST baseline runner.

Env: legacy_pyg (torch 1.11 + PyG 2.0, py3.8)

Two-stage training: pretraining (DGI-like) + major training (DEC + contrastive).
"""
from __future__ import annotations

import os
# torch 1.11 cu102 wheels lack kernels for sm_86+ (RTX 4090=sm_89).
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main

_CONST_SRC = (Path(__file__).resolve().parent.parent
              / "tools_src" / "conST-main")
sys.path.insert(0, str(_CONST_SRC))


def _const_params(seed: int, cell_num: int, n_clusters: int):
    ns = argparse.Namespace(
        k=10, knn_distanceType="euclidean", epochs=200, cell_feat_dim=300,
        feat_hidden1=100, feat_hidden2=20, gcn_hidden1=32, gcn_hidden2=8,
        p_drop=0.2, use_img=False, img_w=0.1, use_pretrained=False,
        using_mask=False, feat_w=10.0, gcn_w=0.1, dec_kl_w=10.0,
        gcn_lr=0.01, gcn_decay=0.01, dec_cluster_n=n_clusters,
        dec_interval=20, dec_tol=0.0, seed=seed, beta=100,
        cont_l2l=0.3, cont_l2c=0.1, cont_l2g=0.1,
        edge_drop_p1=0.1, edge_drop_p2=0.1, node_drop_p1=0.2, node_drop_p2=0.3,
        eval_resolution=1, eval_graph_n=20,
        cell_num=cell_num,
    )
    import torch
    # torch 1.11 cu102 wheels in legacy_pyg don't ship kernels for sm_86+
    # (RTX 4090 = sm_89). Force CPU even if CUDA is reportedly available.
    ns.device = torch.device("cpu")
    return ns


def _bounded_cell_feat_dim(n_obs: int, n_vars: int, requested: int = 300) -> int:
    return max(2, min(requested, n_obs - 1, n_vars - 1))


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import scanpy as sc
    from src.graph_func import graph_construction
    from src.utils_func import adata_preprocess
    from src.training import conST_training
    from sklearn.cluster import KMeans

    ensure_log_normalized(adata)
    params = _const_params(seed, adata.n_obs, n_clusters)
    params.cell_feat_dim = _bounded_cell_feat_dim(adata.n_obs, adata.n_vars, params.cell_feat_dim)
    adata_X = adata_preprocess(adata, min_cells=5, pca_n_comps=params.cell_feat_dim)
    graph_dict = graph_construction(adata.obsm["spatial"], adata.n_obs, params)
    params.cell_num = adata.n_obs

    conST_net = conST_training(adata_X, graph_dict, params, n_clusters)
    conST_net.pretraining()
    conST_net.major_training()
    emb = conST_net.get_embedding()

    # Final KMeans on learned embedding to hit n_clusters exactly
    km = KMeans(n_clusters=n_clusters, n_init=20, random_state=seed).fit(emb)
    labels = km.labels_.astype(str)

    adata.obs["const_domains"] = pd.Series(
        labels, index=adata.obs_names
    ).astype("category")
    return "const_domains", f"conST+KMeans(k={n_clusters})"


if __name__ == "__main__":
    runner_main("const", run)
