"""DeepST baseline runner.

Env: modern_pyg (torch 2.1 + PyG 2.4, py3.10)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


def run(adata, n_clusters: int, seed: int):
    import deepstkit as dt
    import torch

    ensure_log_normalized(adata)

    use_gpu = torch.cuda.is_available()
    with tempfile.TemporaryDirectory() as tmp:
        deepst = dt.main.run(
            save_path=tmp, task="Identify_Domain",
            pre_epochs=500, epochs=500,
            use_gpu=use_gpu,
        )
        adata = deepst._get_augment(
            adata, spatial_type="BallTree", use_morphological=False,
        )
        graph_dict = deepst._get_graph(adata.obsm["spatial"], distType="KDTree")
        data = deepst._data_process(adata, pca_n_comps=200)
        emb = deepst._fit(data=data, graph_dict=graph_dict)
        adata.obsm["DeepST_embed"] = emb
        adata = deepst._get_cluster_data(adata, n_domains=n_clusters, priori=True)

    # DeepST refines via majority vote → DeepST_refine_domain
    col = "DeepST_refine_domain" if "DeepST_refine_domain" in adata.obs.columns else "DeepST_domain"
    adata.obs["deepst_domains"] = adata.obs[col].astype(str).astype("category")
    return "deepst_domains", f"DeepST({col},k={n_clusters})"


if __name__ == "__main__":
    runner_main("deepst", run)
