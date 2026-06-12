#!/usr/bin/env python
"""stLearn bounded SDD runner.

The full stSME workflow uses tissue image tiling and feature extraction. Bounded
Agent h5ad contracts usually do not retain histology assets, so this runner uses
stLearn preprocessing, PCA, and k-means clustering without image-derived SME.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _common import runner_main


def _bounded_n_comps(n_obs: int, n_vars: int) -> int:
    return max(2, min(30, n_obs - 1, n_vars - 1))


def run(adata, n_clusters: int, seed: int):
    import pandas as pd
    import stlearn as st

    data = adata.copy()
    min_cells = max(1, min(3, data.n_obs // 20 or 1))
    st.pp.filter_genes(data, min_cells=min_cells)
    if data.n_vars < 2:
        raise ValueError(f"stLearn needs at least 2 filtered genes; got {data.n_vars}")
    st.pp.normalize_total(data)
    st.pp.log1p(data)
    n_comps = _bounded_n_comps(data.n_obs, data.n_vars)
    st.em.run_pca(data, n_comps=n_comps, random_state=seed)
    st.tl.clustering.kmeans(
        data,
        n_clusters=n_clusters,
        use_data="X_pca",
        random_state=seed,
        key_added="_stlearn_kmeans",
    )

    labels = pd.Series(
        data.obs["_stlearn_kmeans"].astype(str).values,
        index=data.obs_names,
    ).reindex(adata.obs_names).fillna("unassigned")
    adata.obs["stlearn_domains"] = labels.astype(str).astype("category")
    return "stlearn_domains", f"stLearn+PCA+kmeans(no_image,n_comps={n_comps})"


if __name__ == "__main__":
    try:
        import stlearn

        ver = getattr(stlearn, "__version__", None)
    except Exception:
        ver = None
    runner_main("stlearn", run, tool_version=ver)
