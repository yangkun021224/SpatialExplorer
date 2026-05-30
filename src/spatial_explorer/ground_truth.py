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
