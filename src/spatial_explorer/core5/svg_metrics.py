"""Metric helpers for SVG benchmark contract trials."""

from __future__ import annotations

import math

import pandas as pd
from sklearn.metrics import average_precision_score


SCORE_COLUMNS: dict[str, tuple[str, int, float | None]] = {
    "nnSVG": ("LR_stat", 1, None),
    "Spanve": ("ent", 1, None),
    "SPARK-X": ("adjustedPval", -1, 1.0),       # run_SPARK-X.R / run_SPARK.R set NA p-values to 1 (ranked last)
    "SPARK": ("adjusted_pvalue", -1, 1.0),
    "SpatialDE2": ("FSV", 1, None),
    "SpatialDE": ("FSV", 1, None),
    "SOMDE": ("FSV", 1, None),
    "MoranI": ("I", 1, None),
    "scGCO": ("fdr", -1, None),
    "SpaGCN": ("pvals_adj", -1, None),
    "SpaGFT": ("gft_score", 1, None),
    "GPcounts": ("log_likelihood_ratio", 1, 0.0),
    "Sepal": ("sepal_score", 1, 0.0),
    "BOOST-GP": ("PPI", 1, 0.0),
    "Ensemble": ("score", 1, None),   # svg_ensemble.rank_average: mean rank percentile, higher = more SVG
}


def score_for_method(df: pd.DataFrame, method: str) -> pd.Series:
    """Return a higher-is-better SVG score series for a benchmark method."""
    if method not in SCORE_COLUMNS:
        raise ValueError(f"unsupported SVG method: {method}")
    column, polarity, fill_value = SCORE_COLUMNS[method]
    if column not in df.columns:
        raise ValueError(f"{method} output missing score column: {column}")
    values = pd.to_numeric(df[column], errors="coerce")
    if fill_value is not None:
        values = values.fillna(fill_value)
    return values * polarity


def _spatial_var(df: pd.DataFrame) -> pd.Series:
    if "spatial_var" not in df.columns:
        raise ValueError("SVG benchmark output missing spatial_var")
    return pd.to_numeric(df["spatial_var"], errors="coerce").fillna(0.0)


def compute_svg_aupr(df: pd.DataFrame, method: str) -> float:
    """Compute SVG auPRC using the paper's `spatial_var > 0` label rule."""
    labels = _spatial_var(df) > 0
    scores = score_for_method(df, method)
    return float(average_precision_score(labels, scores))


def compute_svg_kendall(df: pd.DataFrame, method: str) -> float:
    """Compute SVG paper-style Kendall correlation.

    Simulated SVG benchmark tables contain repeated `gene` entries across
    spatial-variance strengths. The paper notebook computes Kendall per gene
    and then averages those correlations. For non-simulated/single-row-per-gene
    tables, fall back to a whole-table correlation.
    """
    truth = _spatial_var(df)
    scores = score_for_method(df, method)
    return compute_svg_kendall_from_scores(df, scores)


def compute_svg_kendall_from_scores(df: pd.DataFrame, scores: pd.Series) -> float:
    """Compute paper-style Kendall from an already normalized score series."""
    truth = _spatial_var(df)
    if "gene" in df.columns and df["gene"].duplicated().any():
        work = pd.DataFrame(
            {
                "gene": df["gene"].astype(str),
                "score": scores,
                "spatial_var": truth,
            }
        )
        correlations = []
        for _, group in work.groupby("gene", observed=True):
            corr = group["score"].corr(group["spatial_var"], method="kendall")
            if corr is not None and not math.isnan(float(corr)):
                correlations.append(float(corr))
        if correlations:
            return float(sum(correlations) / len(correlations))
    corr = scores.corr(truth, method="kendall")
    if corr is None or math.isnan(float(corr)):
        return 0.0
    return float(corr)
