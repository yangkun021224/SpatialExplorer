"""Current active-9 scope and representative real-run status report."""

from __future__ import annotations

from collections import Counter
from typing import Any

from spatial_explorer.agent_runtime.leaderboard_scope import (
    ACTIVE_LEADERBOARD_IDS,
    EXCLUDED_LEADERBOARD_REASONS,
)


ACTIVE9_STATUS_REPORT_SCHEMA_VERSION = "agent_runtime_active9_status_report.v1"


def _manifest_ids(manifest: dict[str, Any]) -> list[str]:
    return [
        str(item.get("leaderboard_id") or "")
        for item in manifest.get("leaderboards") or []
        if item.get("leaderboard_id")
    ]


def _function_by_id(manifest: dict[str, Any]) -> dict[str, str]:
    return {
        str(item.get("leaderboard_id") or ""): str(item.get("function") or "")
        for item in manifest.get("leaderboards") or []
        if item.get("leaderboard_id")
    }


def _representative_tasks(claim_gate: dict[str, Any]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for task in claim_gate.get("tasks") or []:
        tasks.append(
            {
                "leaderboard_id": str(task.get("leaderboard_id") or ""),
                "function": str(task.get("function") or ""),
                "claim_ready": bool(task.get("claim_ready")),
                "selected_tool_id": str(task.get("selected_tool_id") or ""),
                "selected_runtime_tool_id": str(task.get("selected_runtime_tool_id") or ""),
                "selected_metrics": dict(task.get("selected_metrics") or {}),
                "ranked_count": int(task.get("ranked_count") or 0),
                "blocked_count": int(task.get("blocked_count") or 0),
            }
        )
    return tasks


def _unsupported_by_task(scorer_preflight: dict[str, Any]) -> dict[str, int]:
    return {
        str(task.get("leaderboard_id") or ""): int(task.get("unsupported_metric_count") or 0)
        for task in scorer_preflight.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _readiness_by_task(readiness_handoff: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in readiness_handoff.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _paper_gap_by_task(paper_target_gap_report: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not paper_target_gap_report:
        return {}
    return {
        str(task.get("leaderboard_id") or ""): dict(task.get("target_summary") or {})
        for task in paper_target_gap_report.get("tasks") or []
        if task.get("leaderboard_id")
    }


def build_active9_status_report(
    *,
    manifest: dict[str, Any],
    readiness_handoff: dict[str, Any],
    scorer_preflight: dict[str, Any],
    representative_claim_gate: dict[str, Any],
    representative_paper_target_gap_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a compact no-execution status report for the current phase."""

    manifest_ids = set(_manifest_ids(manifest))
    active_ids = set(ACTIVE_LEADERBOARD_IDS)
    excluded_ids = set(EXCLUDED_LEADERBOARD_REASONS)
    function_by_id = _function_by_id(manifest)
    scope_errors: list[str] = []
    if manifest_ids != active_ids | excluded_ids:
        scope_errors.append("manifest_ids_do_not_match_active_plus_excluded_scope")
    if active_ids & excluded_ids:
        scope_errors.append("active_and_excluded_scope_overlap")

    representative_tasks = _representative_tasks(representative_claim_gate)
    paper_gap_by_task = _paper_gap_by_task(representative_paper_target_gap_report)
    for task in representative_tasks:
        summary = paper_gap_by_task.get(task["leaderboard_id"], {})
        task["paper_target_summary"] = {
            "beaten": int(summary.get("beaten") or 0),
            "not_beaten": int(summary.get("not_beaten") or 0),
            "missing_agent_metric": int(summary.get("missing_agent_metric") or 0),
        }
    representative_ready = sum(1 for task in representative_tasks if task["claim_ready"])
    unsupported_by_task = _unsupported_by_task(scorer_preflight)
    readiness_by_task = _readiness_by_task(readiness_handoff)
    active_leaderboards = []
    for leaderboard_id in ACTIVE_LEADERBOARD_IDS:
        readiness = readiness_by_task.get(leaderboard_id, {})
        active_leaderboards.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": function_by_id.get(leaderboard_id, ""),
                "start_status": str(readiness.get("start_status") or ""),
                "command_count": int(readiness.get("command_count") or 0),
                "unsupported_metric_count": int(unsupported_by_task.get(leaderboard_id, 0)),
                "after_confirmation_runnable": bool(
                    readiness.get("after_confirmation_runnable")
                    or readiness.get("real_run_allowed_after_confirmation")
                ),
            }
        )

    function_counts = Counter(item["function"] for item in active_leaderboards)
    return {
        "schema_version": ACTIVE9_STATUS_REPORT_SCHEMA_VERSION,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "manifest_scope_status": "aligned" if not scope_errors else "mismatch",
        "scope_errors": scope_errors,
        "active_leaderboard_count": len(active_leaderboards),
        "excluded_leaderboard_count": len(EXCLUDED_LEADERBOARD_REASONS),
        "active_function_counts": dict(sorted(function_counts.items())),
        "active_leaderboards": active_leaderboards,
        "excluded_leaderboards": [
            {"leaderboard_id": leaderboard_id, "reason": reason}
            for leaderboard_id, reason in sorted(EXCLUDED_LEADERBOARD_REASONS.items())
        ],
        "unsupported_metric_warning_count": int(
            scorer_preflight.get("unsupported_metric_count") or 0
        ),
        "readiness_real_run_allowed": bool(readiness_handoff.get("real_run_allowed")),
        "readiness_confirmation_required": bool(
            readiness_handoff.get("confirmation_required")
        ),
        "representative_status": (
            "claim_ready"
            if representative_tasks and representative_ready == len(representative_tasks)
            else "not_claim_ready"
        ),
        "representative_task_count": len(representative_tasks),
        "representative_claim_ready_count": representative_ready,
        "representative_overall_claim_ready": bool(
            representative_claim_gate.get("overall_claim_ready")
        ),
        "representative_paper_target_count": int(
            (representative_paper_target_gap_report or {}).get("target_count") or 0
        ),
        "representative_paper_target_beaten_count": int(
            (representative_paper_target_gap_report or {}).get("beaten_target_count") or 0
        ),
        "representative_paper_target_not_beaten_count": int(
            (representative_paper_target_gap_report or {}).get("not_beaten_target_count") or 0
        ),
        "representative_paper_target_missing_metric_count": int(
            (representative_paper_target_gap_report or {}).get(
                "missing_agent_metric_target_count"
            )
            or 0
        ),
        "representative_tasks": representative_tasks,
    }


def _format_metrics(metrics: dict[str, Any]) -> str:
    parts = []
    for key, value in metrics.items():
        if isinstance(value, float):
            parts.append(f"{key}={value:.6f}")
        else:
            parts.append(f"{key}={value}")
    return ", ".join(parts)


def render_active9_status_report_markdown(payload: dict[str, Any]) -> str:
    """Render the active-9 status report for review."""

    lines = [
        "# Active9 Status Report",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- manifest scope: `{payload['manifest_scope_status']}`",
        f"- active leaderboards: `{payload['active_leaderboard_count']}`",
        f"- excluded leaderboards: `{payload['excluded_leaderboard_count']}`",
        "- representative claim-ready: "
        f"`{payload['representative_claim_ready_count']}/{payload['representative_task_count']}`",
        "- representative paper targets beaten: "
        f"`{payload['representative_paper_target_beaten_count']}/{payload['representative_paper_target_count']}`",
        "- claim boundary: strict claim-ready validates artifacts, scorer inputs, "
        "and post-run gates; it is not the same as beating the best paper baseline.",
        f"- tracked unsupported paper metrics: `{payload['unsupported_metric_warning_count']}`",
        f"- real-run allowed now: `{str(payload['readiness_real_run_allowed']).lower()}`",
        f"- confirmation required: `{str(payload['readiness_confirmation_required']).lower()}`",
        "",
        "## Active Scope",
        "",
        "| leaderboard | function | start | commands | runnable after confirmation | unsupported metrics |",
        "|---|---|---:|---:|---|---:|",
    ]
    for item in payload.get("active_leaderboards") or []:
        lines.append(
            "| `{leaderboard_id}` | `{function}` | `{start_status}` | {command_count} | {runnable} | {unsupported} |".format(
                leaderboard_id=item["leaderboard_id"],
                function=item["function"],
                start_status=item["start_status"],
                command_count=item["command_count"],
                runnable=str(item["after_confirmation_runnable"]).lower(),
                unsupported=item["unsupported_metric_count"],
            )
        )

    lines.extend(["", "## Excluded Scope", ""])
    for item in payload.get("excluded_leaderboards") or []:
        lines.append(f"- `{item['leaderboard_id']}`: `{item['reason']}`")

    lines.extend(
        [
            "",
            "## Representative Real Runs",
            "",
            "| leaderboard | claim-ready | selected tool | paper targets beaten | selected metrics |",
            "|---|---|---|---:|---|",
        ]
    )
    for item in payload.get("representative_tasks") or []:
        paper_summary = item.get("paper_target_summary") or {}
        lines.append(
            "| `{leaderboard_id}` | {claim_ready} | `{tool}` | {paper_beaten}/{paper_total} | {metrics} |".format(
                leaderboard_id=item["leaderboard_id"],
                claim_ready=str(item["claim_ready"]).lower(),
                tool=item["selected_tool_id"],
                paper_beaten=int(paper_summary.get("beaten") or 0),
                paper_total=int(paper_summary.get("beaten") or 0)
                + int(paper_summary.get("not_beaten") or 0)
                + int(paper_summary.get("missing_agent_metric") or 0),
                metrics=_format_metrics(item["selected_metrics"]),
            )
        )
    return "\n".join(lines) + "\n"
