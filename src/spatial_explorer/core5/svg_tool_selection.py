"""Deterministic SVG tool selection report for the first contract trial."""

from __future__ import annotations

from typing import Any


PENDING_SVG_TOOLS = [
    "SpatialDE2",
    "SOMDE",
    "scGCO",
    "SpaGCN",
    "SpaGFT",
    "GPcounts",
    "Sepal",
    "BOOST-GP",
]


def recommend_svg_tool_order(
    *,
    profile: dict[str, Any],
    execution_budget: str = "small",
    objective: str | None = None,
) -> list[str]:
    """Return the current evidence-backed SVG adapter order."""
    platform = str(profile.get("platform") or "").strip().lower().replace("-", "_")
    objective_norm = str(objective or profile.get("objective") or "").strip().lower().replace("-", "_")
    budget = execution_budget.strip().lower().replace("-", "_")
    rank_sensitive = any(token in objective_norm for token in ("kendall", "rank", "stability"))
    broad_sensitive = any(token in objective_norm for token in ("aupr", "auprc", "broad", "discovery", "recall"))
    is_stereo = "stereo" in platform

    if budget in {"small", "smoke", "fast"}:
        return ["moran_i", "sparkx", "spanve", "nnsvg", "spark", "spatialde"]
    if is_stereo and rank_sensitive:
        return ["moran_i", "sparkx", "nnsvg", "spanve", "spatialde", "spark"]
    if broad_sensitive or budget in {"standard", "large", "full"}:
        return ["sparkx", "moran_i", "nnsvg", "spanve", "spatialde", "spark"]
    return ["sparkx", "moran_i", "spanve", "nnsvg", "spatialde", "spark"]


def _candidate_for_tool(tool_id: str, rank: int) -> dict[str, Any]:
    reasons_by_tool = {
        "moran_i": [
            "available in core5-python",
            "fast baseline",
            "platform-aware policy default for small/smoke budgets and stereo-seq Kendall-sensitive routing",
            "benchmark score column compatible",
            "feature_name truth join supported",
        ],
        "sparkx": [
            "available through host R SPARK package",
            "validated on full50 bounded SVG contract datasets",
            "platform-aware policy default for broad discovery and auPRC-oriented routing",
            "best current bounded mean auPRC among connected SVG adapters",
            "benchmark combinedPval score compatible",
            "feature_name to Row.names truth join supported",
        ],
        "spanve": [
            "available in core5-python",
            "validated on full50 bounded SVG contract datasets",
            "secondary corroborating adapter in current platform-aware policy",
            "benchmark ent score compatible",
            "feature_name truth join supported",
        ],
        "nnsvg": [
            "available through core5-r-apt Docker",
            "validated on full49 bounded SVG contract datasets",
            "secondary corroborating adapter in current platform-aware policy",
            "benchmark LR_stat score compatible",
            "feature_name to gene_id truth join supported",
        ],
        "spark": [
            "available through host R SPARK package",
            "validated as partial batch: 2/5 selected SVG datasets completed",
            "high timeout rate under bounded contract trial",
            "benchmark combined_pvalue score compatible",
            "feature_name to Row.names truth join supported",
        ],
        "spatialde": [
            "available through legacy SVG environment",
            "connected in SVG adapter registry and Agent whitelist",
            "bounded partial evidence only: 2/5 Visium controls completed with high-CPU limitation signal",
            "manual-review or small-input candidate, not broad default",
        ],
    }
    routes = {
        "moran_i": "local:/home/indulge/envs/spatial-explorer/bin/python",
        "spanve": "local:/home/indulge/envs/spatial-explorer/bin/python",
        "sparkx": "host:Rscript+SPARK",
        "spark": "host:Rscript+SPARK",
        "nnsvg": "docker:spatialexplorer/core5-r-apt:latest",
        "spatialde": "docker:spatialexplorer/core5-python-legacy-svg:latest",
    }
    return {
        "tool_id": tool_id,
        "rank": rank,
        "reason": reasons_by_tool[tool_id],
        "execution_route": routes[tool_id],
        "expected_output_contract": "svg_result.v1",
    }


def build_svg_tool_selection_report(
    *,
    dataset: str,
    profile: dict[str, Any],
    execution_budget: str = "small",
    objective: str | None = None,
) -> dict[str, Any]:
    """Build a reproducible SVG candidate report for Planner/agent consumption."""
    if not bool(profile.get("has_spatial")):
        return {
            "schema_version": "svg_tool_selection_report.v1",
            "function": "svg_detection",
            "dataset": dataset,
            "profile": profile,
            "execution_budget": execution_budget,
            "candidates": [],
            "blocked": [
                {
                    "tool_id": "all_svg_tools",
                    "reason": "dataset profile reports no spatial coordinates",
                }
            ],
            "warnings": [],
        }

    order = recommend_svg_tool_order(profile=profile, execution_budget=execution_budget, objective=objective)
    candidates = [_candidate_for_tool(tool_id, rank) for rank, tool_id in enumerate(order, start=1)]

    blocked = [
        {
            "tool_id": tool_id,
            "reason": "source-collected but adapter not implemented in svg_contract_trial yet",
        }
        for tool_id in PENDING_SVG_TOOLS
    ]
    return {
        "schema_version": "svg_tool_selection_report.v1",
        "function": "svg_detection",
        "dataset": dataset,
        "profile": profile,
        "execution_budget": execution_budget,
        "objective": objective,
        "selection_policy": {
            "schema_version": "svg_platform_policy.v1",
            "policy_json": "data/derived/_audits/svg_platform_policy_20260605/svg_platform_policy.v1.json",
            "default_broad_tool": "sparkx",
            "stereo_seq_kendall_tool": "moran_i",
            "small_or_smoke_tool": "moran_i",
            "not_full_paper_leaderboard": True,
        },
        "candidates": candidates,
        "blocked": blocked,
        "warnings": [],
    }
