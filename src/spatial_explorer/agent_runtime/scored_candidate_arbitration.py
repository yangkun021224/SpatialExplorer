"""Pure arbitration for already-scored Agent runtime candidates."""

from __future__ import annotations

import math
from typing import Any

from spatial_explorer.agent_runtime.claim_readiness import (
    claim_blockers_for_candidate,
)
from spatial_explorer.agent_runtime.scorer_preflight import SUPPORTED_METRIC_OUTPUT_KEYS


SCORED_CANDIDATE_ARBITRATION_SCHEMA_VERSION = (
    "agent_runtime_scored_candidate_arbitration.v1"
)


def arbitrate_scored_candidates(
    *,
    leaderboard_id: str,
    function: str,
    metric_priority_order: list[str],
    direction_by_metric: dict[str, str],
    candidates: list[dict[str, Any]],
    metric_name_by_target_id: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Select a best validated candidate from already-computed metrics.

    This function is intentionally post-score and non-executable: callers must
    provide completed validation and metric payloads.
    """

    ranked: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    for candidate in candidates:
        item = _candidate_record(
            candidate,
            function=function,
            metric_priority_order=metric_priority_order,
            direction_by_metric=direction_by_metric,
            metric_name_by_target_id=dict(metric_name_by_target_id or {}),
        )
        if item["arbitration_status"] == "blocked":
            blocked.append(item)
        else:
            ranked.append(item)

    ranked.sort(
        key=lambda item: (
            item["metric_sort_values"],
            -int(item["rank"] or 0),
            str(item["tool_id"] or ""),
        ),
        reverse=True,
    )
    for rank, item in enumerate(ranked, start=1):
        item["arbitration_rank"] = rank
        item["arbitration_status"] = "selected" if rank == 1 else "secondary"

    selected = ranked[0] if ranked else None
    best_claim_ready = _best_claim_ready_candidate(ranked)
    claim_blockers = _selected_claim_blockers(selected)
    decision_quality = _decision_quality(
        ranked=ranked,
        blocked=blocked,
        metric_priority_order=metric_priority_order,
        direction_by_metric=direction_by_metric,
        metric_name_by_target_id=dict(metric_name_by_target_id or {}),
        function=function,
    )
    return {
        "schema_version": SCORED_CANDIDATE_ARBITRATION_SCHEMA_VERSION,
        "leaderboard_id": leaderboard_id,
        "function": function,
        "strategy": "best_validated_top_n_candidate",
        "metric_priority_order": list(metric_priority_order),
        "metric_name_by_target_id": dict(sorted((metric_name_by_target_id or {}).items())),
        "direction_by_metric": dict(sorted(direction_by_metric.items())),
        "selected_candidate": selected,
        "metric_best_candidate": selected,
        "best_claim_ready_candidate": best_claim_ready,
        "best_claim_ready_rank": (
            int(best_claim_ready.get("arbitration_rank") or 0)
            if best_claim_ready
            else None
        ),
        "has_claim_ready_candidate": best_claim_ready is not None,
        "ranked_candidates": ranked,
        "blocked_candidates": blocked,
        "candidate_count": len(candidates),
        "ranked_count": len(ranked),
        "blocked_count": len(blocked),
        "decision_quality": decision_quality,
        "claim_ready": bool(selected and not claim_blockers),
        "claim_blockers": claim_blockers,
        "has_blocked_candidates": bool(blocked),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def _candidate_record(
    candidate: dict[str, Any],
    *,
    function: str,
    metric_priority_order: list[str],
    direction_by_metric: dict[str, str],
    metric_name_by_target_id: dict[str, str],
) -> dict[str, Any]:
    metrics = {
        str(key): value
        for key, value in (candidate.get("metrics") or {}).items()
    }
    rank = int(candidate.get("rank") or 0)
    blocked_reasons = [str(item) for item in candidate.get("blocked_reasons") or []]
    if candidate.get("validated") is not True:
        blocked_reasons.append("candidate_not_validated")
    artifact_validation_status = _artifact_validation_status(candidate)
    if not artifact_validation_status:
        blocked_reasons.append("missing_artifact_validation")
    elif artifact_validation_status != "passed":
        blocked_reasons.append(
            f"artifact_validation_not_passed:{artifact_validation_status}"
        )

    sort_values: list[float] = []
    for metric in metric_priority_order:
        paper_metric_name = metric_name_by_target_id.get(metric, metric)
        if not _metric_is_supported(function, paper_metric_name):
            continue
        metric_name = _scorer_output_metric_name(function, paper_metric_name)
        if metric_name not in metrics or not _is_number(metrics[metric_name]):
            blocked_reasons.append(f"missing_metric:{metric_name}")
            continue
        sort_values.append(
            _sort_value(
                float(metrics[metric_name]),
                direction=_metric_direction(
                    direction_by_metric,
                    paper_metric_name=paper_metric_name,
                    scorer_output_key=metric_name,
                ),
            )
        )

    status = "blocked" if blocked_reasons else "eligible"
    return {
        "tool_id": str(candidate.get("tool_id") or ""),
        "runtime_tool_id": str(candidate.get("runtime_tool_id") or candidate.get("tool_id") or ""),
        "rank": rank,
        "validated": candidate.get("validated") is True,
        "metrics": metrics,
        "metric_sort_values": sort_values,
        "arbitration_rank": None,
        "arbitration_status": status,
        "blocked_reasons": blocked_reasons,
        "source_command_id": str(candidate.get("source_command_id") or ""),
        "metric_json": str(candidate.get("metric_json") or ""),
        "contract_json": str(candidate.get("contract_json") or ""),
        "artifact_validation_status": artifact_validation_status,
        "artifact_validation_json": str(candidate.get("artifact_validation_json") or ""),
        "benchmark_claim_ready": candidate.get("benchmark_claim_ready"),
        "metric_claim_gate": dict(candidate.get("metric_claim_gate") or {}),
    }


def _decision_quality(
    *,
    ranked: list[dict[str, Any]],
    blocked: list[dict[str, Any]],
    metric_priority_order: list[str],
    direction_by_metric: dict[str, str],
    metric_name_by_target_id: dict[str, str],
    function: str,
) -> dict[str, Any]:
    all_candidates = sorted(
        [*ranked, *blocked],
        key=lambda item: (
            int(item.get("rank") or 0) if int(item.get("rank") or 0) > 0 else 10**9,
            str(item.get("tool_id") or ""),
        ),
    )
    a_priori = all_candidates[0] if all_candidates else None
    oracle = ranked[0] if ranked else None
    primary_target = str(metric_priority_order[0]) if metric_priority_order else ""
    primary_paper_metric = metric_name_by_target_id.get(primary_target, primary_target)
    primary_metric = _scorer_output_metric_name(function, primary_paper_metric)
    primary_direction = _metric_direction(
        direction_by_metric,
        paper_metric_name=primary_paper_metric,
        scorer_output_key=primary_metric,
    )
    routed_metric = _metric_value(a_priori, primary_metric) if a_priori else None
    oracle_metric = _metric_value(oracle, primary_metric) if oracle else None
    regret = _selection_regret(
        routed_metric=routed_metric,
        oracle_metric=oracle_metric,
        direction=primary_direction,
    )
    return {
        "selection_used_ground_truth": False,
        "primary_metric": primary_metric,
        "primary_metric_direction": primary_direction,
        "a_priori_selection": _selection_summary(a_priori),
        "oracle_best": _selection_summary(oracle),
        "routed_metric": routed_metric,
        "oracle_best_metric": oracle_metric,
        "selection_regret": regret,
        "selection_hit_oracle": bool(
            a_priori
            and oracle
            and str(a_priori.get("tool_id") or "") == str(oracle.get("tool_id") or "")
            and str(a_priori.get("runtime_tool_id") or "") == str(oracle.get("runtime_tool_id") or "")
            and a_priori.get("arbitration_status") != "blocked"
        ),
        "blocked_reasons": list(a_priori.get("blocked_reasons") or []) if a_priori else [],
    }


def _selected_claim_blockers(selected: dict[str, Any] | None) -> list[str]:
    return claim_blockers_for_candidate(selected, prefix="selected")


def _candidate_claim_blockers(candidate: dict[str, Any] | None) -> list[str]:
    return claim_blockers_for_candidate(candidate, prefix="candidate")


def _best_claim_ready_candidate(
    ranked: list[dict[str, Any]],
) -> dict[str, Any] | None:
    for candidate in ranked:
        if _candidate_claim_blockers(candidate):
            continue
        item = dict(candidate)
        item["metric_arbitration_status"] = str(candidate.get("arbitration_status") or "")
        item["arbitration_status"] = "claim_ready_best"
        return item
    return None


def _selection_summary(candidate: dict[str, Any] | None) -> dict[str, Any] | None:
    if candidate is None:
        return None
    return {
        "tool_id": str(candidate.get("tool_id") or ""),
        "runtime_tool_id": str(candidate.get("runtime_tool_id") or ""),
        "selector_rank": int(candidate.get("rank") or 0),
        "arbitration_rank": candidate.get("arbitration_rank"),
        "arbitration_status": str(candidate.get("arbitration_status") or ""),
    }


def _metric_value(candidate: dict[str, Any] | None, metric_name: str) -> float | None:
    if candidate is None or not metric_name:
        return None
    if candidate.get("arbitration_status") == "blocked":
        return None
    value = (candidate.get("metrics") or {}).get(metric_name)
    if not _is_number(value):
        return None
    return float(value)


def _selection_regret(
    *,
    routed_metric: float | None,
    oracle_metric: float | None,
    direction: str,
) -> float | None:
    if routed_metric is None or oracle_metric is None:
        return None
    if direction == "lower":
        regret = routed_metric - oracle_metric
    else:
        regret = oracle_metric - routed_metric
    if abs(regret) < 1e-12:
        regret = 0.0
    return round(float(regret), 12)


def _sort_value(value: float, *, direction: str) -> float:
    if direction == "lower":
        return -value
    return value


def _scorer_output_metric_name(function: str, paper_metric_name: str) -> str:
    return SUPPORTED_METRIC_OUTPUT_KEYS.get(function, {}).get(
        paper_metric_name,
        paper_metric_name,
    )


def _metric_is_supported(function: str, paper_metric_name: str) -> bool:
    return paper_metric_name in SUPPORTED_METRIC_OUTPUT_KEYS.get(function, {})


def _metric_direction(
    direction_by_metric: dict[str, str],
    *,
    paper_metric_name: str,
    scorer_output_key: str,
) -> str:
    return str(
        direction_by_metric.get(scorer_output_key)
        or direction_by_metric.get(paper_metric_name)
        or "unknown"
    )


def _is_number(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _artifact_validation_status(candidate: dict[str, Any]) -> str:
    direct = str(candidate.get("artifact_validation_status") or "").strip()
    if direct:
        return direct
    nested = candidate.get("artifact_validation") or {}
    if isinstance(nested, dict):
        return str(nested.get("status") or "").strip()
    return ""
