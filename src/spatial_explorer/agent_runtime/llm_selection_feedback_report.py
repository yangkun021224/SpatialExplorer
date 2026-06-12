"""Compare LLM a priori tool selection against real post-run metric winners."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.claim_readiness import candidate_is_claim_ready


LLM_SELECTION_FEEDBACK_REPORT_SCHEMA_VERSION = (
    "agent_runtime_llm_selection_feedback_report.v1"
)


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _metric_value(candidate: dict[str, Any] | None, metric: str) -> float | None:
    if not candidate or not metric:
        return None
    return _finite((candidate.get("metrics") or {}).get(metric))


def _candidate_claim_ready(candidate: dict[str, Any] | None) -> bool:
    return candidate_is_claim_ready(candidate)


def _candidate_by_tool(candidates: list[dict[str, Any]], tool_id: str) -> dict[str, Any] | None:
    for candidate in candidates:
        if str(candidate.get("tool_id") or "") == tool_id:
            return candidate
    return None


def _manifest_top1_tool_id(task: dict[str, Any]) -> str:
    commands = [
        dict(command)
        for command in task.get("commands") or []
        if command.get("tool_id")
    ]
    if not commands:
        return ""
    commands.sort(
        key=lambda command: (
            int(command.get("rank") or 10**9),
            str(command.get("tool_id") or ""),
        )
    )
    return str(commands[0].get("tool_id") or "")


def _regret(
    *,
    llm_value: float | None,
    best_value: float | None,
    direction: str,
) -> float | None:
    if llm_value is None or best_value is None:
        return None
    if direction == "lower":
        value = llm_value - best_value
    else:
        value = best_value - llm_value
    if abs(value) < 1e-12:
        value = 0.0
    return round(float(value), 12)


def build_llm_selection_feedback_report(
    *,
    llm_selection_evidence: dict[str, Any],
    postrun_execution: dict[str, Any],
) -> dict[str, Any]:
    llm_by_id = _tasks_by_id(llm_selection_evidence)
    tasks: list[dict[str, Any]] = []
    for task in postrun_execution.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        llm_task = llm_by_id.get(leaderboard_id, {})
        llm_selected = [str(item) for item in llm_task.get("llm_selected_tools") or []]
        llm_top1 = llm_selected[0] if llm_selected else ""
        arbitration = task.get("arbitration") or {}
        selected = arbitration.get("selected_candidate") or {}
        ranked = list(arbitration.get("ranked_candidates") or [])
        blocked = list(arbitration.get("blocked_candidates") or [])
        best_tool = str(selected.get("tool_id") or "")
        decision_quality = arbitration.get("decision_quality") or {}
        primary_metric = str(decision_quality.get("primary_metric") or "")
        primary_direction = str(decision_quality.get("primary_metric_direction") or "")
        top1_candidate = _candidate_by_tool(ranked, llm_top1)
        manifest_top1 = _manifest_top1_tool_id(dict(task))
        manifest_top1_candidate = _candidate_by_tool(ranked, manifest_top1)
        top1_value = _metric_value(top1_candidate, primary_metric)
        manifest_top1_value = _metric_value(manifest_top1_candidate, primary_metric)
        best_value = _metric_value(selected, primary_metric)
        metric_best_claim_ready = _candidate_claim_ready(selected)
        top1_hit = bool(llm_top1 and best_tool and llm_top1 == best_tool)
        manifest_top1_hit = bool(manifest_top1 and best_tool and manifest_top1 == best_tool)
        topn_contains_metric_best = bool(best_tool and best_tool in llm_selected)
        tasks.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": str(task.get("function") or ""),
                "llm_selected_tools": llm_selected,
                "llm_top1_tool_id": llm_top1,
                "manifest_top1_tool_id": manifest_top1,
                "llm_top1_matches_manifest_top1": bool(
                    llm_top1 and manifest_top1 and llm_top1 == manifest_top1
                ),
                "metric_best_tool_id": best_tool,
                "metric_best_claim_ready": metric_best_claim_ready,
                "primary_metric": primary_metric,
                "primary_metric_direction": primary_direction,
                "top1_hit": top1_hit,
                "manifest_top1_hit": manifest_top1_hit,
                "topn_contains_metric_best": topn_contains_metric_best,
                "claim_ready_top1_hit": bool(metric_best_claim_ready and top1_hit),
                "claim_ready_manifest_top1_hit": bool(
                    metric_best_claim_ready and manifest_top1_hit
                ),
                "claim_ready_topn_contains_metric_best": bool(
                    metric_best_claim_ready and topn_contains_metric_best
                ),
                "top1_primary_metric_value": top1_value,
                "manifest_top1_primary_metric_value": manifest_top1_value,
                "metric_best_primary_metric_value": best_value,
                "selection_regret": _regret(
                    llm_value=top1_value,
                    best_value=best_value,
                    direction=primary_direction,
                ),
                "manifest_selection_regret": _regret(
                    llm_value=manifest_top1_value,
                    best_value=best_value,
                    direction=primary_direction,
                ),
                "ranked_candidate_count": len(ranked),
                "blocked_candidate_count": len(blocked),
                "ranked_order": [
                    {
                        "tool_id": str(candidate.get("tool_id") or ""),
                        "metrics": dict(candidate.get("metrics") or {}),
                    }
                    for candidate in ranked
                ],
                "blocked_candidates": [
                    {
                        "tool_id": str(candidate.get("tool_id") or ""),
                        "blocked_reasons": [
                            str(reason)
                            for reason in candidate.get("blocked_reasons") or []
                        ],
                    }
                    for candidate in blocked
                ],
            }
        )
    top1_hit_count = sum(1 for task in tasks if task["top1_hit"])
    topn_coverage_count = sum(1 for task in tasks if task["topn_contains_metric_best"])
    claim_ready_tasks = [task for task in tasks if task["metric_best_claim_ready"]]
    claim_ready_top1_hit_count = sum(
        1 for task in tasks if task["claim_ready_top1_hit"]
    )
    claim_ready_manifest_top1_hit_count = sum(
        1 for task in tasks if task["claim_ready_manifest_top1_hit"]
    )
    claim_ready_topn_coverage_count = sum(
        1 for task in tasks if task["claim_ready_topn_contains_metric_best"]
    )
    return {
        "schema_version": LLM_SELECTION_FEEDBACK_REPORT_SCHEMA_VERSION,
        "task_count": len(tasks),
        "top1_hit_count": top1_hit_count,
        "top1_hit_rate": top1_hit_count / len(tasks) if tasks else None,
        "topn_coverage_count": topn_coverage_count,
        "topn_coverage_rate": topn_coverage_count / len(tasks) if tasks else None,
        "claim_ready_task_count": len(claim_ready_tasks),
        "claim_ready_top1_hit_count": claim_ready_top1_hit_count,
        "claim_ready_top1_hit_rate": (
            claim_ready_top1_hit_count / len(claim_ready_tasks)
            if claim_ready_tasks
            else None
        ),
        "claim_ready_manifest_top1_hit_count": claim_ready_manifest_top1_hit_count,
        "claim_ready_manifest_top1_hit_rate": (
            claim_ready_manifest_top1_hit_count / len(claim_ready_tasks)
            if claim_ready_tasks
            else None
        ),
        "claim_ready_topn_coverage_count": claim_ready_topn_coverage_count,
        "claim_ready_topn_coverage_rate": (
            claim_ready_topn_coverage_count / len(claim_ready_tasks)
            if claim_ready_tasks
            else None
        ),
        "secrets_redacted": True,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "tasks": tasks,
    }


def write_llm_selection_feedback_report(
    *,
    llm_selection_evidence: dict[str, Any],
    postrun_execution: dict[str, Any],
    out: str | Path,
) -> dict[str, Any]:
    payload = build_llm_selection_feedback_report(
        llm_selection_evidence=llm_selection_evidence,
        postrun_execution=postrun_execution,
    )
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return payload
