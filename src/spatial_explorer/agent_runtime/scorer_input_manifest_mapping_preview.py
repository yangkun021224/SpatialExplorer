"""No-execution preview for applying scorer input mappings to the manifest."""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from typing import Any


SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION = (
    "agent_runtime_scorer_input_manifest_mapping_preview.v1"
)


@dataclass(frozen=True)
class ScorerInputManifestMappingRecord:
    command_id: str
    leaderboard_id: str
    function: str
    tool_id: str
    runtime_tool_id: str
    target_key: str
    target_path: str
    previous_manifest_value: str
    status: str
    source_resolution_status: str
    candidate_schema_status: str = ""
    evidence_level: str = ""
    source: str = ""
    detail: str = ""
    scope_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimeScorerInputManifestMappingPreview:
    mappings: list[ScorerInputManifestMappingRecord]
    source_paths: dict[str, str] = field(default_factory=dict)
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False
    would_update_selection: bool = False
    would_apply_manifest_changes: bool = False

    def __post_init__(self) -> None:
        if (
            self.executes_tools
            or self.would_execute
            or self.would_score
            or self.would_update_selection
            or self.would_apply_manifest_changes
        ):
            raise ValueError("Scorer input manifest mapping preview must remain non-executable")

    @property
    def preview_status(self) -> str:
        if self.blocked_mapping_count:
            return "blocked"
        if self.scope_warning_count:
            return "ready_with_scope_warnings"
        if self.proposed_mapping_count:
            return "ready"
        return "passed"

    @property
    def proposed_mapping_count(self) -> int:
        return sum(1 for mapping in self.mappings if mapping.status == "proposed_mapping")

    @property
    def already_mapped_count(self) -> int:
        return sum(1 for mapping in self.mappings if mapping.status == "already_mapped")

    @property
    def blocked_mapping_count(self) -> int:
        return sum(1 for mapping in self.mappings if mapping.status.startswith("blocked_"))

    @property
    def scope_warning_count(self) -> int:
        return sum(1 for mapping in self.mappings if mapping.scope_warnings)

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for mapping in self.mappings:
            counts[mapping.status] = counts.get(mapping.status, 0) + 1
        return dict(sorted(counts.items()))

    def function_status_counts(self) -> dict[str, dict[str, int]]:
        counts: dict[str, dict[str, int]] = {}
        for mapping in self.mappings:
            function_counts = counts.setdefault(mapping.function, {})
            function_counts[mapping.status] = function_counts.get(mapping.status, 0) + 1
        return {
            function: dict(sorted(function_counts.items()))
            for function, function_counts in sorted(counts.items())
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION,
            "preview_status": self.preview_status,
            "command_count": len(self.mappings),
            "status_counts": self.status_counts(),
            "function_status_counts": self.function_status_counts(),
            "proposed_mapping_count": self.proposed_mapping_count,
            "already_mapped_count": self.already_mapped_count,
            "blocked_mapping_count": self.blocked_mapping_count,
            "scope_warning_count": self.scope_warning_count,
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "would_apply_manifest_changes": self.would_apply_manifest_changes,
            "mappings": [mapping.to_dict() for mapping in self.mappings],
        }


