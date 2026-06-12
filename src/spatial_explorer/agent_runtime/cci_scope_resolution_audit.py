"""No-execution scope audit for CCI DLPFC S36B planning."""

from __future__ import annotations

import csv
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


CCI_SCOPE_RESOLUTION_AUDIT_SCHEMA_VERSION = "agent_runtime_cci_scope_resolution_audit.v1"
DEFAULT_LEADERBOARD_ID = "cci_dlpfc_s36b"
DEFAULT_DATASET_SCOPE = "DLPFC_S36B"
SLICE_PATTERN = re.compile(r"15\d{4}")


@dataclass(frozen=True)
class CciScopeCommandRecord:
    command_id: str
    tool_id: str
    runtime_tool_id: str
    slice_ids: list[str]
    status: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimeCciScopeResolutionAudit:
    leaderboard_id: str
    dataset_scope: str
    required_slice_ids: list[str]
    manifest_slice_ids: list[str]
    prepared_slice_ids: list[str]
    available_expression_csv_slice_ids: list[str]
    missing_manifest_slice_ids: list[str]
    missing_prepared_h5ad_slice_ids: list[str]
    missing_expression_csv_slice_ids: list[str]
    commands: list[CciScopeCommandRecord]
    commands_with_scope_warning_count: int
    source_paths: dict[str, str] = field(default_factory=dict)
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False
    would_convert: bool = False
    would_update_manifest: bool = False

    def __post_init__(self) -> None:
        if (
            self.executes_tools
            or self.would_execute
            or self.would_score
            or self.would_convert
            or self.would_update_manifest
        ):
            raise ValueError("CCI scope resolution audit must remain non-executable")

    @property
    def audit_status(self) -> str:
        if self.missing_expression_csv_slice_ids:
            return "needs_source_data"
        if self.missing_prepared_h5ad_slice_ids:
            return "needs_multislice_manifest_expansion"
        if self.missing_manifest_slice_ids:
            return "needs_multislice_manifest_expansion"
        return "scope_aligned"

    @property
    def recommended_next_action(self) -> str:
        if self.audit_status == "scope_aligned":
            return "clear_cci_scope_warning_then_apply_mapping_gate"
        if self.missing_expression_csv_slice_ids:
            return "locate_missing_cci_expression_csvs"
        return "prepare_missing_slices_then_expand_cci_manifest"

    @property
    def mapping_apply_recommendation(self) -> str:
        if self.audit_status == "scope_aligned":
            return "cci_truth_json_mapping_can_be_reviewed_for_apply"
        return "do_not_apply_cci_truth_json_until_scope_matches"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": CCI_SCOPE_RESOLUTION_AUDIT_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "leaderboard_id": self.leaderboard_id,
            "dataset_scope": self.dataset_scope,
            "required_slice_ids": list(self.required_slice_ids),
            "manifest_slice_ids": list(self.manifest_slice_ids),
            "prepared_slice_ids": list(self.prepared_slice_ids),
            "available_expression_csv_slice_ids": list(self.available_expression_csv_slice_ids),
            "missing_manifest_slice_ids": list(self.missing_manifest_slice_ids),
            "missing_prepared_h5ad_slice_ids": list(self.missing_prepared_h5ad_slice_ids),
            "missing_expression_csv_slice_ids": list(self.missing_expression_csv_slice_ids),
            "commands_with_scope_warning_count": self.commands_with_scope_warning_count,
            "recommended_next_action": self.recommended_next_action,
            "mapping_apply_recommendation": self.mapping_apply_recommendation,
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_convert": self.would_convert,
            "would_update_manifest": self.would_update_manifest,
            "commands": [command.to_dict() for command in self.commands],
        }


def _slice_ids_from_text(value: str) -> set[str]:
    return set(SLICE_PATTERN.findall(str(value)))


def _sorted_slice_ids(values: set[str]) -> list[str]:
    return sorted(values, key=lambda item: int(item))


def _required_slices_from_target_csv(
    target_csv: Path,
    *,
    dataset_scope: str,
) -> list[str]:
    rows: list[dict[str, str]] = []
    with Path(target_csv).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [dict(row) for row in reader]
    slice_ids = {
        str(row.get("dataset_id") or "").strip()
        for row in rows
        if str(row.get("dataset_scope") or "").strip() == dataset_scope
        and str(row.get("metric") or "").strip() == "F1"
        and _slice_ids_from_text(str(row.get("dataset_id") or ""))
    }
    return _sorted_slice_ids(slice_ids)


def _task_by_leaderboard(execution_manifest: dict[str, Any], leaderboard_id: str) -> dict[str, Any]:
    for task in execution_manifest.get("tasks") or []:
        if str(task.get("leaderboard_id") or "") == leaderboard_id:
            return dict(task)
    return {}


def _command_slice_ids(command: dict[str, Any]) -> list[str]:
    slices: set[str] = set()
    for item in command.get("command_argv") or []:
        slices.update(_slice_ids_from_text(str(item)))
    for item in command.get("required_inputs") or []:
        slices.update(_slice_ids_from_text(str(item.get("value") or "")))
    return _sorted_slice_ids(slices)


