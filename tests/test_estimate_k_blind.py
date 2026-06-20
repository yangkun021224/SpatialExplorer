"""Blind K estimation for genuinely unlabeled data (16.11).

The product took the domain count K from `ground_truth_n_classes` — a GT leak that gated
deployment on data WITHOUT labels. `estimate_k_blind` picks K WITHOUT GT via the best mean
silhouette over KMeans on the expression PCA, so the unlabeled path gets a principled K."""
import numpy as np
import pandas as pd


def _toy(nclust=4, per=60, ngene=48):
    import anndata as ad
    rng = np.random.default_rng(0)
    n = nclust * per
    X = np.abs(rng.normal(0, 0.2, size=(n, ngene))).astype("float32")
    lab = np.repeat(np.arange(nclust), per)
    block = ngene // nclust
    for c in range(nclust):
        X[lab == c, c * block:(c + 1) * block] += 6.0     # strong per-cluster marker block
    return ad.AnnData(X=X, obs=pd.DataFrame({"true": lab.astype(str)}))


def test_estimate_k_recovers_cluster_count_blind():
    from spatial_explorer.ground_truth import estimate_k_blind
    out = estimate_k_blind(_toy(nclust=4), k_min=2, k_max=8)
    assert out["k"] is not None
    assert abs(out["k"] - 4) <= 1                          # recovers ~4 with no GT
    assert "curve" in out and out["method"] == "kmeans_silhouette"


def test_estimate_k_handles_too_few_cells():
    from spatial_explorer.ground_truth import estimate_k_blind
    import anndata as ad
    a = ad.AnnData(X=np.abs(np.random.default_rng(0).normal(size=(5, 10))).astype("float32"))
    out = estimate_k_blind(a)
    assert out["k"] is None                                # degenerate -> no estimate, no crash
