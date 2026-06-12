"""No-execution audit for post-run scorer input explicitness."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


SCORER_INPUT_AUDIT_SCHEMA_VERSION = "agent_runtime_scorer_input_audit.v1"

REQUIRED_SCORER_INPUT_BY_FUNCTION = {
    "spatial_variable_genes": "truth_csv",
    "spatial_domain_detection": "truth_csv",
    "cell_type_annotation": "truth_csv",
    "deconvolution": "truth_csv",
    "cell_communication": "truth_json",
}


@dataclass(frozen=True)
class ScorerInputCommandAudit:
    command_id: str
    leaderboard_id: str
    function: str
    tool_id: str
    runtime_tool_id: str
    scorer_support_status: str
    required_keys: list[str]
    resolved_input_count: int
    missing_required_keys: list[str]
    status: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimeScorerInputAudit:
    commands: list[ScorerInputCommandAudit]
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
            raise ValueError("Scorer input audit must remain non-executable")

    @property
    def audit_status(self) -> str:
        if any(command.status == "unknown_scorer_input_contract" for command in self.commands):
            return "failed"
        if any(command.status == "needs_scorer_inputs" for command in self.commands):
            return "needs_scorer_inputs"
        return "passed"

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for command in self.commands:
            counts[command.status] = counts.get(command.status, 0) + 1
        return dict(sorted(counts.items()))

    def required_key_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for command in self.commands:
            for key in command.missing_required_keys:
                counts[key] = counts.get(key, 0) + 1
        return dict(sorted(counts.items()))

    def missing_by_function(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for command in self.commands:
            if command.status != "needs_scorer_inputs":
                continue
            counts[command.function] = counts.get(command.function, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCORER_INPUT_AUDIT_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "command_count": len(self.commands),
            "status_counts": self.status_counts(),
            "required_key_counts": self.required_key_counts(),
            "missing_by_function": self.missing_by_function(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "commands": [command.to_dict() for command in self.commands],
        }


def _scorer_preflight_by_id(scorer_preflight: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in scorer_preflight.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _path_exists(value: str) -> bool:
    if not value:
        return False
    return Path(value).is_file()


def _audit_command(
    command: dict[str, Any],
    *,
    scorer_task: dict[str, Any],
) -> ScorerInputCommandAudit:
    function = str(command.get("function") or "")
    required_key = REQUIRED_SCORER_INPUT_BY_FUNCTION.get(function)
    scorer_inputs = command.get("scorer_inputs") or {}
    scorer_support_status = str(scorer_task.get("support_status") or "unknown")
    if required_key is None:
        return ScorerInputCommandAudit(
            command_id=str(command.get("command_id") or ""),
            leaderboard_id=str(command.get("leaderboard_id") or ""),
            function=function,
            tool_id=str(command.get("tool_id") or ""),
            runtime_tool_id=str(command.get("runtime_tool_id") or ""),
            scorer_support_status=scorer_support_status,
            required_keys=[],
            resolved_input_count=len(scorer_inputs),
            missing_required_keys=[],
            status="unknown_scorer_input_contract",
            detail=f"No scorer input contract is defined for function {function!r}.",
        )

    value = str(scorer_inputs.get(required_key) or "")
    has_required_input = _path_exists(value)
    if has_required_input:
        status = "explicit_scorer_inputs"
        detail = f"Required scorer input {required_key} is explicitly mapped."
        missing: list[str] = []
    else:
        status = "needs_scorer_inputs"
        detail = f"Missing explicit scorer input {required_key}."
        missing = [required_key]
    return ScorerInputCommandAudit(
        command_id=str(command.get("command_id") or ""),
        leaderboard_id=str(command.get("leaderboard_id") or ""),
        function=function,
        tool_id=str(command.get("tool_id") or ""),
        runtime_tool_id=str(command.get("runtime_tool_id") or ""),
        scorer_support_status=scorer_support_status,
        required_keys=[required_key],
        resolved_input_count=len(scorer_inputs),
        missing_required_keys=missing,
        status=status,
        detail=detail,
    )


def build_scorer_input_audit(
    *,
    execution_manifest: dict[str, Any],
    scorer_preflight: dict[str, Any],
) -> AgentRuntimeScorerInputAudit:
    """Audit explicit scorer inputs for planned commands without scoring."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if scorer_preflight.get("schema_version") != "agent_runtime_scorer_preflight.v1":
        raise ValueError("expected agent_runtime_scorer_preflight.v1")

    scorer_by_id = _scorer_preflight_by_id(scorer_preflight)
    commands: list[ScorerInputCommandAudit] = []
    for task in execution_manifest.get("tasks") or []:
        if str(task.get("manifest_status") or "") != "planned":
            continue
        scorer_task = scorer_by_id.get(str(task.get("leaderboard_id") or ""), {})
        for command in task.get("planned_commands") or []:
            commands.append(_audit_command(dict(command), scorer_task=scorer_task))
    return AgentRuntimeScorerInputAudit(commands=commands)
