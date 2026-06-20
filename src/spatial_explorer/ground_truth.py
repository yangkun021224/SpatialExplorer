"""Ground-truth label helpers shared by profiling and evaluation.

Some benchmark datasets carry placeholder labels such as ``Unlabeled`` for
cells outside the annotated region of interest. Those rows must not contribute
to GT-derived cluster counts or ARI/NMI scores.
"""
from __future__ import annotations

from typing import Any

INVALID_GT_LABELS: frozenset[str] = frozenset({
    "",
    "nan",
    "na",
    "n/a",
    "none",
    "null",
    "unlabeled",
    "unassigned",
    "unknown",
})


def valid_gt_mask(series: Any):
    """Return a pandas boolean mask for rows with usable GT labels."""
    import pandas as pd

    s = pd.Series(series)
    text = s.astype("string").str.strip().str.lower()
    return s.notna() & ~text.isin(INVALID_GT_LABELS)


def ground_truth_n_classes(series: Any) -> int:
    """Count GT classes after dropping placeholder / unlabeled rows."""
    import pandas as pd

    s = pd.Series(series)
    mask = valid_gt_mask(s)
    if int(mask.sum()) == 0:
        return 0
    return int(s[mask].astype("string").str.strip().nunique(dropna=True))


def compute_ari_nmi(gt: Any, pred: Any) -> dict[str, Any]:
    """Compute ARI/NMI on valid GT rows only."""
    import pandas as pd
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

    gt_s = pd.Series(gt)
    pred_s = pd.Series(pred, index=gt_s.index)
    pred_text = pred_s.astype("string").str.strip().str.lower()
    mask = valid_gt_mask(gt_s) & pred_s.notna() & ~pred_text.isin({"", "nan"})

    n = int(mask.sum())
    if n == 0:
        return {"ari": None, "nmi": None, "n_gt_evaluated": 0}

    return {
        "ari": round(float(adjusted_rand_score(
            gt_s[mask].astype(str), pred_s[mask].astype(str)
        )), 4),
        "nmi": round(float(normalized_mutual_info_score(
            gt_s[mask].astype(str), pred_s[mask].astype(str)
        )), 4),
        "n_gt_evaluated": n,
    }


def compute_pas(labels: Any, spatial: Any, k: int = 10) -> dict[str, Any]:
    """Compute Percentage of Abnormal Spots using MENDER's definition.

    PAS is the fraction of observations whose predicted label differs from a
    strict majority of their nearest spatial neighbors. MENDER uses 10 nearest
    neighbors and counts a cell as abnormal when at least 6 of the 10 neighbors
    have different labels.
    """
    import numpy as np
    import pandas as pd
    from sklearn.neighbors import NearestNeighbors

    coords = np.asarray(spatial)
    label_arr = pd.Series(labels).astype("string").fillna("").astype(str).to_numpy()
    n = int(coords.shape[0])
    if n <= 1:
        return {"pas": None, "pas_k": k, "pas_n_abnormal": 0, "pas_n_evaluated": 0}

    n_neighbors = min(k + 1, max(1, n - 1))
    indices = NearestNeighbors(n_neighbors=n_neighbors).fit(coords).kneighbors(
        return_distance=False
    )
    abnormal = 0
    evaluated = 0
    for i, row in enumerate(indices):
        neigh = row[row != i][:k]
        if len(neigh) == 0:
            continue
        evaluated += 1
        if int(np.sum(label_arr[neigh] != label_arr[i])) > (len(neigh) / 2):
            abnormal += 1

    return {
        "pas": round(float(abnormal / evaluated), 6) if evaluated else None,
        "pas_k": k,
        "pas_n_abnormal": abnormal,
        "pas_n_evaluated": evaluated,
    }


def estimate_k_blind(adata: Any, k_min: int = 2, k_max: int = 12,
                     max_cells: int = 4000) -> dict[str, Any]:
    """Blindly estimate the number of spatial domains WITHOUT ground truth.

    For genuinely unlabeled data (no GT layer count), pick K by the best mean
    silhouette over KMeans on the expression PCA, scanning K in [k_min, k_max].
    Subsamples to ``max_cells`` for tractability. This replaces the
    ``ground_truth_n_classes`` leak on the unlabeled deployment path. Never raises;
    returns ``{"k": None, ...}`` when the data is degenerate.

    LIMITATION (honest): silhouette favours the most-separated split, so for
    layered/gradient tissue (e.g. DLPFC cortical layers, true K=7) it returns a
    CONSERVATIVE K (~2-4 — the most robust domains, not the finest). Spatial-aware
    augmentation (neighbour-averaged features) does NOT change this (verified
    2026-06-20). It is a principled, leak-free *default*; for finer domains the
    caller should pass an explicit K. Blind K is an open problem, not a bug here.
    """
    try:
        import numpy as np
        import scanpy as sc
        from sklearn.cluster import KMeans
        from sklearn.metrics import silhouette_score

        ad = adata
        if int(ad.n_obs) < (k_min + 1) * 3:
            return {"k": None, "reason": "too_few_cells"}
        if int(ad.n_obs) > max_cells:
            rng = np.random.default_rng(0)
            idx = np.sort(rng.choice(int(ad.n_obs), size=max_cells, replace=False))
            ad = ad[idx].copy()
        if "X_pca" in getattr(ad, "obsm", {}):
            emb = np.asarray(ad.obsm["X_pca"])[:, :30]
        else:
            sub = ad.copy()
            X = sub.X.toarray() if hasattr(sub.X, "toarray") else np.asarray(sub.X)
            if float(np.nanmax(np.asarray(X, dtype=float))) > 50:
                sc.pp.normalize_total(sub, target_sum=1e4)
                sc.pp.log1p(sub)
            sc.pp.scale(sub, max_value=10)
            n_comp = int(min(30, max(2, min(int(sub.n_vars), int(sub.n_obs)) - 1)))
            sc.pp.pca(sub, n_comps=n_comp)
            emb = np.asarray(sub.obsm["X_pca"])
        curve: dict[int, float] = {}
        best_k, best_s = None, -1.0
        kmax = int(min(k_max, int(ad.n_obs) - 1))
        for kk in range(int(k_min), kmax + 1):
            lab = KMeans(n_clusters=kk, random_state=0, n_init=10).fit_predict(emb)
            if len(set(lab.tolist())) < 2:
                continue
            s = float(silhouette_score(emb, lab))
            curve[kk] = round(s, 4)
            if s > best_s:
                best_s, best_k = s, kk
        if best_k is None:
            return {"k": None, "reason": "no_valid_clustering"}
        return {"k": int(best_k), "silhouette": round(float(best_s), 4),
                "curve": curve, "method": "kmeans_silhouette",
                "n_evaluated": int(ad.n_obs), "k_source": "blind_silhouette"}
    except Exception:
        return {"k": None, "reason": "error"}
