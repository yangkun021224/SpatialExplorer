"""SpaceFlow baseline runner.

Env: legacy_pyg (torch 1.11 + PyG 2.0, py3.8)
"""
from __future__ import annotations

import os
# torch 1.11 cu102 wheels lack kernels for sm_86+ (RTX 4090=sm_89).
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


def run(adata, n_clusters: int, seed: int):
    import os
    import numpy as np
    import pandas as pd
    import scanpy as sc
    from SpaceFlow import SpaceFlow
    import tempfile

    # SpaceFlow's preprocessing_data uses scanpy HVG flavor='cell_ranger' which
    # fails on DLPFC with "Bin edges must be unique". Do preprocessing ourselves
    # with flavor='seurat' (which is robust), then bypass preprocessing_data.
    from _common import ensure_raw_counts
    from sklearn.neighbors import kneighbors_graph
    import scipy.sparse as sps
    try:
        import gudhi  # noqa: F401
        import networkx as nx
    except ImportError:
        gudhi = None  # type: ignore

    adata_raw = ensure_raw_counts(adata)
    adata_raw.var_names_make_unique()
    sc.pp.normalize_total(adata_raw, target_sum=1e4)
    sc.pp.log1p(adata_raw)
    sc.pp.highly_variable_genes(adata_raw, n_top_genes=2000, flavor="seurat", subset=True)
    sc.pp.pca(adata_raw)

    sf = SpaceFlow.SpaceFlow(adata=adata_raw,
                             count_matrix=adata_raw.X.toarray()
                             if hasattr(adata_raw.X, "toarray") else adata_raw.X,
                             spatial_locs=adata_raw.obsm["spatial"])
    # Build graph_alpha-equivalent spatial graph (mirroring SpaceFlow's logic)
    A_knn = kneighbors_graph(adata_raw.obsm["spatial"], n_neighbors=10, mode="distance")
    est_cut = A_knn.sum() / float(A_knn.count_nonzero())
    if gudhi is not None:
        import gudhi as _gd
        spatial_locs_list = adata_raw.obsm["spatial"].tolist()
        n_node = len(spatial_locs_list)
        ac = _gd.AlphaComplex(points=spatial_locs_list)
        st = ac.create_simplex_tree(max_alpha_square=est_cut ** 2)
        g = nx.Graph(); g.add_nodes_from(range(n_node))
        for s in st.get_skeleton(1):
            if len(s[0]) == 2:
                g.add_edge(s[0][0], s[0][1])
        try:
            spatial_graph = nx.to_scipy_sparse_array(g, format="csr")
        except AttributeError:
            spatial_graph = nx.to_scipy_sparse_matrix(g, format="csr")
    else:
        # KNN-symmetrized fallback if gudhi missing
        spatial_graph = (A_knn > 0).astype(float)
        spatial_graph = spatial_graph.maximum(spatial_graph.T)
    sf.adata_preprocessed = adata_raw
    sf.spatial_graph = spatial_graph

    with tempfile.TemporaryDirectory() as tmp:
        emb_path = os.path.join(tmp, "embedding.tsv")
        dom_path = os.path.join(tmp, "domains.tsv")
        # torch 1.11 cu102 wheels don't support sm_86+ GPUs (4090=sm_89);
        # force CPU. Override torch.cuda.is_available so SpaceFlow's hard-coded
        # check returns False and we run on CPU.
        import torch
        _orig_is_avail = torch.cuda.is_available
        torch.cuda.is_available = lambda: False  # type: ignore
        try:
            sf.train(embedding_save_filepath=emb_path,
                     z_dim=50, epochs=1000, lr=1e-3,
                     random_seed=seed, gpu=0,
                     regularization_acceleration=True)
        finally:
            torch.cuda.is_available = _orig_is_avail  # type: ignore

        # SpaceFlow's sf.segmentation() relies on its internal pSM/leidenalg
        # weighted graph, which crashes ("Weight vector not the same size as
        # the number of edges") in this legacy leidenalg build. Use KMeans on
        # the saved embedding — deterministic and matches the SpaceFlow paper's
        # "fixed K" mode.
        from sklearn.cluster import KMeans
        emb = np.loadtxt(emb_path)
        km = KMeans(n_clusters=n_clusters, n_init=20, random_state=seed).fit(emb)
        best_labels = km.labels_
        best_res = "kmeans"

    adata.obs["spaceflow_domains"] = (
        pd.Series(best_labels.astype(str), index=adata.obs_names).astype("category")
    )
    return "spaceflow_domains", f"SpaceFlow+leiden(res={best_res})"


if __name__ == "__main__":
    runner_main("spaceflow", run)
