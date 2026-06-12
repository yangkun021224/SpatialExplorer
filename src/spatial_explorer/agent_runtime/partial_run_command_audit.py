"""No-execution command audit for future confirmed partial Agent runtime runs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.execution_manifest import HOST_PYTHON
from spatial_explorer.agent_runtime.executor import (
    ALLOWED_RUNNER_SCRIPTS,
    _is_relative_safe_path,
    _is_relative_to,
)


PARTIAL_RUN_COMMAND_AUDIT_SCHEMA_VERSION = "agent_runtime_partial_run_command_audit.v1"


@dataclass(frozen=True)
class PartialRunCommandIssue:
    issue_type: str
    severity: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PartialRunCommandAuditRecord:
    command_id: str
    leaderboard_id: str
    tool_id: str
    runtime_tool_id: str
    runner_script: str
    runner_script_exists: bool
    argv_matches_runner: bool
    working_dir_is_safe: bool
    out_dir_is_safe: bool
    expected_artifact_count: int
    scorer_input_count: int
    issues: list[PartialRunCommandIssue] = field(default_factory=list)

    @property
    def status(self) -> str:
        if any(issue.severity == "error" for issue in self.issues):
            return "failed"
        if any(issue.severity == "warning" for issue in self.issues):
            return "warning"
        return "passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "command_id": self.command_id,
            "leaderboard_id": self.leaderboard_id,
            "tool_id": self.tool_id,
            "runtime_tool_id": self.runtime_tool_id,
            "runner_script": self.runner_script,
            "runner_script_exists": self.runner_script_exists,
            "argv_matches_runner": self.argv_matches_runner,
            "working_dir_is_safe": self.working_dir_is_safe,
            "out_dir_is_safe": self.out_dir_is_safe,
            "expected_artifact_count": self.expected_artifact_count,
            "scorer_input_count": self.scorer_input_count,
            "status": self.status,
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True)
class PartialRunTaskCommandAudit:
    leaderboard_id: str
    function: str
    manifest_status: str
    preflight_real_run_allowed: bool
    audit_action: str
    command_count: int
    commands: list[PartialRunCommandAuditRecord] = field(default_factory=list)
    blockers: list[dict[str, Any]] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.audit_action != "audit_commands":
            return "skipped"
        if any(command.status == "failed" for command in self.commands):
            return "failed"
        if any(command.status == "warning" for command in self.commands):
            return "warning"
        return "passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "manifest_status": self.manifest_status,
            "preflight_real_run_allowed": self.preflight_real_run_allowed,
            "audit_action": self.audit_action,
            "command_count": self.command_count,
            "status": self.status,
            "blockers": [dict(blocker) for blocker in self.blockers],
            "commands": [command.to_dict() for command in self.commands],
        }


@dataclass(frozen=True)
class AgentRuntimePartialRunCommandAudit:
    tasks: list[PartialRunTaskCommandAudit]
    user_confirmed: bool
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
            raise ValueError("Partial-run command audit must remain non-executable")

    @property
    def audit_status(self) -> str:
        audited = [task for task in self.tasks if task.audit_action == "audit_commands"]
        if not audited:
            return "blocked_no_runnable_commands"
        if any(task.status == "failed" for task in audited):
            return "failed"
        if any(task.status == "warning" for task in audited):
            return "warning"
        return "passed"

    def _issue_counts(self, severity: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            for command in task.commands:
                for issue in command.issues:
                    if issue.severity != severity:
                        continue
                    counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        return dict(sorted(counts.items()))

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.status] = counts.get(task.status, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        audited = [task for task in self.tasks if task.audit_action == "audit_commands"]
        skipped = [task for task in self.tasks if task.audit_action != "audit_commands"]
        return {
            "schema_version": PARTIAL_RUN_COMMAND_AUDIT_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "user_confirmed": self.user_confirmed,
            "task_count": len(self.tasks),
            "runnable_task_count": len(audited),
            "skipped_task_count": len(skipped),
            "audited_command_count": sum(len(task.commands) for task in audited),
            "status_counts": self.status_counts(),
            "error_counts": self._issue_counts("error"),
            "warning_counts": self._issue_counts("warning"),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _tasks_by_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _runner_exists(runner_script: str, *, repo_root: Path) -> bool:
    path = Path(runner_script)
    if path.is_absolute():
        return path.exists()
    return (repo_root / path).exists()


def _safe_working_dir(value: str, *, repo_root: Path) -> bool:
    working_dir = Path(value or ".")
    resolved = working_dir if working_dir.is_absolute() else repo_root / working_dir
    return _is_relative_to(resolved, repo_root)


def _safe_out_dir(value: str, *, repo_root: Path, output_root: Path) -> bool:
    out_dir = Path(value or "")
    if out_dir.is_absolute():
        return _is_relative_to(out_dir, repo_root) or _is_relative_to(
            out_dir,
            output_root.parent,
        )
    return _is_relative_safe_path(out_dir)


def _command_issues(
    command: dict[str, Any],
    *,
    runner_exists: bool,
    argv_matches_runner: bool,
    working_dir_is_safe: bool,
    out_dir_is_safe: bool,
    expected_artifact_count: int,
    scorer_input_count: int,
) -> list[PartialRunCommandIssue]:
    issues: list[PartialRunCommandIssue] = []
    runner_script = str(command.get("runner_script") or "")
    if not command.get("command_id"):
        issues.append(
            PartialRunCommandIssue("missing_command_id", "error", "command_id is required")
        )
    if not command.get("runtime_tool_id"):
        issues.append(
            PartialRunCommandIssue(
                "missing_runtime_tool_id",
                "error",
                "runtime_tool_id is required",
            )
        )
    if runner_script not in ALLOWED_RUNNER_SCRIPTS:
        issues.append(
            PartialRunCommandIssue(
                "unregistered_runner_script",
                "error",
                f"runner_script {runner_script!r} is not in executor allowlist",
            )
        )
    if not runner_exists:
        issues.append(
            PartialRunCommandIssue(
                "missing_runner_script",
                "error",
                f"runner_script {runner_script!r} does not exist",
            )
        )
    if not argv_matches_runner:
        issues.append(
            PartialRunCommandIssue(
                "argv_runner_mismatch",
                "error",
                "command_argv must start with configured Python and runner_script",
            )
        )
    if not working_dir_is_safe:
        issues.append(
            PartialRunCommandIssue(
                "unsafe_working_dir",
                "error",
                "working_dir escapes repository root",
            )
        )
    if not out_dir_is_safe:
        issues.append(
            PartialRunCommandIssue(
                "unsafe_out_dir",
                "error",
                "out_dir escapes allowed roots or is not safe relative path",
            )
        )
    if expected_artifact_count == 0:
        issues.append(
            PartialRunCommandIssue(
                "missing_expected_artifacts",
                "error",
                "expected_artifacts must declare at least one artifact",
            )
        )
    if scorer_input_count == 0:
        issues.append(
            PartialRunCommandIssue(
                "missing_scorer_inputs",
                "warning",
                "command has no explicit scorer_inputs; post-run scoring may depend on native metrics",
            )
        )
    return issues


def _audit_command(
    command: dict[str, Any],
    *,
    repo_root: Path,
    output_root: Path,
) -> PartialRunCommandAuditRecord:
    runner_script = str(command.get("runner_script") or "")
    argv = [str(item) for item in command.get("command_argv") or []]
    runner_exists = _runner_exists(runner_script, repo_root=repo_root)
    argv_matches_runner = len(argv) >= 2 and argv[0] == HOST_PYTHON and argv[1] == runner_script
    working_dir_is_safe = _safe_working_dir(
        str(command.get("working_dir") or "."),
        repo_root=repo_root,
    )
    out_dir_is_safe = _safe_out_dir(
        str(command.get("out_dir") or ""),
        repo_root=repo_root,
        output_root=output_root,
    )
    expected_artifact_count = len(command.get("expected_artifacts") or [])
    scorer_input_count = len(command.get("scorer_inputs") or {})
    issues = _command_issues(
        command,
        runner_exists=runner_exists,
        argv_matches_runner=argv_matches_runner,
        working_dir_is_safe=working_dir_is_safe,
        out_dir_is_safe=out_dir_is_safe,
        expected_artifact_count=expected_artifact_count,
        scorer_input_count=scorer_input_count,
    )
    return PartialRunCommandAuditRecord(
        command_id=str(command.get("command_id") or ""),
        leaderboard_id=str(command.get("leaderboard_id") or ""),
        tool_id=str(command.get("tool_id") or ""),
        runtime_tool_id=str(command.get("runtime_tool_id") or ""),
        runner_script=runner_script,
        runner_script_exists=runner_exists,
        argv_matches_runner=argv_matches_runner,
        working_dir_is_safe=working_dir_is_safe,
        out_dir_is_safe=out_dir_is_safe,
        expected_artifact_count=expected_artifact_count,
        scorer_input_count=scorer_input_count,
        issues=issues,
    )


def build_partial_run_command_audit(
    *,
    execution_manifest: dict[str, Any],
    preflight_gate: dict[str, Any],
    repo_root: str | Path | None = None,
    output_root: str | Path = "outputs/agent_runtime_postrun",
) -> AgentRuntimePartialRunCommandAudit:
    """Audit future partial-run commands without executing anything."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if preflight_gate.get("schema_version") != "agent_runtime_real_run_preflight_gate.v1":
        raise ValueError("expected agent_runtime_real_run_preflight_gate.v1")

    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[3]
    output = Path(output_root)
    preflight_by_id = _tasks_by_id(preflight_gate)
    global_runnable = (
        preflight_gate.get("user_confirmed") is True
        and (
            preflight_gate.get("formal_full_set_allowed") is True
            or preflight_gate.get("any_task_runnable") is True
        )
        and not preflight_gate.get("global_blockers")
        and preflight_gate.get("artifact_dependency_audit_status") == "passed"
        and not (preflight_gate.get("artifact_dependency_error_counts") or {})
    )
    tasks: list[PartialRunTaskCommandAudit] = []
    for execution_task in execution_manifest.get("tasks") or []:
        leaderboard_id = str(execution_task.get("leaderboard_id") or "")
        preflight_task = preflight_by_id.get(leaderboard_id, {})
        commands = [dict(command) for command in execution_task.get("planned_commands") or []]
        real_run_allowed = (
            global_runnable
            and preflight_task.get("real_run_allowed") is True
        )
        if real_run_allowed:
            action = "audit_commands"
            command_records = [
                _audit_command(command, repo_root=root, output_root=output)
                for command in commands
            ]
        else:
            action = "skip_preflight_blocked"
            command_records = []
        tasks.append(
            PartialRunTaskCommandAudit(
                leaderboard_id=leaderboard_id,
                function=str(execution_task.get("function") or preflight_task.get("function") or ""),
                manifest_status=str(execution_task.get("manifest_status") or ""),
                preflight_real_run_allowed=real_run_allowed,
                audit_action=action,
                command_count=len(commands),
                commands=command_records,
                blockers=[
                    dict(blocker)
                    for blocker in preflight_task.get("blockers") or []
                ],
            )
        )

    return AgentRuntimePartialRunCommandAudit(
        tasks=tasks,
        user_confirmed=preflight_gate.get("user_confirmed") is True,
    )
