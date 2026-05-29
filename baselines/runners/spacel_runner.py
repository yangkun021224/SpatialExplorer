#!/usr/bin/env python
"""SPACEL (Splane) baseline runner — runs in `legacy_pyg` conda env.

SPACEL/Splane (Xu et al. 2024, Salas2025 Fig 5h Rank 4). GCN + adversarial
learning for spatial domain identification.

Splane requires CELL-TYPE COMPOSITION input (it is the 2nd stage of the
Spoint→Splane pipeline). For standalone domain detection we build a pseudo
cell-type composition via Leiden clustering, then feed it to Splane via
`add_cell_type_composition(celltype_anno=...)`.

CUDA forced OFF (legacy_pyg torch 1.11 cu102 lacks sm_89 kernels).

Invoke:
    conda run -n legacy_pyg python baselines/runners/spacel_runner.py \
        --dataset dlpfc_151673 --seed 42 --out outputs/baselines/dlpfc_151673/spacel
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

from _common import runner_main, ensure_log_normalized


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import scanpy as sc
    from SPACEL.setting import set_environ_seed
    from SPACEL import Splane

    set_environ_seed(seed)

    adata_s = adata.copy()
    ensure_log_normalized(adata_s)
    sc.pp.highly_variable_genes(adata_s, n_top_genes=3000)
    adata_s = adata_s[:, adata_s.var["highly_variable"]].copy()
    sc.pp.pca(adata_s, n_comps=50)

    # ── Pseudo cell types via KMeans on PCA (composition input for Splane) ──
    # KMeans avoids leidenalg/igraph version issues in legacy_pyg. Use ~2x
    # target domains for cell-type granularity (Splane coarsens into domains).
    from sklearn.cluster import KMeans
    n_ct = max(n_clusters * 2, 12)
    km = KMeans(n_clusters=n_ct, random_state=seed, n_init=10).fit(adata_s.obsm["X_pca"])
    adata_s.obs["pseudo_ct"] = km.labels_.astype(str)
    print(f"[SPACEL] pseudo cell types (KMeans): {n_ct}; target domains K={n_clusters}")

    Splane.utils.add_cell_type_composition(
        adata_s, celltype_anno=adata_s.obs["pseudo_ct"].astype(str).tolist()
    )

    # ── Splane: init → train → identify ──
    splane_model = Splane.init_model(
        [adata_s], n_clusters=n_clusters, use_gpu=False,
        n_neighbors=15, gnn_dropout=0.5, seed=seed,
    )
    splane_model.train(d_l=0.2)
    splane_model.identify_spatial_domain()  # writes adata_s.obs['spatial_domain']

    labels = adata_s.obs["spatial_domain"].astype(str)
    col = "spacel_domains"
    adata.obs[col] = (
        pd.Series(labels.values, index=adata_s.obs_names)
        .reindex(adata.obs_names).fillna("unassigned").astype("category")
    )
    return col, "SPACEL-Splane+KMeans-composition"


if __name__ == "__main__":
    try:
        import SPACEL  # noqa
        ver = getattr(SPACEL, "__version__", "1.1.8")
    except Exception:
        ver = None
    runner_main("spacel", run, tool_version=ver)
