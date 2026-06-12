"""Candidate-level status report for representative top-N real runs."""

from __future__ import annotations

from collections import Counter
from typing import Any

from spatial_explorer.agent_runtime.claim_readiness import (
    claim_blockers_for_candidate,
)


REPRESENTATIVE_TOPN_STATUS_REPORT_SCHEMA_VERSION = (
    "agent_runtime_representative_topn_status_report.v1"
)


def _format_metrics(metrics: dict[str, Any]) -> str:
    parts = []
    for key, value in metrics.items():
        if isinstance(value, float):
            parts.append(f"{key}={value:.6f}")
        else:
            parts.append(f"{key}={value}")
    return ", ".join(parts)


def _blocked_summary(blocked: list[dict[str, Any]]) -> str:
    if not blocked:
        return ""
    parts = []
    for item in blocked:
        reasons = ",".join(str(reason) for reason in item.get("blocked_reasons") or [])
        parts.append(f"{item.get('tool_id') or ''}({reasons})")
    return "; ".join(parts)


def _ranked_non_claim_ready_summary(candidates: list[dict[str, Any]]) -> str:
    if not candidates:
        return ""
    parts = []
    for item in candidates:
        gate = item.get("metric_claim_gate") or {}
        gate_reasons = []
        if isinstance(gate, dict):
            gate_reasons = [
                str(key)
                for key, value in sorted(gate.items())
                if value is True and key not in {"passed"}
            ]
            blockers = gate.get("blockers")
            if isinstance(blockers, list):
                gate_reasons.extend(str(blocker) for blocker in blockers)
        reasons = []
        if item.get("benchmark_claim_ready") is False:
            reasons.append("benchmark_claim_ready=false")
        if isinstance(gate, dict) and gate.get("passed") is False:
            reasons.append("metric_claim_gate=false")
        reasons.extend(gate_reasons)
        reason_text = ",".join(reasons)
        parts.append(f"{item.get('tool_id') or ''}({reason_text})")
    return "; ".join(parts)


def _selected_claim_blockers(selected: dict[str, Any]) -> list[str]:
    return claim_blockers_for_candidate(selected, prefix="selected")


def _task_status(task: dict[str, Any]) -> dict[str, Any]:
    arbitration = task.get("arbitration") or {}
    selected = arbitration.get("selected_candidate") or {}
    best_claim_ready = arbitration.get("best_claim_ready_candidate") or {}
    ranked = list(arbitration.get("ranked_candidates") or [])
    blocked = list(arbitration.get("blocked_candidates") or [])
    commands = list(task.get("commands") or [])
    command_counts = Counter(str(command.get("status") or "unknown") for command in commands)
    candidate_count = int(arbitration.get("candidate_count") or len(commands))
    ranked_count = int(arbitration.get("ranked_count") or 0)
    blocked_count = int(arbitration.get("blocked_count") or len(blocked))
    claim_blockers = _selected_claim_blockers(selected)
    claim_ready = bool(arbitration.get("claim_ready") and selected and not claim_blockers)
    non_claim_ready_ranked = [
        {
            "tool_id": str(item.get("tool_id") or ""),
            "runtime_tool_id": str(item.get("runtime_tool_id") or ""),
            "arbitration_status": str(item.get("arbitration_status") or ""),
            "metrics": dict(item.get("metrics") or {}),
            "benchmark_claim_ready": item.get("benchmark_claim_ready"),
            "metric_claim_gate": dict(item.get("metric_claim_gate") or {}),
        }
        for item in ranked
        if claim_blockers_for_candidate(item, prefix="candidate")
    ]
    return {
        "leaderboard_id": str(task.get("leaderboard_id") or ""),
        "function": str(task.get("function") or ""),
        "claim_ready": claim_ready,
        "claim_blockers": claim_blockers,
        "selected_tool_id": str(selected.get("tool_id") or ""),
        "selected_runtime_tool_id": str(selected.get("runtime_tool_id") or ""),
        "selected_metrics": dict(selected.get("metrics") or {}),
        "selected_benchmark_claim_ready": selected.get("benchmark_claim_ready"),
        "selected_metric_claim_gate": dict(selected.get("metric_claim_gate") or {}),
        "best_claim_ready_tool_id": str(best_claim_ready.get("tool_id") or ""),
        "best_claim_ready_runtime_tool_id": str(
            best_claim_ready.get("runtime_tool_id") or ""
        ),
        "best_claim_ready_metrics": dict(best_claim_ready.get("metrics") or {}),
        "best_claim_ready_rank": best_claim_ready.get("arbitration_rank"),
        "candidate_count": candidate_count,
        "ranked_count": ranked_count,
        "blocked_count": blocked_count,
        "command_status_counts": dict(sorted(command_counts.items())),
        "non_claim_ready_ranked_candidates": non_claim_ready_ranked,
        "blocked_candidates": [
            {
                "tool_id": str(item.get("tool_id") or ""),
                "runtime_tool_id": str(item.get("runtime_tool_id") or ""),
                "blocked_reasons": [str(reason) for reason in item.get("blocked_reasons") or []],
                "contract_json": str(item.get("contract_json") or ""),
                "metric_json": str(item.get("metric_json") or ""),
                "artifact_validation_status": str(item.get("artifact_validation_status") or ""),
                "artifact_validation_json": str(item.get("artifact_validation_json") or ""),
            }
            for item in blocked
        ],
    }


def build_representative_topn_status_report(
    *,
    postrun_execution: dict[str, Any],
) -> dict[str, Any]:
    """Summarize task-level and candidate-level representative run status."""

    if postrun_execution.get("schema_version") != "agent_runtime_postrun_execution.v1":
        raise ValueError("expected agent_runtime_postrun_execution.v1")
    tasks = [_task_status(dict(task)) for task in postrun_execution.get("tasks") or []]
    task_count = len(tasks)
    task_claim_ready_count = sum(1 for task in tasks if task["claim_ready"])
    candidate_count = sum(int(task["candidate_count"]) for task in tasks)
    ranked_count = sum(int(task["ranked_count"]) for task in tasks)
    blocked_count = sum(int(task["blocked_count"]) for task in tasks)
    command_status_counts: Counter[str] = Counter()
    for task in tasks:
        command_status_counts.update(task["command_status_counts"])
    return {
        "schema_version": REPRESENTATIVE_TOPN_STATUS_REPORT_SCHEMA_VERSION,
        "execution_schema_version": postrun_execution.get("schema_version"),
        "executed": bool(postrun_execution.get("executed")),
        "task_count": task_count,
        "task_claim_ready_count": task_claim_ready_count,
        "task_not_claim_ready_count": task_count - task_claim_ready_count,
        "candidate_count": candidate_count,
        "candidate_ranked_count": ranked_count,
        "candidate_blocked_count": blocked_count,
        "candidate_not_ranked_count": max(candidate_count - ranked_count, 0),
        "all_tasks_claim_ready": bool(task_count) and task_claim_ready_count == task_count,
        "all_candidates_claim_ready": bool(candidate_count) and blocked_count == 0,
        "command_status_counts": dict(sorted(command_status_counts.items())),
        "tasks": tasks,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def render_representative_topn_status_report_markdown(payload: dict[str, Any]) -> str:
    """Render a review-friendly candidate-level representative status report."""

    lines = [
        "# Representative TopN Status Report",
        "",
        f"- schema: `{payload['schema_version']}`",
        "- task claim-ready: "
        f"`{payload['task_claim_ready_count']}/{payload['task_count']}`",
        "- candidate ranked: "
        f"`{payload['candidate_ranked_count']}/{payload['candidate_count']}`",
        "- candidate blocked: "
        f"`{payload['candidate_blocked_count']}/{payload['candidate_count']}`",
        f"- all tasks claim-ready: `{str(payload['all_tasks_claim_ready']).lower()}`",
        f"- all candidates claim-ready: `{str(payload['all_candidates_claim_ready']).lower()}`",
        f"- command status counts: `{payload['command_status_counts']}`",
        "",
        "## Tasks",
        "",
        "| leaderboard | function | task claim-ready | selected tool | best claim-ready tool | claim blockers | ranked/total | blocked | selected metrics |",
        "|---|---|---|---|---|---|---:|---:|---|",
    ]
    for task in payload.get("tasks") or []:
        lines.append(
            "| `{leaderboard}` | `{function}` | {claim_ready} | `{tool}` | `{claim_tool}` | {claim_blockers} | {ranked}/{total} | {blocked} | {metrics} |".format(
                leaderboard=task["leaderboard_id"],
                function=task["function"],
                claim_ready=str(task["claim_ready"]).lower(),
                tool=task["selected_tool_id"],
                claim_tool=task.get("best_claim_ready_tool_id") or "",
                claim_blockers=", ".join(task.get("claim_blockers") or []),
                ranked=task["ranked_count"],
                total=task["candidate_count"],
                blocked=task["blocked_count"],
                metrics=_format_metrics(task["selected_metrics"]),
            )
        )
    lines.extend(["", "## Ranked But Not Claim-Ready Candidates", ""])
    for task in payload.get("tasks") or []:
        summary = _ranked_non_claim_ready_summary(
            task.get("non_claim_ready_ranked_candidates") or []
        )
        if summary:
            lines.append(f"- `{task['leaderboard_id']}`: {summary}")
    lines.extend(["", "## Blocked Candidates", ""])
    for task in payload.get("tasks") or []:
        summary = _blocked_summary(task.get("blocked_candidates") or [])
        if summary:
            lines.append(f"- `{task['leaderboard_id']}`: {summary}")
    return "\n".join(lines) + "\n"
