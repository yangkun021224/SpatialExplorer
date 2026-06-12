#!/usr/bin/env python
"""SpaGCN baseline runner for bounded SDD Agent contracts.

Uses the SpaGCN package with xy-only spatial adjacency when histology images are
not present in the bounded h5ad. This is route/output-contract evidence, not a
claim that the full histology-aware SpaGCN benchmark recipe was reproduced.
"""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path
import math

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _common import runner_main


def _spatial_xy(adata):
    if "spatial" in adata.obsm:
        coords = adata.obsm["spatial"]
        return coords[:, 0].astype(float).tolist(), coords[:, 1].astype(float).tolist()
    for x_key, y_key in (("x_pixel", "y_pixel"), ("x", "y"), ("array_row", "array_col")):
        if x_key in adata.obs.columns and y_key in adata.obs.columns:
            return (
                adata.obs[x_key].astype(float).to_numpy().tolist(),
                adata.obs[y_key].astype(float).to_numpy().tolist(),
            )
    raise ValueError("SpaGCN requires spatial coordinates in obsm['spatial'] or obs x/y columns")


def _bounded_num_pcs(n_obs: int, n_vars: int) -> int:
    return max(2, min(50, n_obs - 1, n_vars - 1))


def _find_l_with_fallback(spg, adj, *, fallback: float = 1.0) -> float:
    try:
        l_value = spg.find_l(p=0.5, adj=adj, start=0.5, end=500, sep=1, tol=0.01)
    except Exception as exc:
        print(f"[SpaGCN] find_l failed ({type(exc).__name__}: {exc}); using l={fallback}", file=sys.stderr)
        return fallback
    try:
        l_float = float(l_value)
    except (TypeError, ValueError):
        print(f"[SpaGCN] find_l returned {l_value!r}; using l={fallback}", file=sys.stderr)
        return fallback
    if not math.isfinite(l_float):
        print(f"[SpaGCN] find_l returned non-finite {l_value!r}; using l={fallback}", file=sys.stderr)
        return fallback
    return l_float


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import scanpy as sc
    import torch
    import SpaGCN as spg

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    x, y = _spatial_xy(adata)
    adj = spg.calculate_adj_matrix(x=x, y=y, histology=False)

    adata_sp = adata.copy()
    adata_sp.var_names = [str(name).upper() for name in adata_sp.var_names]
    adata_sp.var["genename"] = adata_sp.var_names.astype(str)
    min_cells = max(1, min(3, adata_sp.n_obs // 20 or 1))
    spg.prefilter_genes(adata_sp, min_cells=min_cells)
    spg.prefilter_specialgenes(adata_sp)
    if adata_sp.n_vars < 2:
        raise ValueError(f"SpaGCN needs at least 2 filtered genes; got {adata_sp.n_vars}")
    sc.pp.normalize_per_cell(adata_sp)
    sc.pp.log1p(adata_sp)

    num_pcs = _bounded_num_pcs(adata_sp.n_obs, adata_sp.n_vars)
    l_value = _find_l_with_fallback(spg, adj)

    try:
        res = spg.search_res(
            adata_sp,
            adj,
            l_value,
            n_clusters,
            start=0.2,
            step=0.1,
            tol=5e-3,
            lr=0.05,
            max_epochs=20,
            r_seed=seed,
            t_seed=seed,
            n_seed=seed,
            max_run=6,
        )
        init = "louvain"
    except Exception as exc:
        print(
            f"[SpaGCN] search_res failed ({type(exc).__name__}: {exc}); using kmeans init",
            file=sys.stderr,
        )
        res = 0.4
        init = "kmeans"

    clf = spg.SpaGCN()
    clf.set_l(l_value)
    clf.train(
        adata_sp,
        adj,
        num_pcs=num_pcs,
        init_spa=True,
        init=init,
        n_clusters=n_clusters if init == "kmeans" else None,
        res=res,
        tol=5e-3,
        lr=0.05,
        max_epochs=200,
    )
    y_pred, _ = clf.predict()

    pred = pd.Series(y_pred.astype(str), index=adata_sp.obs_names)
    if len(pred) != adata.n_obs:
        pred = pred.reindex(adata.obs_names).fillna("unassigned")
    adata.obs["spagcn_domains"] = pred.astype(str).astype("category")
    return "spagcn_domains", f"SpaGCN+xy_adjacency(init={init},pcs={num_pcs})"


if __name__ == "__main__":
    try:
        import SpaGCN

        ver = getattr(SpaGCN, "__version__", None)
    except Exception:
        ver = None
    runner_main("spagcn", run, tool_version=ver)
