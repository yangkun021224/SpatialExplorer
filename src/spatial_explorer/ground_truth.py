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
