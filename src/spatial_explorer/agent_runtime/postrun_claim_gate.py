"""Post-run claim gate summaries for Agent runtime execution results."""

from __future__ import annotations

from typing import Any

from spatial_explorer.agent_runtime.claim_readiness import (
    claim_blockers_for_candidate,
)


POSTRUN_CLAIM_GATE_SCHEMA_VERSION = "agent_runtime_postrun_claim_gate.v1"


def _task_gate(task: dict[str, Any]) -> dict[str, Any]:
    arbitration = task.get("arbitration") or {}
    selected = arbitration.get("selected_candidate") or None
    claim_blockers = _selected_claim_blockers(selected)
    claim_ready = bool(arbitration.get("claim_ready") and selected and not claim_blockers)
    selected_metrics = dict(selected.get("metrics") or {}) if selected else {}
    return {
        "leaderboard_id": str(task.get("leaderboard_id") or ""),
        "function": str(task.get("function") or ""),
        "claim_ready": claim_ready,
        "claim_status": "claim_ready" if claim_ready else "not_claim_ready",
        "selected_tool_id": str(selected.get("tool_id") or "") if selected else "",
        "selected_runtime_tool_id": (
            str(selected.get("runtime_tool_id") or "") if selected else ""
        ),
        "selected_metrics": selected_metrics,
        "selected_metric_json": str(selected.get("metric_json") or "") if selected else "",
        "selected_artifact_validation_json": (
            str(selected.get("artifact_validation_json") or "") if selected else ""
        ),
        "claim_blockers": claim_blockers,
        "ranked_count": int(arbitration.get("ranked_count") or 0),
        "blocked_count": int(arbitration.get("blocked_count") or 0),
        "blocked_candidates": list(arbitration.get("blocked_candidates") or []),
        "decision_quality": dict(arbitration.get("decision_quality") or {}),
        "command_statuses": [
            {
                "command_id": command.get("command_id"),
                "tool_id": command.get("tool_id"),
                "status": command.get("status"),
                "postprocess_errors": list(command.get("postprocess_errors") or []),
            }
            for command in task.get("commands") or []
        ],
        "arbitration_json": str(task.get("arbitration_json") or ""),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def _selected_claim_blockers(selected: dict[str, Any] | None) -> list[str]:
    return claim_blockers_for_candidate(selected, prefix="selected")


def _decision_quality_summary(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    evaluated: list[dict[str, Any]] = []
    for task in tasks:
        quality = task.get("decision_quality") or {}
        if quality.get("a_priori_selection") and quality.get("oracle_best"):
            evaluated.append(quality)
    hit_count = sum(1 for quality in evaluated if quality.get("selection_hit_oracle") is True)
    regrets = [
        float(quality["selection_regret"])
        for quality in evaluated
        if quality.get("selection_regret") is not None
    ]
    used_ground_truth_count = sum(
        1 for quality in evaluated
        if quality.get("selection_used_ground_truth") is True
    )
    evaluated_count = len(evaluated)
    return {
        "evaluated_task_count": evaluated_count,
        "selection_hit_count": hit_count,
        "selection_accuracy": (
            round(hit_count / evaluated_count, 12)
            if evaluated_count
            else None
        ),
        "mean_selection_regret": (
            round(sum(regrets) / len(regrets), 12)
            if regrets
            else None
        ),
        "selection_used_ground_truth_count": used_ground_truth_count,
    }


def build_postrun_claim_gate(postrun_execution: dict[str, Any]) -> dict[str, Any]:
    """Build a claim summary from already-produced post-run arbitration."""

    if postrun_execution.get("schema_version") != "agent_runtime_postrun_execution.v1":
        raise ValueError("expected agent_runtime_postrun_execution.v1")
    tasks = [_task_gate(dict(task)) for task in postrun_execution.get("tasks") or []]
    claim_ready_count = sum(1 for task in tasks if task["claim_ready"])
    not_ready_count = len(tasks) - claim_ready_count
    return {
        "schema_version": POSTRUN_CLAIM_GATE_SCHEMA_VERSION,
        "execution_schema_version": postrun_execution.get("schema_version"),
        "executed": bool(postrun_execution.get("executed")),
        "task_count": len(tasks),
        "claim_ready_count": claim_ready_count,
        "blocked_or_not_claim_ready_count": not_ready_count,
        "decision_quality_summary": _decision_quality_summary(tasks),
        "overall_claim_ready": bool(tasks) and not_ready_count == 0,
        "tasks": tasks,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }
