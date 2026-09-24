"""Equal-weight ensemble of cell-type proportion matrices from several deconvolution tools.

The rule is the one preregistered for optimisation stage O1 (docs/tier2/prereg/deconv_ensemble_20260923.md),
and the O1 evaluation uses this same function:
each tool's spots x cell-types matrix drops an 'unassigned' column and is row-normalised; a tool whose
output is degenerate (mean over cell types of the per-type std across spots < 0.01, i.e. no spatial
signal -- a check on the prediction only) is left out; the remaining matrices are aligned on the spots
they share and on the union of cell types (a type a tool does not report counts as 0), averaged with
equal weight, and row-normalised again.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DEGENERATE_MEAN_COL_STD = 0.01


def normalise_proportions(matrix: pd.DataFrame) -> pd.DataFrame:
    p = matrix.copy()
    p.index = p.index.astype(str)
    p.columns = p.columns.astype(str)
    p = p.drop(columns=[c for c in p.columns if c.lower() == "unassigned"])
    p = p.apply(pd.to_numeric, errors="coerce").fillna(0.0).clip(lower=0.0)
    total = p.sum(axis=1).replace(0.0, np.nan)
    return p.div(total, axis=0).fillna(0.0)


def is_degenerate(proportions: pd.DataFrame, threshold: float = DEGENERATE_MEAN_COL_STD) -> bool:
    if proportions.shape[0] < 2 or proportions.shape[1] == 0:
        return True
    return float(proportions.std(axis=0).mean()) < threshold


def equal_weight_ensemble(predictions: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    """Combine {tool: spots x cell types} into one spots x cell types matrix; returns (matrix, provenance)."""
    members: dict[str, pd.DataFrame] = {}
    excluded: dict[str, str] = {}
    for tool, matrix in predictions.items():
        p = normalise_proportions(matrix)
        if p.empty:
            excluded[tool] = "empty"
        elif is_degenerate(p):
            excluded[tool] = "degenerate"
        else:
            members[tool] = p
    if not members:
        raise ValueError(f"no usable deconvolution output to combine (excluded: {excluded})")
    first = next(iter(members.values()))
    spots = [s for s in first.index if all(s in p.index for p in members.values())]
    if not spots:
        raise ValueError("deconvolution outputs share no spots")
    cell_types = sorted(set().union(*(p.columns for p in members.values())))
    aligned = [p.reindex(index=spots, columns=cell_types, fill_value=0.0) for p in members.values()]
    combined = sum(aligned) / len(aligned)
    combined = combined.div(combined.sum(axis=1).replace(0.0, np.nan), axis=0).fillna(0.0)
    provenance = {
        "rule": "equal_weight_mean_of_row_normalised_proportions",
        "members": list(members),
        "excluded": excluded,
        "n_spots": len(spots),
        "n_cell_types": len(cell_types),
    }
    return combined, provenance