def _manifest_command_records(task: dict[str, Any]) -> list[CciScopeCommandRecord]:
    records: list[CciScopeCommandRecord] = []
    for command in task.get("planned_commands") or []:
        command = dict(command)
        slice_ids = _command_slice_ids(command)
        if len(slice_ids) == 1:
            status = "single_slice_planned"
            detail = f"Command currently points at DLPFC slice {slice_ids[0]}."
        elif len(slice_ids) > 1:
            status = "multi_slice_planned"
            detail = "Command points at multiple DLPFC slices."
        else:
            status = "no_slice_id_detected"
            detail = "No DLPFC slice id was detected in command argv or required inputs."
        records.append(
            CciScopeCommandRecord(
                command_id=str(command.get("command_id") or ""),
                tool_id=str(command.get("tool_id") or ""),
                runtime_tool_id=str(command.get("runtime_tool_id") or ""),
                slice_ids=slice_ids,
                status=status,
                detail=detail,
            )
        )
    return records


def _prepared_slice_ids(prepared_h5ad_manifest: dict[str, Any]) -> list[str]:
    slices: set[str] = set()
    for item in prepared_h5ad_manifest.get("prepared_inputs") or []:
        text = " ".join(
            str(item.get(key) or "")
            for key in ("csv_path", "out_h5ad")
        )
        slices.update(_slice_ids_from_text(text))
    return _sorted_slice_ids(slices)


def _available_expression_csv_slice_ids(cci_data_dir: Path) -> list[str]:
    slices: set[str] = set()
    for path in Path(cci_data_dir).glob("DLPFC_*_exprsn_df.csv"):
        slices.update(_slice_ids_from_text(path.name))
    return _sorted_slice_ids(slices)


def _commands_with_scope_warnings(
    mapping_preview: dict[str, Any],
    *,
    leaderboard_id: str,
) -> int:
    return sum(
        1
        for mapping in mapping_preview.get("mappings") or []
        if str(mapping.get("leaderboard_id") or "") == leaderboard_id
        and bool(mapping.get("scope_warnings") or [])
    )


def build_cci_scope_resolution_audit(
    *,
    leaderboard_manifest: dict[str, Any],
    execution_manifest: dict[str, Any],
    prepared_h5ad_manifest: dict[str, Any],
    mapping_preview: dict[str, Any],
    target_csv: str | Path,
    cci_data_dir: str | Path,
    leaderboard_id: str = DEFAULT_LEADERBOARD_ID,
    dataset_scope: str = DEFAULT_DATASET_SCOPE,
    source_paths: dict[str, str] | None = None,
) -> AgentRuntimeCciScopeResolutionAudit:
    """Audit whether CCI DLPFC execution scope matches the selected paper target."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if (
        prepared_h5ad_manifest.get("schema_version")
        != "agent_runtime_cci_prepared_h5ad_manifest.v1"
    ):
        raise ValueError("expected agent_runtime_cci_prepared_h5ad_manifest.v1")
    if (
        mapping_preview.get("schema_version")
        != "agent_runtime_scorer_input_manifest_mapping_preview.v1"
    ):
        raise ValueError("expected agent_runtime_scorer_input_manifest_mapping_preview.v1")
    if leaderboard_manifest.get("schema_version") != "leaderboard10_manifest.v1":
        raise ValueError("expected leaderboard10_manifest.v1")

    task = _task_by_leaderboard(execution_manifest, leaderboard_id)
    commands = _manifest_command_records(task)
    manifest_slice_ids = _sorted_slice_ids(
        {slice_id for command in commands for slice_id in command.slice_ids}
    )
    required_slice_ids = _required_slices_from_target_csv(
        Path(target_csv),
        dataset_scope=dataset_scope,
    )
    prepared_slice_ids = _prepared_slice_ids(prepared_h5ad_manifest)
    available_slice_ids = _available_expression_csv_slice_ids(Path(cci_data_dir))
    required_set = set(required_slice_ids)
    manifest_set = set(manifest_slice_ids)
    prepared_set = set(prepared_slice_ids)
    available_set = set(available_slice_ids)

    return AgentRuntimeCciScopeResolutionAudit(
        leaderboard_id=leaderboard_id,
        dataset_scope=dataset_scope,
        required_slice_ids=required_slice_ids,
        manifest_slice_ids=manifest_slice_ids,
        prepared_slice_ids=_sorted_slice_ids(required_set & prepared_set),
        available_expression_csv_slice_ids=_sorted_slice_ids(required_set & available_set),
        missing_manifest_slice_ids=_sorted_slice_ids(required_set - manifest_set),
        missing_prepared_h5ad_slice_ids=_sorted_slice_ids(required_set - prepared_set),
        missing_expression_csv_slice_ids=_sorted_slice_ids(required_set - available_set),
        commands=commands,
        commands_with_scope_warning_count=_commands_with_scope_warnings(
            mapping_preview,
            leaderboard_id=leaderboard_id,
        ),
        source_paths=dict(source_paths or {}),
    )
