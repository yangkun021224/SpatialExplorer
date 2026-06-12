"""Human and machine handoff for real leaderboard run readiness."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from spatial_explorer.agent_runtime.leaderboard_scope import (
    ACTIVE_LEADERBOARD_IDS,
    EXCLUDED_LEADERBOARD_IDS,
    EXCLUDED_LEADERBOARD_REASONS,
)


REAL_RUN_READINESS_HANDOFF_SCHEMA_VERSION = "agent_runtime_real_run_readiness_handoff.v1"


def _status_counts(payload: dict[str, Any]) -> dict[str, int]:
    return {
        str(key): int(value)
        for key, value in (payload.get("status_counts") or {}).items()
    }


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _count_commands(task: dict[str, Any]) -> int:
    if "command_count" in task:
        return int(task.get("command_count") or 0)
    return len(task.get("planned_commands") or [])


def _external_resources_for_task(leaderboard_id: str) -> list[str]:
    if leaderboard_id not in EXCLUDED_LEADERBOARD_IDS:
        return []
    return [
        (
            "simMERFISH_20.RDS with R-side gtSpotTopics spot-level composition "
            "truth for MERFISH Figure 3B."
        ),
        "Matching MERFISH method prediction tables for paper-exact JSD/RMSE scoring.",
        (
            "Candidate source noted by local audit: "
            "https://drive.google.com/file/d/1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/view"
        ),
        (
            "Suggested placement after user download: "
            "data/datasets/Deconvolution/STdeconv_benchmark-main/"
            "STdeconv_benchmark-main/methods/"
        ),
    ]


def _warning_summary(
    *,
    scorer_preflight: dict[str, Any],
    consistency_audit: dict[str, Any],
    artifact_dependency_audit: dict[str, Any],
) -> list[str]:
    warnings: list[str] = []
    unsupported_count = int(scorer_preflight.get("unsupported_metric_count") or 0)
    if unsupported_count:
        warnings.append(
            f"{unsupported_count} unsupported paper metrics remain warning-only "
            "for start readiness; they limit paper-wide claim scope."
        )
    issue_counts = consistency_audit.get("issue_counts") or {}
    if issue_counts:
        warnings.append(f"consistency_audit issue_counts={dict(sorted(issue_counts.items()))}")
    dependency_warnings = artifact_dependency_audit.get("warning_counts") or {}
    if dependency_warnings:
        warnings.append(
            "artifact_dependency_audit warning_counts="
            f"{dict(sorted(dependency_warnings.items()))}"
        )
    return warnings


def build_real_run_readiness_handoff(
    *,
    manifest: dict[str, Any],
    selection_report: dict[str, Any],
    readiness_report: dict[str, Any],
    execution_manifest: dict[str, Any],
    scoring_gate: dict[str, Any],
    scorer_preflight: dict[str, Any],
    scorer_input_audit: dict[str, Any],
    scorer_input_resolution_audit: dict[str, Any],
    scorer_input_mapping_gate: dict[str, Any],
    consistency_audit: dict[str, Any],
    artifact_dependency_audit: dict[str, Any],
    preflight_gate: dict[str, Any],
    partial_run_readiness: dict[str, Any],
    partial_run_command_audit: dict[str, Any],
    cci_scope_resolution_audit: dict[str, Any],
) -> dict[str, Any]:
    """Build a no-execution readiness handoff from retained JSON artifacts."""

    execution_counts = _status_counts(execution_manifest)
    scorer_input_counts = _status_counts(scorer_input_audit)
    planned_commands = int(execution_manifest.get("command_count") or 0)
    explicit_scorer_inputs = int(scorer_input_counts.get("explicit_scorer_inputs") or 0)
    tasks_by_preflight = _tasks_by_id(preflight_gate)
    tasks_by_scoring = _tasks_by_id(scoring_gate)
    tasks_by_scorer = _tasks_by_id(scorer_preflight)
    task_rows: list[dict[str, Any]] = []
    function_counts: Counter[str] = Counter()

    for task in execution_manifest.get("tasks") or []:
        leaderboard_id = str(task.get("leaderboard_id") or "")
        function = str(task.get("function") or "")
        scope_status = "excluded" if leaderboard_id in EXCLUDED_LEADERBOARD_IDS else "active"
        function_counts[function] += 1
        preflight_task = tasks_by_preflight.get(leaderboard_id, {})
        scoring_task = tasks_by_scoring.get(leaderboard_id, {})
        scorer_task = tasks_by_scorer.get(leaderboard_id, {})
        start_status = str(task.get("manifest_status") or "")
        blockers = [
            str(reason)
            for reason in task.get("blocked_reasons") or []
            if str(reason)
        ]
        blockers.extend(
            str(blocker.get("detail") or blocker)
            for blocker in preflight_task.get("blockers") or []
        )
        task_rows.append(
            {
                "leaderboard_id": leaderboard_id,
                "function": function,
                "scope_status": scope_status,
                "start_status": start_status,
                "display_start_status": (
                    "excluded_historical" if scope_status == "excluded" else start_status
                ),
                "fresh_execution_status": task.get("fresh_execution_status", ""),
                "readiness_status": task.get("readiness_status", ""),
                "candidate_count": int(task.get("candidate_count") or 0),
                "command_count": _count_commands(task),
                "scoring_candidate_count": int(
                    scoring_task.get("candidate_count")
                    or len(scoring_task.get("scoring_candidates") or [])
                    or 0
                ),
                "real_run_allowed_after_confirmation": (
                    preflight_task.get("real_run_allowed") is True
                ),
                "unsupported_metric_count": int(
                    scorer_task.get("unsupported_metric_count") or 0
                ),
                "blockers": sorted(set(blockers)),
                "required_external_resources": _external_resources_for_task(
                    leaderboard_id
                ),
            }
        )

    blocker_counts = {
        str(key): int(value)
        for key, value in (preflight_gate.get("blocker_counts") or {}).items()
    }
    confirmation_required = (
        preflight_gate.get("user_confirmed") is not True
        or blocker_counts.get("missing_user_confirmation", 0) > 0
    )
    return {
        "schema_version": REAL_RUN_READINESS_HANDOFF_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "would_update_selection": False,
        "leaderboard_count": int(manifest.get("leaderboard_count") or len(task_rows)),
        "active_leaderboard_count": len(ACTIVE_LEADERBOARD_IDS),
        "excluded_leaderboard_count": len(EXCLUDED_LEADERBOARD_IDS),
        "excluded_leaderboards": [
            {"leaderboard_id": leaderboard_id, "reason": reason}
            for leaderboard_id, reason in sorted(EXCLUDED_LEADERBOARD_REASONS.items())
        ],
        "function_counts": dict(sorted(function_counts.items())),
        "selection_status_counts": _status_counts(selection_report),
        "readiness_status_counts": _status_counts(readiness_report),
        "execution_status_counts": execution_counts,
        "scoring_status_counts": _status_counts(scoring_gate),
        "planned_task_count": int(execution_counts.get("planned") or 0),
        "blocked_task_count": int(execution_counts.get("blocked") or 0),
        "needs_resource_review_task_count": int(
            execution_counts.get("needs_resource_review") or 0
        ),
        "planned_command_count": planned_commands,
        "scoring_candidate_count": int(
            scoring_gate.get("candidate_count")
            or scoring_gate.get("scoring_candidate_count")
            or planned_commands
        ),
        "scorer_input_command_count": int(scorer_input_audit.get("command_count") or 0),
        "explicit_scorer_input_count": explicit_scorer_inputs,
        "scorer_input_audit_status": scorer_input_audit.get("audit_status", ""),
        "scorer_input_resolution_status": scorer_input_resolution_audit.get(
            "resolution_status",
            "",
        ),
        "mapping_gate_status": scorer_input_mapping_gate.get("gate_status", ""),
        "mapping_apply_allowed": scorer_input_mapping_gate.get("apply_allowed") is True,
        "cci_scope_status": cci_scope_resolution_audit.get("audit_status", ""),
        "consistency_audit_status": consistency_audit.get("audit_status", ""),
        "artifact_dependency_audit_status": artifact_dependency_audit.get(
            "audit_status",
            "",
        ),
        "artifact_dependency_error_counts": dict(
            sorted((artifact_dependency_audit.get("error_counts") or {}).items())
        ),
        "real_run_allowed": preflight_gate.get("real_run_allowed") is True,
        "formal_full_set_allowed": preflight_gate.get("formal_full_set_allowed") is True,
        "any_task_runnable_without_confirmation": (
            preflight_gate.get("any_task_runnable") is True
        ),
        "confirmation_required": confirmation_required,
        "blocker_counts": blocker_counts,
        "partial_run_preview_status": partial_run_readiness.get("preview_status", ""),
        "partial_run_command_audit_status": partial_run_command_audit.get(
            "audit_status",
            "",
        ),
        "unsupported_metric_warning_count": int(
            scorer_preflight.get("unsupported_metric_count") or 0
        ),
        "warnings": _warning_summary(
            scorer_preflight=scorer_preflight,
            consistency_audit=consistency_audit,
            artifact_dependency_audit=artifact_dependency_audit,
        ),
        "tasks": task_rows,
    }


def render_real_run_readiness_handoff_markdown(payload: dict[str, Any]) -> str:
    """Render the readiness handoff as a compact Markdown report."""

    planned = payload["planned_task_count"]
    active = payload.get("active_leaderboard_count") or planned
    excluded = payload.get("excluded_leaderboard_count") or 0
    blocked = payload["blocked_task_count"]
    needs_review = payload["needs_resource_review_task_count"]
    commands = payload["planned_command_count"]
    scorer_inputs = payload["explicit_scorer_input_count"]
    scorer_total = payload["scorer_input_command_count"]
    lines = [
        "# Agent Runtime Real-Run Readiness Handoff",
        "",
        "This is a no-execution handoff generated from retained Agent runtime JSON artifacts.",
        (
            "Do not run the formal active "
            f"{active} leaderboard validations until the user explicitly confirms."
        ),
        "",
        "## Current Gate",
        "",
        f"- Active scope: {active} planned leaderboards; excluded historical scope: {excluded}.",
        f"- Startable active scope after explicit confirmation: {planned}/{active}.",
        f"- Retained historical blocked/excluded scopes: {blocked}; needs_resource_review={needs_review}.",
        f"- Command manifest: {commands} planned commands.",
        f"- Scorer inputs: {scorer_inputs}/{scorer_total} explicit scorer inputs.",
        f"- Real-run gate: real_run_allowed={payload['real_run_allowed']}, formal_full_set_allowed={payload['formal_full_set_allowed']}.",
        f"- Confirmation required: {payload['confirmation_required']}.",
        f"- Consistency audit: {payload['consistency_audit_status']}.",
        f"- Artifact dependency audit: {payload['artifact_dependency_audit_status']} errors={payload['artifact_dependency_error_counts']}.",
        f"- Scorer mapping gate: {payload['mapping_gate_status']} apply_allowed={payload['mapping_apply_allowed']}.",
        f"- CCI DLPFC scope audit: {payload['cci_scope_status']}.",
        "",
        "## Excluded Historical Resource Note",
        "",
    ]
    blocked_tasks = [
        task for task in payload["tasks"]
        if task.get("scope_status") == "excluded" or task.get("start_status") == "blocked"
    ]
    if not blocked_tasks:
        lines.append("- No excluded or blocked tasks recorded.")
    for task in blocked_tasks:
        if task.get("scope_status") == "excluded":
            reason = EXCLUDED_LEADERBOARD_REASONS.get(str(task["leaderboard_id"]), "")
            lines.append(
                f"- `{task['leaderboard_id']}`: excluded from Active9"
                + (f" (`{reason}`)" if reason else "")
                + "; retained only as historical provenance."
            )
        else:
            lines.append(f"- `{task['leaderboard_id']}`: " + "; ".join(task["blockers"]))
        for resource in task.get("required_external_resources") or []:
            lines.append(f"  - {resource}")
    lines.extend(
        [
            "",
            "## Claim Warnings",
            "",
        ]
    )
    if payload.get("warnings"):
        for warning in payload["warnings"]:
            lines.append(f"- {warning}")
    else:
        lines.append("- No retained warning counts.")
    lines.extend(
        [
            "- unsupported paper metrics remain warning-only for start readiness; they still restrict final paper-wide claims.",
            "",
            "## Task Matrix",
            "",
            "| leaderboard_id | function | status | commands | after confirmation | unsupported metrics |",
            "| --- | --- | ---: | ---: | --- | ---: |",
        ]
    )
    for task in payload["tasks"]:
        lines.append(
            "| `{leaderboard}` | `{function}` | `{status}` | {commands} | {allowed} | {unsupported} |".format(
                leaderboard=task["leaderboard_id"],
                function=task["function"],
                status=task.get("display_start_status") or task["start_status"],
                commands=task["command_count"],
                allowed=task["real_run_allowed_after_confirmation"],
                unsupported=task["unsupported_metric_count"],
            )
        )
    lines.extend(
        [
            "",
            "## Next Action",
            "",
            "- If the user wants a confirmed run, the retained gate can start the 9 active planned scopes after explicit confirmation.",
            "- Do not restore the old 10/10 target unless MERFISH Figure 3B is explicitly re-added and paper-exact resources are validated first.",
            "",
        ]
    )
    return "\n".join(lines)
