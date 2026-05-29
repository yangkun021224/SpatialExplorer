"""CellCharter baseline runner.

Env: cellcharter_env (py3.12 + scvi-tools + torchgmm)

Pipeline (mirrors cellcharter README + example notebooks):
  1. scvi-tools VAE for batch correction / dim-reduction → adata.obsm["X_scVI"]
  2. squidpy spatial_neighbors (Delaunay)
  3. cc.gr.remove_long_links + cc.gr.aggregate_neighbors(n_layers=3) → obsm["X_cellcharter"]
  4. cc.tl.Cluster(n_clusters=k).fit(adata, use_rep="X_cellcharter")
  5. write labels to obs["cellcharter_domains"]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import scvi
    import cellcharter as cc
    import squidpy as sq

    scvi.settings.seed = seed
    ensure_log_normalized(adata)

    # scVI needs raw counts in layer "counts"
    if "counts" not in adata.layers:
        if adata.raw is not None:
            adata.layers["counts"] = adata.raw.X.copy()
        else:
            # fall back to expm1 — adata.X is log1p-normalized at this point
            from scipy.sparse import issparse
            if issparse(adata.X):
                tmp = adata.X.copy()
                tmp.data = np.expm1(tmp.data)
                adata.layers["counts"] = tmp
            else:
                adata.layers["counts"] = np.expm1(adata.X)

    # HVG selection on counts (scVI convention)
    import scanpy as sc
    sc.pp.highly_variable_genes(
        adata, n_top_genes=2000, layer="counts",
        flavor="seurat_v3", subset=False,
    )

    scvi.model.SCVI.setup_anndata(
        adata, layer="counts",
        labels_key=None,
    )
    model = scvi.model.SCVI(adata, n_latent=10, n_layers=2)
    model.train(
        max_epochs=50,
        early_stopping=True,
        plan_kwargs={"lr": 1e-3},
        accelerator="gpu" if cc.tl.GaussianMixture is not None else "cpu",
        enable_progress_bar=False,
    )
    adata.obsm["X_scVI"] = model.get_latent_representation()

    # Spatial graph
    sq.gr.spatial_neighbors(adata, coord_type="generic", delaunay=True)
    cc.gr.remove_long_links(adata)
    cc.gr.aggregate_neighbors(adata, n_layers=3, use_rep="X_scVI",
                              out_key="X_cellcharter")

    # GMM cluster
    gmm = cc.tl.Cluster(
        n_clusters=n_clusters, random_state=seed,
        trainer_params={"accelerator": "gpu", "enable_progress_bar": False},
    )
    gmm.fit(adata, use_rep="X_cellcharter")
    labels = gmm.predict(adata, use_rep="X_cellcharter")
    adata.obs["cellcharter_domains"] = (
        np.asarray(labels).astype(str)
    )
    adata.obs["cellcharter_domains"] = adata.obs["cellcharter_domains"].astype("category")
    return "cellcharter_domains", f"CellCharter+GMM(scVI,n_layers=3,k={n_clusters})"


if __name__ == "__main__":
    try:
        import cellcharter as cc
        version = cc.__version__ if hasattr(cc, "__version__") else None
    except Exception:
        version = None
    runner_main("cellcharter", run, tool_version=version)
