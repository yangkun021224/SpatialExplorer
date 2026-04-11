"""Metrics computation for SpatialBench evaluation.

Computes CellBench-compatible metrics plus spatial-specific additions.
"""
from __future__ import annotations

from typing import Any


# Canonical spatial analysis categories
SPATIAL_CATEGORIES = [
    "S1",  # Spatial Domain Identification
    "S2",  # SVG Detection
    "S3",  # Spatial Deconvolution
    "S4",  # Cell-Cell Interaction / Communication
    "S5",  # Neighborhood Enrichment
    "S6",  # Spatial Autocorrelation
    "S7",  # Spatial Trajectory / Pseudotime
    "S8",  # Boundary / Interface Zone Analysis
    "S9",  # Niche / Microenvironment Identification
    "S10",  # Spatial Gene Set / Pathway Enrichment
    "S11",  # Spatial Registration / Alignment
    "S12",  # Spatial Copy Number / Clone Mapping
]


def compute_metrics(df: Any) -> tuple[float, float]:
    """Compute micro and macro average match rates from a judged DataFrame.

    Compatible with CellBench metric definitions:
    - micro_avg = mean of per-paper (matched / proposed)
    - macro_avg = total_matched / total_proposed

    Args:
        df: DataFrame with 'parsed_judge_response' column (list of judge dicts).

    Returns:
        (micro_avg, macro_avg)
    """
    per_paper_rates = []
    total_matched = 0
    total_proposed = 0

    for _, row in df.iterrows():
        responses = row["parsed_judge_response"]
        if not isinstance(responses, list) or len(responses) == 0:
            continue
        n_match = sum(1 for r in responses if isinstance(r, dict) and r.get("match", False))
        n_total = len(responses)
        per_paper_rates.append(n_match / n_total if n_total > 0 else 0.0)
        total_matched += n_match
        total_proposed += n_total

    micro_avg = sum(per_paper_rates) / len(per_paper_rates) if per_paper_rates else 0.0
    macro_avg = total_matched / total_proposed if total_proposed > 0 else 0.0
    return micro_avg, macro_avg


def compute_category_coverage(df: Any) -> dict[str, Any]:
    """Compute per-category match statistics.

    Returns dict with:
    - category_counts: {category: count_of_matches}
    - coverage: fraction of categories with at least one match
    - per_category_rate: {category: match_rate}
    """
    category_matches: dict[str, int] = {}
    category_totals: dict[str, int] = {}

    for _, row in df.iterrows():
        responses = row["parsed_judge_response"]
        if not isinstance(responses, list):
            continue
        for r in responses:
            if not isinstance(r, dict):
                continue
            cat = r.get("matched_category")
            if cat and r.get("match", False):
                category_matches[cat] = category_matches.get(cat, 0) + 1
            # Count all proposals by their matched category (if any)
            if cat:
                category_totals[cat] = category_totals.get(cat, 0) + 1

    categories_hit = set(category_matches.keys())
    coverage = len(categories_hit) / len(SPATIAL_CATEGORIES) if SPATIAL_CATEGORIES else 0.0

    per_category_rate = {}
    for cat in SPATIAL_CATEGORIES:
        matches = category_matches.get(cat, 0)
        total = category_totals.get(cat, 0)
        per_category_rate[cat] = matches / total if total > 0 else 0.0

    return {
        "category_counts": category_matches,
        "coverage": coverage,
        "per_category_rate": per_category_rate,
    }


def compute_full_metrics(df: Any) -> dict[str, Any]:
    """Compute all SpatialBench metrics.

    Returns a dict with:
    - micro_avg, macro_avg (CellBench-compatible)
    - category_coverage, per_category_rate (spatial-specific)
    - n_papers, n_proposals, n_matches
    """
    micro_avg, macro_avg = compute_metrics(df)
    cat_stats = compute_category_coverage(df)

    total_proposals = 0
    total_matches = 0
    for _, row in df.iterrows():
        responses = row["parsed_judge_response"]
        if isinstance(responses, list):
            total_proposals += len(responses)
            total_matches += sum(
                1 for r in responses if isinstance(r, dict) and r.get("match", False)
            )

    return {
        "micro_avg": micro_avg,
        "macro_avg": macro_avg,
        "n_papers": len(df),
        "n_proposals": total_proposals,
        "n_matches": total_matches,
        **cat_stats,
    }


def compute_metrics_json(judge_json_path: str) -> dict[str, Any]:
    """Compute metrics from a judge JSON file.

    Args:
        judge_json_path: Path to JSON with [{paper_id, judgments: [{match, ...}]}]

    Returns:
        Dict with micro_avg, macro_avg, total_matched, total_proposed,
        per_paper list, and category stats.
    """
    import json

    with open(judge_json_path, encoding="utf-8") as f:
        data = json.load(f)

    per_paper_rates: list[dict] = []
    total_matched = 0
    total_proposed = 0
    category_matches: dict[str, int] = {}

    for entry in data:
        pid = entry["paper_id"]
        judgments = entry.get("judgments", [])
        n_match = sum(1 for j in judgments if isinstance(j, dict) and j.get("match", False))
        n_total = len(judgments)
        rate = n_match / n_total if n_total > 0 else 0.0

        per_paper_rates.append({
            "paper_id": pid,
            "matched": n_match,
            "total": n_total,
            "precision": rate,
        })
        total_matched += n_match
        total_proposed += n_total

        for j in judgments:
            if isinstance(j, dict) and j.get("match") and j.get("matched_category"):
                cat = j["matched_category"]
                category_matches[cat] = category_matches.get(cat, 0) + 1

    micro_avg = (
        sum(p["precision"] for p in per_paper_rates) / len(per_paper_rates)
        if per_paper_rates
        else 0.0
    )
    macro_avg = total_matched / total_proposed if total_proposed > 0 else 0.0

    categories_hit = set(category_matches.keys())
    coverage = len(categories_hit & set(SPATIAL_CATEGORIES))

    return {
        "micro_precision": micro_avg,
        "macro_precision": macro_avg,
        "total_matched": total_matched,
        "total_proposed": total_proposed,
        "category_coverage": coverage,
        "category_matches": category_matches,
        "per_paper": per_paper_rates,
    }


def main():
    import json
    import sys

    if len(sys.argv) < 2:
        print("Usage: python metrics.py <judge_results.json>")
        sys.exit(1)

    result = compute_metrics_json(sys.argv[1])
    print(f"Micro precision: {result['micro_precision']:.4f}")
    print(f"Macro precision: {result['macro_precision']:.4f}")
    print(f"Matched/Total: {result['total_matched']}/{result['total_proposed']}")
    print(f"Category coverage: {result['category_coverage']}/12")
    print(f"\nPer-paper:")
    for p in result["per_paper"]:
        print(f"  Paper #{p['paper_id']}: {p['matched']}/{p['total']} = {p['precision']:.3f}")
    print(f"\nCategory matches: {json.dumps(result['category_matches'], indent=2)}")


if __name__ == "__main__":
    main()
