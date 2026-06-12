"""Real-run preflight gate for Agent runtime leaderboard execution."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from spatial_explorer.agent_runtime.leaderboard_scope import active_leaderboard_count


PREFLIGHT_GATE_SCHEMA_VERSION = "agent_runtime_real_run_preflight_gate.v1"
EXPECTED_INPUT_SCHEMAS = {
    "execution_manifest": "agent_runtime_execution_manifest.v1",
    "scoring_gate": "agent_runtime_scoring_arbitration_gate.v1",
    "consistency_audit": "agent_runtime_consistency_audit.v1",
    "artifact_dependency_audit": "agent_runtime_artifact_dependency_audit.v1",
}


@dataclass(frozen=True)
class PreflightBlocker:
    blocker_type: str
    detail: str
    command_id: str = ""
    input_name: str = ""

    def __post_init__(self) -> None:
        if not self.blocker_type:
            raise ValueError("PreflightBlocker.blocker_type is required")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskPreflightGate:
    leaderboard_id: str
    function: str
    manifest_status: str
    candidate_count: int
    command_count: int
    unresolved_required_inputs: list[dict[str, Any]]
    blockers: list[PreflightBlocker]
    real_run_allowed: bool = False
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.leaderboard_id:
            raise ValueError("TaskPreflightGate.leaderboard_id is required")
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("TaskPreflightGate must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "manifest_status": self.manifest_status,
            "candidate_count": self.candidate_count,
            "command_count": self.command_count,
            "unresolved_required_inputs": list(self.unresolved_required_inputs),
            "blockers": [blocker.to_dict() for blocker in self.blockers],
            "real_run_allowed": self.real_run_allowed,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class AgentRuntimeRealRunPreflightGate:
    tasks: list[TaskPreflightGate]
    user_confirmed: bool
    consistency_audit_status: str
    artifact_dependency_audit_status: str = "not_provided"
    artifact_dependency_error_counts: dict[str, int] = field(default_factory=dict)
    global_blockers: list[PreflightBlocker] = field(default_factory=list)
    real_run_allowed: bool = False
    formal_full_set_allowed: bool = False
    any_task_runnable: bool = False
    would_execute: bool = False
    would_score: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if self.would_execute or self.would_score or self.executes_tools:
            raise ValueError("AgentRuntimeRealRunPreflightGate must remain non-executable")

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.manifest_status] = counts.get(task.manifest_status, 0) + 1
        return dict(sorted(counts.items()))

    def blocker_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for blocker in self.global_blockers:
            counts[blocker.blocker_type] = counts.get(blocker.blocker_type, 0) + 1
        for task in self.tasks:
            for blocker in task.blockers:
                counts[blocker.blocker_type] = counts.get(blocker.blocker_type, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": PREFLIGHT_GATE_SCHEMA_VERSION,
            "real_run_allowed": self.real_run_allowed,
            "formal_full_set_allowed": self.formal_full_set_allowed,
            "any_task_runnable": self.any_task_runnable,
            "user_confirmed": self.user_confirmed,
            "consistency_audit_status": self.consistency_audit_status,
            "artifact_dependency_audit_status": self.artifact_dependency_audit_status,
            "artifact_dependency_error_counts": dict(
                sorted(self.artifact_dependency_error_counts.items())
            ),
            "task_count": len(self.tasks),
            "status_counts": self.status_counts(),
            "blocker_counts": self.blocker_counts(),
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "executes_tools": self.executes_tools,
            "global_blockers": [blocker.to_dict() for blocker in self.global_blockers],
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _ensure_no_execution_flag(payload: dict[str, Any], *, context: str) -> list[PreflightBlocker]:
    blockers: list[PreflightBlocker] = []
    for flag in ("executes_tools", "would_execute", "would_score", "would_update_selection"):
        if payload.get(flag) is True:
            blockers.append(
                PreflightBlocker(
                    blocker_type="execution_flag_violation",
                    detail=f"{context} has {flag}=true",
                )
            )
    return blockers


def _schema_blocker(
    payload: dict[str, Any],
    *,
    context: str,
) -> PreflightBlocker | None:
    expected = EXPECTED_INPUT_SCHEMAS[context]
    actual = payload.get("schema_version")
    if actual == expected:
        return None
    return PreflightBlocker(
        blocker_type="schema_mismatch",
        detail=f"{context} schema_version={actual!r}; expected {expected!r}.",
    )


def _unresolved_required_inputs(task: dict[str, Any]) -> list[dict[str, Any]]:
    unresolved: list[dict[str, Any]] = []
    for command in task.get("planned_commands") or []:
        command_id = str(command.get("command_id") or "")
        for item in command.get("required_inputs") or []:
            value = str(item.get("value") or "")
            status = str(item.get("status") or "")
            if item.get("required", True) and (
                status == "unresolved_placeholder" or value.startswith("<REQUIRED:")
            ):
                unresolved.append(
                    {
                        "command_id": command_id,
                        "tool_id": command.get("tool_id"),
                        "input_name": item.get("name"),
                        "argument": item.get("argument"),
                        "value": value,
                    }
                )
    return unresolved


def _task_blockers(
    task: dict[str, Any],
    *,
    scoring_task: dict[str, Any] | None,
    consistency_task: dict[str, Any] | None,
) -> list[PreflightBlocker]:
    blockers: list[PreflightBlocker] = []
    status = str(task.get("manifest_status") or "")
    if status == "blocked":
        for reason in task.get("blocked_reasons") or ["Task is blocked in execution manifest."]:
            blockers.append(
                PreflightBlocker(
                    blocker_type="task_blocked",
                    detail=str(reason),
                )
            )
    elif status == "needs_resource_review":
        for reason in task.get("blocked_reasons") or ["Task needs resource review."]:
            blockers.append(
                PreflightBlocker(
                    blocker_type="needs_resource_review",
                    detail=str(reason),
                )
            )
    elif status == "needs_runner_adapter":
        reasons = [str(reason) for reason in task.get("blocked_reasons") or []]
        adapter_reason = next(
            (
                reason
                for reason in reasons
                if "runner adapter" in reason.lower()
            ),
            "Task needs a runner adapter.",
        )
        if reasons:
            adapter_reason = adapter_reason + " Related notes: " + " | ".join(
                reason for reason in reasons if reason != adapter_reason
            )
        blockers.append(
            PreflightBlocker(
                blocker_type="needs_runner_adapter",
                detail=adapter_reason,
            )
        )

    for item in _unresolved_required_inputs(task):
        blockers.append(
            PreflightBlocker(
                blocker_type="unresolved_required_input",
                detail=str(item["value"]),
                command_id=str(item["command_id"]),
                input_name=str(item["input_name"] or ""),
            )
        )

    if scoring_task is None:
        blockers.append(
            PreflightBlocker(
                blocker_type="missing_scoring_gate_task",
                detail="No matching scoring/arbitration gate task.",
            )
        )

    if consistency_task is None:
        blockers.append(
            PreflightBlocker(
                blocker_type="missing_consistency_audit_task",
                detail="No matching consistency-audit task.",
            )
        )
    else:
        for issue in consistency_task.get("issues") or []:
            if str(issue.get("severity") or "") != "error":
                continue
            blockers.append(
                PreflightBlocker(
                    blocker_type="consistency_audit_issue",
                    detail=str(issue.get("detail") or issue),
                )
            )
    return blockers


def _task_gate(
    task: dict[str, Any],
    *,
    scoring_task: dict[str, Any] | None,
    consistency_task: dict[str, Any] | None,
) -> TaskPreflightGate:
    blockers = _task_blockers(
        task,
        scoring_task=scoring_task,
        consistency_task=consistency_task,
    )
    blockers.extend(
        _ensure_no_execution_flag(
            task,
            context=f"execution task {task.get('leaderboard_id')!r}",
        )
    )
    unresolved = _unresolved_required_inputs(task)
    allowed = (
        str(task.get("manifest_status") or "") == "planned"
        and not blockers
        and not unresolved
    )
    return TaskPreflightGate(
        leaderboard_id=str(task.get("leaderboard_id") or ""),
        function=str(task.get("function") or ""),
        manifest_status=str(task.get("manifest_status") or ""),
        candidate_count=int(task.get("candidate_count") or 0),
        command_count=len(task.get("planned_commands") or []),
        unresolved_required_inputs=unresolved,
        blockers=blockers,
        real_run_allowed=allowed,
    )


def build_real_run_preflight_gate(
    *,
    execution_manifest: dict[str, Any],
    scoring_gate: dict[str, Any],
    consistency_audit: dict[str, Any],
    artifact_dependency_audit: dict[str, Any] | None = None,
    user_confirmed: bool = False,
) -> AgentRuntimeRealRunPreflightGate:
    """Build a conservative real-run preflight gate without executing anything."""

    global_blockers: list[PreflightBlocker] = []
    for artifact_name, artifact in (
        ("execution_manifest", execution_manifest),
        ("scoring_gate", scoring_gate),
        ("consistency_audit", consistency_audit),
        *(
            (("artifact_dependency_audit", artifact_dependency_audit),)
            if artifact_dependency_audit is not None
            else ()
        ),
    ):
        schema_blocker = _schema_blocker(artifact, context=artifact_name)
        if schema_blocker is not None:
            global_blockers.append(schema_blocker)
        global_blockers.extend(_ensure_no_execution_flag(artifact, context=artifact_name))

    if not user_confirmed:
        global_blockers.append(
            PreflightBlocker(
                blocker_type="missing_user_confirmation",
                detail=(
                    "User has not explicitly approved running the real "
                    f"{active_leaderboard_count()} active leaderboard experiments."
                ),
            )
        )

    consistency_status = str(consistency_audit.get("audit_status") or "")
    if consistency_status != "passed":
        global_blockers.append(
            PreflightBlocker(
                blocker_type="consistency_audit_failed",
                detail=f"Consistency audit status is {consistency_status!r}.",
            )
        )
    artifact_dependency_status = "not_provided"
    artifact_dependency_error_counts: dict[str, int] = {}
    if artifact_dependency_audit is not None:
        artifact_dependency_status = str(
            artifact_dependency_audit.get("audit_status") or ""
        )
        artifact_dependency_error_counts = {
            str(key): int(value)
            for key, value in (
                artifact_dependency_audit.get("error_counts") or {}
            ).items()
        }
        if artifact_dependency_status != "passed":
            global_blockers.append(
                PreflightBlocker(
                    blocker_type="artifact_dependency_audit_failed",
                    detail=(
                        "Artifact dependency audit status is "
                        f"{artifact_dependency_status!r}."
                    ),
                )
            )
        if artifact_dependency_error_counts:
            global_blockers.append(
                PreflightBlocker(
                    blocker_type="artifact_dependency_audit_error",
                    detail=(
                        "Artifact dependency audit has error_counts="
                        f"{dict(sorted(artifact_dependency_error_counts.items()))!r}."
                    ),
                )
            )

    scoring_by_id = {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in scoring_gate.get("tasks") or []
        if task.get("leaderboard_id")
    }
    consistency_by_id = {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in consistency_audit.get("tasks") or []
        if task.get("leaderboard_id")
    }
    tasks = [
        _task_gate(
            dict(task),
            scoring_task=scoring_by_id.get(str(task.get("leaderboard_id") or "")),
            consistency_task=consistency_by_id.get(str(task.get("leaderboard_id") or "")),
        )
        for task in execution_manifest.get("tasks") or []
    ]
    formal_full_set_allowed = (
        user_confirmed
        and consistency_status == "passed"
        and not global_blockers
        and bool(tasks)
        and all(task.real_run_allowed for task in tasks)
    )
    any_task_runnable = (
        user_confirmed
        and consistency_status == "passed"
        and not global_blockers
        and any(task.real_run_allowed for task in tasks)
    )
    return AgentRuntimeRealRunPreflightGate(
        tasks=tasks,
        user_confirmed=user_confirmed,
        consistency_audit_status=consistency_status,
        artifact_dependency_audit_status=artifact_dependency_status,
        artifact_dependency_error_counts=artifact_dependency_error_counts,
        global_blockers=global_blockers,
        real_run_allowed=formal_full_set_allowed,
        formal_full_set_allowed=formal_full_set_allowed,
        any_task_runnable=any_task_runnable,
    )
