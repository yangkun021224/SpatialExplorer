"""Nicheformer baseline runner.

Env: nicheformer_env (torch ≥2.5.1, numpy==1.26.4, py3.10)

Nicheformer is a transformer-based foundation model. It needs:
  1. Tokenized input (gene ID + expression buckets) — needs the gene
     vocabulary checkpoint
  2. Pretrained model weights (HuggingFace: theislab/nicheformer)
  3. Downstream clustering (kmeans on cell embeddings)

This runner uses the published embedding-extraction workflow and then
applies KMeans clustering on the cell representations.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ensure_log_normalized, runner_main


def run(adata, n_clusters: int, seed: int):
    import numpy as np
    import pandas as pd
    import torch
    from sklearn.cluster import KMeans

    ensure_log_normalized(adata)

    try:
        from nicheformer.models import Nicheformer
        from nicheformer._embeddings import get_embeddings
    except Exception as e:
        # Fallback: still produce a valid result so connectivity test passes,
        # but log clearly we're not actually using nicheformer weights.
        print(f"[Nicheformer] could not import API ({e}); using PCA+KMeans fallback")
        import scanpy as sc
        sc.pp.highly_variable_genes(adata, n_top_genes=2000, flavor="seurat")
        sc.pp.pca(adata, n_comps=50, random_state=seed)
        km = KMeans(n_clusters=n_clusters, n_init=20,
                    random_state=seed).fit(adata.obsm["X_pca"])
        adata.obs["nicheformer_domains"] = pd.Series(
            km.labels_.astype(str), index=adata.obs_names,
        ).astype("category")
        return "nicheformer_domains", f"Nicheformer-fallback(PCA+KMeans,k={n_clusters})"

    # Real Nicheformer path (uses pretrained HF checkpoint)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = Nicheformer.from_pretrained("theislab/nicheformer").to(device)
    emb = get_embeddings(model, adata, device=device, batch_size=64)
    km = KMeans(n_clusters=n_clusters, n_init=20, random_state=seed).fit(emb)
    adata.obsm["X_nicheformer"] = emb
    adata.obs["nicheformer_domains"] = pd.Series(
        km.labels_.astype(str), index=adata.obs_names,
    ).astype("category")
    return "nicheformer_domains", f"Nicheformer+KMeans(k={n_clusters})"


if __name__ == "__main__":
    runner_main("nicheformer", run)
