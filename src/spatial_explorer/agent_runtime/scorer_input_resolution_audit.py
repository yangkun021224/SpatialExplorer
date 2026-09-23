"""No-execution audit for resolving planned scorer input gaps."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


SCORER_INPUT_RESOLUTION_AUDIT_SCHEMA_VERSION = (
    "agent_runtime_scorer_input_resolution_audit.v1"
)
SLICE_PATTERN = re.compile(r"15\d{4}")


@dataclass(frozen=True)
class ScorerInputCandidateResource:
    resource_kind: str
    candidate_path: str
    exists: bool
    schema_status: str
    evidence_level: str
    source: str
    detail: str
    required_transform: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScorerInputResolutionCommand:
    command_id: str
    leaderboard_id: str
    function: str
    tool_id: str
    runtime_tool_id: str
    required_key: str
    current_manifest_value: str
    current_input_status: str
    status: str
    recommended_action: str
    candidate_resource: ScorerInputCandidateResource | None = None
    scope_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["candidate_resource"] = (
            self.candidate_resource.to_dict() if self.candidate_resource else None
        )
        return payload


@dataclass(frozen=True)
class ScorerInputResolutionLeaderboard:
    leaderboard_id: str
    function: str
    manifest_status: str
    command_count: int
    status: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimeScorerInputResolutionAudit:
    commands: list[ScorerInputResolutionCommand]
    leaderboards: list[ScorerInputResolutionLeaderboard]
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
            raise ValueError("Scorer input resolution audit must remain non-executable")

    @property
    def resolution_status(self) -> str:
        if any(command.status == "missing_candidate_resource" for command in self.commands):
            return "needs_manifest_or_resource_work"
        if any(command.status == "requires_truth_export" for command in self.commands):
            return "needs_manifest_or_resource_work"
        if any(command.status == "ready_for_manifest_mapping" for command in self.commands):
            return "needs_manifest_mapping"
        return "passed"

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for command in self.commands:
            counts[command.status] = counts.get(command.status, 0) + 1
        return dict(sorted(counts.items()))

    def function_status_counts(self) -> dict[str, dict[str, int]]:
        counts: dict[str, dict[str, int]] = {}
        for command in self.commands:
            function_counts = counts.setdefault(command.function, {})
            function_counts[command.status] = function_counts.get(command.status, 0) + 1
        return {
            function: dict(sorted(function_counts.items()))
            for function, function_counts in sorted(counts.items())
        }

    def commands_by_leaderboard(self) -> dict[str, dict[str, Any]]:
        return {
            leaderboard.leaderboard_id: leaderboard.to_dict()
            for leaderboard in self.leaderboards
        }

    def to_dict(self) -> dict[str, Any]:
        status_counts = self.status_counts()
        return {
            "schema_version": SCORER_INPUT_RESOLUTION_AUDIT_SCHEMA_VERSION,
            "resolution_status": self.resolution_status,
            "command_count": len(self.commands),
            "status_counts": status_counts,
            "function_status_counts": self.function_status_counts(),
            "directly_mappable_missing_command_count": status_counts.get(
                "ready_for_manifest_mapping",
                0,
            ),
            "requires_export_command_count": status_counts.get("requires_truth_export", 0),
            "missing_candidate_command_count": status_counts.get(
                "missing_candidate_resource",
                0,
            ),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "commands_by_leaderboard": self.commands_by_leaderboard(),
            "commands": [command.to_dict() for command in self.commands],
        }


def _resolve_repo_path(path_value: str, *, repo_root: Path) -> Path:
    path = Path(path_value)
    return path if path.is_absolute() else repo_root / path


def _path_exists(path_value: str, *, repo_root: Path) -> bool:
    return _resolve_repo_path(path_value, repo_root=repo_root).is_file()


def _csv_has_columns(path_value: str, required_columns: set[str], *, repo_root: Path) -> bool:
    path = _resolve_repo_path(path_value, repo_root=repo_root)
    if not path.is_file():
        return False
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        try:
            columns = next(reader)
        except StopIteration:
            return False
    return required_columns.issubset({str(column).strip() for column in columns})


def _json_has_schema(path_value: str, schema_version: str, *, repo_root: Path) -> bool:
    path = _resolve_repo_path(path_value, repo_root=repo_root)
    if not path.is_file():
        return False
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload.get("schema_version") == schema_version


def _command_input_status_by_id(
    scorer_input_audit: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    return {
        str(command.get("command_id") or ""): dict(command)
        for command in scorer_input_audit.get("commands") or []
        if command.get("command_id")
    }


def _resource(
    *,
    resource_kind: str,
    candidate_path: str,
    exists: bool,
    schema_status: str,
    evidence_level: str,
    source: str,
    detail: str,
    required_transform: str = "",
) -> ScorerInputCandidateResource:
    return ScorerInputCandidateResource(
        resource_kind=resource_kind,
        candidate_path=candidate_path,
        exists=exists,
        schema_status=schema_status,
        evidence_level=evidence_level,
        source=source,
        detail=detail,
        required_transform=required_transform,
    )


def _explicit_resource(
    command: dict[str, Any],
    *,
    required_key: str,
    repo_root: Path,
) -> ScorerInputCandidateResource | None:
    value = str((command.get("scorer_inputs") or {}).get(required_key) or "")
    if not value:
        return None
    schema_status = "dispatch_ready" if _path_exists(value, repo_root=repo_root) else "missing"
    return _resource(
        resource_kind=required_key,
        candidate_path=value,
        exists=schema_status == "dispatch_ready",
        schema_status=schema_status,
        evidence_level="explicit_manifest_mapping",
        source="agent_runtime_execution_manifest.v1.json",
        detail=f"Already mapped as scorer_inputs.{required_key}.",
    )


def _candidate_for_cell_type(leaderboard_id: str, *, repo_root: Path) -> ScorerInputCandidateResource:
    if leaderboard_id == "celltype_merfish_hypothalamic":
        path = (
            "data/derived/_audits/cell_type_annotation_trials/truth/"
            "MERFISH_hypothalamic_MERFISH_hypothalamic_1_truth.csv"
        )
    elif leaderboard_id == "celltype_merfish_retina":
        path = "data/derived/_audits/cell_type_annotation_trials/truth/MERFISH_retina_DV1_truth.csv"
    else:
        path = ""
    schema_ok = bool(path) and _csv_has_columns(path, {"cell_id", "celltype"}, repo_root=repo_root)
    return _resource(
        resource_kind="truth_csv",
        candidate_path=path,
        exists=bool(path) and _path_exists(path, repo_root=repo_root),
        schema_status="dispatch_ready" if schema_ok else "missing_or_invalid",
        evidence_level="retained_bounded_truth_export",
        source="data/derived/_audits/cell_type_annotation_trials/truth",
        detail="Cell Type scorer dispatch requires cell_id,celltype truth CSV.",
    )


def _candidate_for_deconvolution(
    leaderboard_id: str,
    *,
    repo_root: Path,
) -> ScorerInputCandidateResource:
    if leaderboard_id == "deconv_seqfish_figure3a":
        path = (
            "data/derived/_audits/deconvolution_trials/"
            "seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv"
        )
        schema_ok = _csv_has_columns(
            path,
            {"celltype", "iNeuron", "eNeuron", "Olig", "astrocytes", "endo.mural", "microglia"},
            repo_root=repo_root,
        )
        return _resource(
            resource_kind="truth_csv",
            candidate_path=path,
            exists=_path_exists(path, repo_root=repo_root),
            schema_status="dispatch_ready" if schema_ok else "missing_or_invalid",
            evidence_level="supplemental_spatialdwls_seqfish_truth",
            source="data/derived/_audits/deconvolution_trials/deconvolution_gt_audit.v1.json",
            detail=(
                "Supplemental seqFISH+ composition truth is dispatch-ready for JSD/RMSE, "
                "but it is not the missing paper-exact Out_cell_ratio_1x.csv."
            ),
        )
    return _resource(
        resource_kind="truth_csv",
        candidate_path="",
        exists=False,
        schema_status="missing",
        evidence_level="missing_paper_exact_truth",
        source="data/derived/_audits/deconvolution_trials/deconvolution_gt_audit.v1.json",
        detail="No dispatch-ready truth CSV candidate is recorded for this deconvolution scope.",
    )


def _candidate_for_cci(leaderboard_id: str, *, repo_root: Path) -> ScorerInputCandidateResource:
    if leaderboard_id == "cci_dlpfc_s36b":
        path = "data/derived/_audits/cell_communication_trials/table_s2_pathway_truth.v1.json"
        schema_ok = _json_has_schema(
            path,
            "cell_communication_pathway_truth.v1",
            repo_root=repo_root,
        )
        return _resource(
            resource_kind="truth_json",
            candidate_path=path,
            exists=_path_exists(path, repo_root=repo_root),
            schema_status="dispatch_ready" if schema_ok else "missing_or_invalid",
            evidence_level="paper_aligned_dlpfc_pathway_truth",
            source="data/derived/_audits/cell_communication_trials/cci_dlpfc_s36b_*_summary_20260605.v1.json",
            detail="DLPFC S36B retained claim-ready summaries use Table S2 pathway truth.",
        )
    if leaderboard_id == "cci_mosta_s37b_detail":
        path = "data/derived/_audits/cell_communication_trials/table_s3_pathway_truth.v1.json"
        schema_ok = _json_has_schema(
            path,
            "cell_communication_pathway_truth.v1",
            repo_root=repo_root,
        )
        return _resource(
            resource_kind="truth_json",
            candidate_path=path,
            exists=_path_exists(path, repo_root=repo_root),
            schema_status="dispatch_ready" if schema_ok else "missing_or_invalid",
            evidence_level="truth_only_method_protocol_pending",
            source="data/derived/_audits/cell_communication_trials/cci_paper_aligned_trial_plan.v1.json",
            detail="MOSTA Table S3 truth exists, but the selected detail leaderboard still needs paper-aligned method/scoring review.",
        )
    return _resource(
        resource_kind="truth_json",
        candidate_path="",
        exists=False,
        schema_status="missing",
        evidence_level="missing",
        source="",
        detail="No CCI truth JSON candidate is recorded for this scope.",
    )


def _sdd_truth_export_by_id(sdd_truth_export: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not sdd_truth_export:
        return {}
    if sdd_truth_export.get("schema_version") != "agent_runtime_sdd_truth_export.v1":
        raise ValueError("expected agent_runtime_sdd_truth_export.v1")
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in sdd_truth_export.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _candidate_for_sdd(
    leaderboard_id: str,
    *,
    repo_root: Path,
    sdd_truth_export_by_id: dict[str, dict[str, Any]],
) -> ScorerInputCandidateResource:
    export_task = sdd_truth_export_by_id.get(leaderboard_id)
    if export_task and export_task.get("export_status") == "passed":
        path = str(export_task.get("truth_csv") or "")
        schema_ok = _csv_has_columns(path, {"spot_id", "ground_truth"}, repo_root=repo_root)
        return _resource(
            resource_kind="truth_csv",
            candidate_path=path,
            exists=_path_exists(path, repo_root=repo_root),
            schema_status="dispatch_ready" if schema_ok else "missing_or_invalid",
            evidence_level="exported_sdd_multislice_truth_csv",
            source="agent_runtime_sdd_truth_export.v1.json",
            detail="Exported SDD truth CSV uses global spot_id values aligned to the multi-slice runner aggregation contract.",
        )
    contract_path = "docs/leaderboard10_20260609/agent_runtime_sdd_multislice_input_contract.v1.json"
    exists = _path_exists(contract_path, repo_root=repo_root)
    return _resource(
        resource_kind="h5ad_obs_truth",
        candidate_path=contract_path,
        exists=exists,
        schema_status="needs_truth_csv_export" if exists else "missing",
        evidence_level="multi_slice_h5ad_contract",
        source="agent_runtime_sdd_multislice_input_contract.v1.json",
        detail=(
            f"{leaderboard_id} has multi-slice h5ad inputs; scorer dispatch still needs "
            "an explicit spot_id,ground_truth CSV exported from the selected truth obs column."
        ),
        required_transform="export_h5ad_obs_to_sdd_truth_csv",
    )


def _candidate_for_command(
    command: dict[str, Any],
    *,
    required_key: str,
    repo_root: Path,
    sdd_truth_export_by_id: dict[str, dict[str, Any]],
) -> ScorerInputCandidateResource | None:
    explicit = _explicit_resource(command, required_key=required_key, repo_root=repo_root)
    if explicit is not None:
        return explicit
    function = str(command.get("function") or "")
    leaderboard_id = str(command.get("leaderboard_id") or "")
    if function == "spatial_domain_detection":
        return _candidate_for_sdd(
            leaderboard_id,
            repo_root=repo_root,
            sdd_truth_export_by_id=sdd_truth_export_by_id,
        )
    if function == "cell_type_annotation":
        return _candidate_for_cell_type(leaderboard_id, repo_root=repo_root)
    if function == "deconvolution":
        return _candidate_for_deconvolution(leaderboard_id, repo_root=repo_root)
    if function == "cell_communication":
        return _candidate_for_cci(leaderboard_id, repo_root=repo_root)
    return None


def _status_for_candidate(
    *,
    current_input_status: str,
    candidate: ScorerInputCandidateResource | None,
) -> str:
    if current_input_status == "explicit_scorer_inputs":
        return "explicit_in_manifest"
    if candidate is None or not candidate.exists:
        return "missing_candidate_resource"
    if candidate.schema_status == "dispatch_ready":
        return "ready_for_manifest_mapping"
    if candidate.schema_status == "needs_truth_csv_export":
        return "requires_truth_export"
    return "missing_candidate_resource"


def _action_for_status(status: str, required_key: str) -> str:
    if status == "explicit_in_manifest":
        return "none"
    if status == "ready_for_manifest_mapping":
        return f"map_candidate_to_scorer_inputs.{required_key}"
    if status == "requires_truth_export":
        return "build_truth_csv_before_manifest_mapping"
    return "locate_or_generate_candidate_resource"


def _scope_warnings(command: dict[str, Any]) -> list[str]:
    function = str(command.get("function") or "")
    leaderboard_id = str(command.get("leaderboard_id") or "")
    if function == "cell_communication" and leaderboard_id == "cci_dlpfc_s36b":
        command_text = " ".join(
            [
                *(str(item) for item in command.get("command_argv") or []),
                *(
                    str(item.get("value") or "")
                    for item in command.get("required_inputs") or []
                ),
            ]
        )
        target_text = " ".join(
            str(metric.get("target_id") or metric.get("dataset_id") or "")
            for metric in command.get("metric_targets") or []
        )
        manifest_slices = set(SLICE_PATTERN.findall(command_text))
        target_slices = set(SLICE_PATTERN.findall(target_text))
        missing = sorted(target_slices - manifest_slices, key=int)
        if missing:
            return [
                "execution manifest missing CCI DLPFC slices required by metric targets: "
                + ",".join(missing)
            ]
    return []


def _leaderboard_status(task: dict[str, Any]) -> ScorerInputResolutionLeaderboard:
    leaderboard_id = str(task.get("leaderboard_id") or "")
    function = str(task.get("function") or "")
    manifest_status = str(task.get("manifest_status") or "")
    command_count = len(task.get("planned_commands") or [])
    if manifest_status == "planned":
        status = "planned_commands_audited"
        detail = "Planned commands are represented in command-level resolution records."
    elif manifest_status == "blocked":
        status = "blocked_not_planned"
        detail = "No command-level scorer input can be mapped until the blocked task is resolved."
    elif manifest_status == "needs_resource_review":
        status = "needs_resource_review_not_planned"
        detail = "No command-level scorer input can be mapped until resource review is resolved."
    else:
        status = "not_planned"
        detail = f"Task manifest_status={manifest_status!r} has no planned commands."
    return ScorerInputResolutionLeaderboard(
        leaderboard_id=leaderboard_id,
        function=function,
        manifest_status=manifest_status,
        command_count=command_count,
        status=status,
        detail=detail,
    )


def build_scorer_input_resolution_audit(
    *,
    execution_manifest: dict[str, Any],
    scorer_input_audit: dict[str, Any],
    sdd_truth_export: dict[str, Any] | None = None,
    repo_root: str | Path = ".",
) -> AgentRuntimeScorerInputResolutionAudit:
    """Classify scorer input gaps and candidate truth resources without execution."""

    if execution_manifest.get("schema_version") != "agent_runtime_execution_manifest.v1":
        raise ValueError("expected agent_runtime_execution_manifest.v1")
    if scorer_input_audit.get("schema_version") != "agent_runtime_scorer_input_audit.v1":
        raise ValueError("expected agent_runtime_scorer_input_audit.v1")

    root = Path(repo_root)
    input_status_by_id = _command_input_status_by_id(scorer_input_audit)
    sdd_truth_by_id = _sdd_truth_export_by_id(sdd_truth_export)
    commands: list[ScorerInputResolutionCommand] = []
    leaderboards: list[ScorerInputResolutionLeaderboard] = []

    for task in execution_manifest.get("tasks") or []:
        leaderboards.append(_leaderboard_status(dict(task)))
        for command in task.get("planned_commands") or []:
            command = dict(command)
            command_id = str(command.get("command_id") or "")
            input_record = input_status_by_id.get(command_id, {})
            required_keys = input_record.get("required_keys") or []
            required_key = str(required_keys[0] if required_keys else "")
            current_input_status = str(input_record.get("status") or "unknown")
            current_manifest_value = str((command.get("scorer_inputs") or {}).get(required_key) or "")
            candidate = _candidate_for_command(
                command,
                required_key=required_key,
                repo_root=root,
                sdd_truth_export_by_id=sdd_truth_by_id,
            )
            status = _status_for_candidate(
                current_input_status=current_input_status,
                candidate=candidate,
            )
            commands.append(
                ScorerInputResolutionCommand(
                    command_id=command_id,
                    leaderboard_id=str(command.get("leaderboard_id") or ""),
                    function=str(command.get("function") or ""),
                    tool_id=str(command.get("tool_id") or ""),
                    runtime_tool_id=str(command.get("runtime_tool_id") or ""),
                    required_key=required_key,
                    current_manifest_value=current_manifest_value,
                    current_input_status=current_input_status,
                    status=status,
                    recommended_action=_action_for_status(status, required_key),
                    candidate_resource=candidate,
                    scope_warnings=_scope_warnings(command),
                )
            )

    return AgentRuntimeScorerInputResolutionAudit(
        commands=commands,
        leaderboards=leaderboards,
    )
