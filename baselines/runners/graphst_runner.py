#!/usr/bin/env python
"""GraphST baseline runner — paper-faithful, runs in `spatial-explorer` venv.

GraphST + mclust (refinement=True). Falls back to leiden if mclust unavailable
(R/mclust not installed in the venv). Same pattern as scripts/run_baseline.py
but using the standalone _dataset_loader (no run_agent dependency).

Invoke from the orchestrator:
    /home/indulge/envs/spatial-explorer/bin/python \
        baselines/runners/graphst_runner.py --dataset dlpfc_151673 \
        --seed 42 --out outputs/baselines/dlpfc_151673/graphst
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Local imports
_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _common import (
    runner_main, ensure_raw_counts, mclust_via_subprocess,
)


def run(adata, n_clusters: int, seed: int):
    import scanpy as sc
    import torch
    import pandas as pd
    from GraphST import GraphST
    from GraphST.utils import clustering

    adata_gst = ensure_raw_counts(adata)
    sc.pp.filter_genes(adata_gst, min_cells=50)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[GraphST] device={device}, n_obs={adata_gst.n_obs}, "
          f"n_vars={adata_gst.n_vars}, n_clusters={n_clusters}")
    model = GraphST.GraphST(adata=adata_gst, device=device, random_seed=seed)
    adata_gst = model.train()
    if "emb" in adata_gst.obsm:
        adata.obsm["emb"] = pd.DataFrame(
            adata_gst.obsm["emb"],
            index=adata_gst.obs_names,
        ).reindex(adata.obs_names).to_numpy()

    method_used = "mclust"
    try:
        # GraphST's packaged mclust path uses rpy2 and is unreliable in the
        # host venv. Use the same r_spatial subprocess bridge as
        # scripts/run_baseline.py so standalone and unified baselines agree.
        from sklearn.decomposition import PCA
        from GraphST.utils import refine_label

        pca = PCA(n_components=20, random_state=seed)
        adata_gst.obsm["emb_pca"] = pca.fit_transform(
            adata_gst.obsm["emb"].copy()
        )
        labels_series = mclust_via_subprocess(
            adata_gst.obsm["emb_pca"],
            list(adata_gst.obs_names),
            n_clusters=n_clusters,
            seed=seed,
            model_name="EEE",
        )
        adata_gst.obs["domain"] = labels_series.astype(str).values
        adata_gst.obs["domain"] = refine_label(
            adata_gst, radius=50, key="domain"
        )
    except Exception as e:
        print(f"[GraphST] mclust failed ({type(e).__name__}: {e}); "
              f"falling back to leiden", file=sys.stderr)
        clustering(adata_gst, n_clusters=n_clusters, radius=50,
                   method="leiden", refinement=True)
        method_used = "leiden"

    labels = pd.Series(
        adata_gst.obs["domain"].astype(str).values,
        index=adata_gst.obs_names,
    ).reindex(adata.obs_names).fillna("unassigned").astype("category")
    adata.obs["graphst_domains"] = labels
    return "graphst_domains", f"GraphST+{method_used}"


if __name__ == "__main__":
    try:
        import GraphST
        ver = getattr(GraphST, "__version__", None)
    except Exception:
        ver = None
    runner_main("graphst", run, tool_version=ver)
