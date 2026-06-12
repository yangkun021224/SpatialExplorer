"""SEDR baseline runner.

Env: modern_pyg (torch 2.1 + PyG 2.4, py3.10)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import scanpy as sc
    import torch
    import SEDR

    SEDR.utils_func.fix_seed(seed) if hasattr(SEDR, "utils_func") else None

    # ensure raw counts (sedr's adata_preprocess expects raw, runs HVG + scale + PCA)
    from _common import ensure_raw_counts
    from scipy.sparse import csr_matrix, issparse
    adata_raw = ensure_raw_counts(adata)
    if not issparse(adata_raw.X):
        adata_raw.X = csr_matrix(adata_raw.X)
    pca_n_comps = max(1, min(200, adata_raw.n_obs - 1, adata_raw.n_vars - 1))
    if pca_n_comps < 200:
        print(
            f"[SEDR] reducing PCA components 200 -> {pca_n_comps} "
            f"(n_obs={adata_raw.n_obs}, n_vars={adata_raw.n_vars})"
        )
    adata_pp = SEDR.adata_preprocess(
        adata_raw, min_cells=5, pca_n_comps=pca_n_comps,
    )
    # adata_pp now has obsm['X_pca'] of shape (n, 200)
    feat = adata_pp.obsm["X_pca"]  # numpy ndarray

    graph_dict = SEDR.graph_construction(adata, 12)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    sedr_net = SEDR.Sedr(feat, graph_dict, mode="clustering", device=device)
    sedr_net.train_with_dec(N=1)
    sedr_feat, _, _, _ = sedr_net.process()
    adata.obsm["SEDR"] = sedr_feat

    # Cluster: leiden resolution sweep on the SEDR embedding (SEDR's bundled
    # mclust_R hardcodes a stale R path /scbio4/tools/R/..., not portable;
    # its bundled leiden has bugs too — sc.pp.neighbor typo + missing use_rep).
    sc.pp.neighbors(adata, use_rep="SEDR", n_neighbors=15, random_state=seed)
    best_res, best_diff, best_labels = 0.5, 1e9, None
    for res in np.arange(0.1, 2.0, 0.05):
        sc.tl.leiden(adata, resolution=float(res), random_state=seed,
                     key_added="_sedr_leiden")
        n_obs_cl = int(adata.obs["_sedr_leiden"].nunique())
        diff = abs(n_obs_cl - n_clusters)
        if diff < best_diff:
            best_diff = diff
            best_res = float(res)
            best_labels = adata.obs["_sedr_leiden"].astype(str).values.copy()
        if n_obs_cl == n_clusters:
            break

    adata.obs["sedr_domains"] = pd.Series(
        best_labels, index=adata.obs_names,
    ).astype("category")
    return "sedr_domains", f"SEDR+leiden(res={best_res:.2f})"


if __name__ == "__main__":
    runner_main("sedr", run)
