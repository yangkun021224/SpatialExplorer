"""No-execution preview for confirmed partial Agent runtime runs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


PARTIAL_RUN_READINESS_SCHEMA_VERSION = "agent_runtime_partial_run_readiness.v1"


@dataclass(frozen=True)
class PartialRunReadinessTask:
    leaderboard_id: str
    function: str
    manifest_status: str
    preview_action: str
    command_count: int
    real_run_allowed: bool
    blockers: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimePartialRunReadinessPreview:
    tasks: list[PartialRunReadinessTask]
    preview_status: str
    user_confirmed: bool
    formal_full_set_allowed: bool
    any_task_runnable: bool
    blocker_counts: dict[str, int]
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False
    would_update_selection: bool = False

    def __post_init__(self) -> None:
        if (
            self.executes_tools
            or self.would_execute
            or self.would_score
            or self.would_update_selection
        ):
            raise ValueError("Partial-run readiness preview must remain non-executable")

    def runnable_tasks(self) -> list[PartialRunReadinessTask]:
        return [
            task
            for task in self.tasks
            if task.preview_action == "run_when_confirmed"
        ]

    def skipped_tasks(self) -> list[PartialRunReadinessTask]:
        return [
            task
            for task in self.tasks
            if task.preview_action != "run_when_confirmed"
        ]

    def to_dict(self) -> dict[str, Any]:
        runnable = self.runnable_tasks()
        skipped = self.skipped_tasks()
        return {
            "schema_version": PARTIAL_RUN_READINESS_SCHEMA_VERSION,
            "preview_status": self.preview_status,
            "user_confirmed": self.user_confirmed,
            "formal_full_set_allowed": self.formal_full_set_allowed,
            "any_task_runnable": self.any_task_runnable,
            "runnable_task_count": len(runnable),
            "runnable_command_count": sum(task.command_count for task in runnable),
            "skipped_task_count": len(skipped),
            "skipped_command_count": sum(task.command_count for task in skipped),
            "blocker_counts": dict(sorted(self.blocker_counts.items())),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _blocker_counts(preflight_gate: dict[str, Any]) -> dict[str, int]:
    return {
        str(key): int(value)
        for key, value in (preflight_gate.get("blocker_counts") or {}).items()
    }


def _execution_tasks_by_id(
    execution_manifest: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in execution_manifest.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _preview_status(preflight_gate: dict[str, Any]) -> str:
    dependency_errors = preflight_gate.get("artifact_dependency_error_counts") or {}
    if preflight_gate.get("artifact_dependency_audit_status") != "passed":
        return "blocked_dependency_audit"
    if dependency_errors:
        return "blocked_dependency_audit"
    if preflight_gate.get("user_confirmed") is not True:
        return "blocked_without_user_confirmation"
    if preflight_gate.get("formal_full_set_allowed") is True:
        return "full_run_ready"
    if preflight_gate.get("any_task_runnable") is True:
        return "partial_run_ready"
    return "blocked_no_runnable_tasks"


def _preview_action(task: dict[str, Any], *, global_status: str) -> str:
    if global_status.startswith("blocked_"):
        return "skip_global_blocked"
    if task.get("real_run_allowed") is True:
        return "run_when_confirmed"
    status = str(task.get("manifest_status") or "")
    if status == "blocked":
        return "skip_blocked"
    if status == "needs_resource_review":
        return "skip_resource_review"
    return "skip_task_preflight_blocked"


def build_partial_run_readiness_preview(
    *,
    execution_manifest: dict[str, Any],
    preflight_gate: dict[str, Any],
) -> AgentRuntimePartialRunReadinessPreview:
    """Preview runnable/skipped tasks for a future confirmed run without executing."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if preflight_gate.get("schema_version") != "agent_runtime_real_run_preflight_gate.v1":
        raise ValueError("expected agent_runtime_real_run_preflight_gate.v1")

    status = _preview_status(preflight_gate)
    execution_by_id = _execution_tasks_by_id(execution_manifest)
    tasks = []
    for preflight_task in preflight_gate.get("tasks") or []:
        leaderboard_id = str(preflight_task.get("leaderboard_id") or "")
        execution_task = execution_by_id.get(leaderboard_id, {})
        command_count = len(execution_task.get("planned_commands") or [])
        tasks.append(
            PartialRunReadinessTask(
                leaderboard_id=leaderboard_id,
                function=str(
                    preflight_task.get("function")
                    or execution_task.get("function")
                    or ""
                ),
                manifest_status=str(
                    preflight_task.get("manifest_status")
                    or execution_task.get("manifest_status")
                    or ""
                ),
                preview_action=_preview_action(preflight_task, global_status=status),
                command_count=command_count,
                real_run_allowed=preflight_task.get("real_run_allowed") is True,
                blockers=[
                    dict(blocker)
                    for blocker in preflight_task.get("blockers") or []
                ],
            )
        )

    counts = _blocker_counts(preflight_gate)
    dependency_errors = preflight_gate.get("artifact_dependency_error_counts") or {}
    if status == "blocked_dependency_audit":
        if dependency_errors:
            counts["artifact_dependency_audit_error"] = counts.get(
                "artifact_dependency_audit_error",
                0,
            ) + 1
        else:
            counts["artifact_dependency_audit_failed"] = counts.get(
                "artifact_dependency_audit_failed",
                0,
            ) + 1

    return AgentRuntimePartialRunReadinessPreview(
        tasks=tasks,
        preview_status=status,
        user_confirmed=preflight_gate.get("user_confirmed") is True,
        formal_full_set_allowed=preflight_gate.get("formal_full_set_allowed") is True,
        any_task_runnable=preflight_gate.get("any_task_runnable") is True,
        blocker_counts=counts,
    )