def _commands_by_id(execution_manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    commands: dict[str, dict[str, Any]] = {}
    for task in execution_manifest.get("tasks") or []:
        for command in task.get("planned_commands") or []:
            command_id = str(command.get("command_id") or "")
            if command_id:
                commands[command_id] = dict(command)
    return commands


def _mapping_status(resolution_command: dict[str, Any]) -> str:
    resolution_status = str(resolution_command.get("status") or "")
    candidate = resolution_command.get("candidate_resource") or {}
    if resolution_status == "explicit_in_manifest":
        return "already_mapped"
    if (
        resolution_status == "ready_for_manifest_mapping"
        and candidate.get("exists") is True
        and candidate.get("schema_status") == "dispatch_ready"
    ):
        return "proposed_mapping"
    if resolution_status == "requires_truth_export":
        return "blocked_requires_truth_export"
    return "blocked_missing_or_invalid_candidate"


def _target_path(resolution_command: dict[str, Any]) -> str:
    if str(resolution_command.get("status") or "") == "explicit_in_manifest":
        return str(resolution_command.get("current_manifest_value") or "")
    candidate = resolution_command.get("candidate_resource") or {}
    return str(candidate.get("candidate_path") or "")


def _mapping_from_resolution(
    resolution_command: dict[str, Any],
    *,
    manifest_command: dict[str, Any],
) -> ScorerInputManifestMappingRecord:
    candidate = resolution_command.get("candidate_resource") or {}
    target_key = str(resolution_command.get("required_key") or "")
    return ScorerInputManifestMappingRecord(
        command_id=str(resolution_command.get("command_id") or ""),
        leaderboard_id=str(resolution_command.get("leaderboard_id") or ""),
        function=str(resolution_command.get("function") or ""),
        tool_id=str(resolution_command.get("tool_id") or ""),
        runtime_tool_id=str(resolution_command.get("runtime_tool_id") or ""),
        target_key=target_key,
        target_path=_target_path(resolution_command),
        previous_manifest_value=str((manifest_command.get("scorer_inputs") or {}).get(target_key) or ""),
        status=_mapping_status(resolution_command),
        source_resolution_status=str(resolution_command.get("status") or ""),
        candidate_schema_status=str(candidate.get("schema_status") or ""),
        evidence_level=str(candidate.get("evidence_level") or ""),
        source=str(candidate.get("source") or ""),
        detail=str(candidate.get("detail") or ""),
        scope_warnings=[
            str(warning)
            for warning in resolution_command.get("scope_warnings") or []
            if warning
        ],
    )


def build_scorer_input_manifest_mapping_preview(
    *,
    execution_manifest: dict[str, Any],
    scorer_input_resolution_audit: dict[str, Any],
    source_paths: dict[str, str] | None = None,
) -> AgentRuntimeScorerInputManifestMappingPreview:
    """Build a non-mutating preview for scorer input manifest mappings."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if (
        scorer_input_resolution_audit.get("schema_version")
        != "agent_runtime_scorer_input_resolution_audit.v1"
    ):
        raise ValueError("expected agent_runtime_scorer_input_resolution_audit.v1")

    manifest_commands = _commands_by_id(execution_manifest)
    mappings = [
        _mapping_from_resolution(
            dict(command),
            manifest_command=manifest_commands.get(str(command.get("command_id") or ""), {}),
        )
        for command in scorer_input_resolution_audit.get("commands") or []
    ]
    return AgentRuntimeScorerInputManifestMappingPreview(
        mappings=mappings,
        source_paths=dict(source_paths or {}),
    )


def apply_scorer_input_manifest_mapping_preview(
    *,
    execution_manifest: dict[str, Any],
    mapping_preview: dict[str, Any],
) -> dict[str, Any]:
    """Return an in-memory manifest copy with proposed scorer input mappings applied."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if (
        mapping_preview.get("schema_version")
        != SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION
    ):
        raise ValueError("expected agent_runtime_scorer_input_manifest_mapping_preview.v1")

    patch_by_command_id = {
        str(mapping.get("command_id") or ""): dict(mapping)
        for mapping in mapping_preview.get("mappings") or []
        if mapping.get("status") in {"proposed_mapping", "already_mapped"}
        and mapping.get("command_id")
    }
    patched = copy.deepcopy(execution_manifest)
    for task in patched.get("tasks") or []:
        for command in task.get("planned_commands") or []:
            mapping = patch_by_command_id.get(str(command.get("command_id") or ""))
            if not mapping:
                continue
            target_key = str(mapping.get("target_key") or "")
            target_path = str(mapping.get("target_path") or "")
            if not target_key or not target_path:
                continue
            scorer_inputs = command.setdefault("scorer_inputs", {})
            scorer_inputs[target_key] = target_path
    return patched
