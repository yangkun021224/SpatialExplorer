"""Rank merge of SVG tools (prereg docs/tier2/prereg/svg_ensemble_20260923.md, O2).

Each tool's per-gene statistic is first made "higher = more spatially variable" with the benchmark's own
rule (svg_metrics.score_for_method, the Li & Pinello evaluation notebooks); a gene the tool could not score
counts as least spatial. Within a dataset every tool's scores become rank percentiles, and the merged
score is their equal-weight mean over the genes all tools ranked. The O2 evaluation and the agent's SVG
step both call these functions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from spatial_explorer.core5.svg_metrics import score_for_method

# adapter tool id -> the benchmark's method name (svg_metrics.SCORE_COLUMNS)
TOOL_METHOD = {
    "sparkx": "SPARK-X", "spark": "SPARK", "nnsvg": "nnSVG", "spanve": "Spanve",
    "spatialde": "SpatialDE", "spatialde2": "SpatialDE2", "somde": "SOMDE",
    "moran_i": "MoranI", "scgco": "scGCO", "gpcounts": "GPcounts",
}


def tool_scores(tool: str, table: pd.DataFrame) -> pd.Series:
    """Per-gene "higher = more SVG" score indexed by feature_name; unscored genes rank last."""
    scores = pd.Series(np.asarray(score_for_method(table, TOOL_METHOD[tool]), dtype=float),
                       index=table["feature_name"].astype(str).to_numpy())
    scores = scores[~scores.index.duplicated()]
    return scores.fillna(scores.min() - 1.0)


def rank_average(scores: dict[str, pd.Series]) -> pd.Series:
    """Equal-weight mean of within-dataset rank percentiles over the genes every tool scored."""
    if not scores:
        raise ValueError("no SVG tool scores to merge")
    common = sorted(set.intersection(*(set(s.index) for s in scores.values())))
    ranks = [s.loc[common].rank(pct=True) for s in scores.values()]
    return sum(ranks) / len(ranks)


def plan_tools(plan: dict, platform: str | None) -> tuple[list[str], str]:
    """The deployed R3 rule (prereg 03:1x): the dataset's platform list when the plan has one, else the global list.

    plan = {"global": [...], "by_platform": {canonical platform: [...]}}, written by the O2 evaluation from all
    benchmark datasets; platforms with fewer than three benchmark datasets are absent and fall back to global.
    """
    from spatial_explorer.data_io.platform_aliases import canonical_platform

    key = canonical_platform(platform)
    by_platform = plan.get("by_platform") or {}
    if key in by_platform and by_platform[key]:
        return list(by_platform[key]), f"platform:{key}"
    return list(plan["global"]), "global"
