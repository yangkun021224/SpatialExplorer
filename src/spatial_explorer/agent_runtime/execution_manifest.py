"""No-execution command manifest for future Agent function runs."""

from __future__ import annotations

from spatial_explorer.env_paths import host_python
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.resource_readiness import (
    AgentRuntimeReadinessReport,
    TaskReadiness,
)
from spatial_explorer.agent_runtime.task_contract import (
    AgentRuntimeDryRunPlan,
    CandidateToolPlan,
    FunctionTaskContract,
)
from spatial_explorer.agent_runtime.execution_inputs import (
    ExecutionInputResolution,
    resolve_execution_inputs,
)
from spatial_explorer.agent_runtime.sdd_multislice_inputs import (
    SDD_MULTISLICE_CONTRACT_PATH,
)
from spatial_explorer.agent_runtime.sdd_multislice_runner_plan import (
    SDD_MULTISLICE_RUNNER_SCRIPT,
)
from spatial_explorer.agent_runtime.cci_multislice_runner_plan import (
    CCI_MULTISLICE_RUNNER_SCRIPT,
)

EXECUTION_MANIFEST_SCHEMA_VERSION = "agent_runtime_execution_manifest.v1"
HOST_PYTHON = str(host_python())
DEFAULT_OUTPUT_ROOT = "outputs/agent_runtime_leaderboard10"
DEFAULT_SDD_MULTISLICE_RUNNER_PLAN = (
    "docs/leaderboard10_20260609/agent_runtime_sdd_multislice_runner_plan.v1.json"
)
DEFAULT_CCI_MULTISLICE_RUNNER_PLAN = (
    "docs/leaderboard10_20260609/agent_runtime_cci_multislice_runner_plan.v1.json"
)
MOSTA_SPACCI_METHOD_CONFIG = (
    "data/derived/_audits/cell_communication_trials/"
    "cci_mosta_s37b_spacci_paper_aligned_method_config_20260611.v1.json"
)
MOSTA_TOP4_METHOD_CONFIG = (
    "data/derived/_audits/cell_communication_trials/"
    "cci_mosta_s37b_paper_aligned_top4_method_config_20260611.v1.json"
)
MOSTA_PAPER_ALIGNED_CCI_TOOLS = {"spacci", "commot", "cellphonedb", "spatalk", "spatialdm"}

RUNNER_SCRIPT_BY_FUNCTION = {
    "spatial_domain_detection": "scripts/run_agent_function_sdd_contract.py",
    "spatial_variable_genes": "scripts/run_agent_function_svg_contract.py",
    "cell_type_annotation": "scripts/run_agent_function_cell_type_contract.py",
    "deconvolution": "scripts/run_agent_function_deconvolution_contract.py",
    "cell_communication": "scripts/run_agent_function_cci_contract.py",
}


def _load_manifest_items(manifest_path: str) -> dict[str, dict[str, Any]]:
    if not manifest_path:
        return {}
    path = Path(manifest_path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(item.get("leaderboard_id") or ""): item
        for item in data.get("leaderboards", []) or []
        if item.get("leaderboard_id")
    }


def _load_sdd_runner_plan(path: str | Path) -> dict[str, dict[str, Any]]:
    plan_path = Path(path)
    if not plan_path.exists():
        return {}
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != "agent_runtime_sdd_multislice_runner_plan.v1":
        return {}
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in data.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _load_cci_runner_plan(path: str | Path) -> dict[str, dict[str, Any]]:
    plan_path = Path(path)
    if not plan_path.exists():
        return {}
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != "agent_runtime_cci_multislice_runner_plan.v1":
        return {}
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in data.get("tasks") or []
        if task.get("leaderboard_id")
    }


@dataclass(frozen=True)
class PlannedInput:
    name: str
    argument: str
    value: str
    status: str
    required: bool = True
    source: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("PlannedInput.name is required")
        if not self.argument:
            raise ValueError("PlannedInput.argument is required")
        if self.status not in {"resolved", "unresolved_placeholder"}:
            raise ValueError("PlannedInput.status must be resolved or unresolved_placeholder")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PlannedCommand:
    command_id: str
    function: str
    leaderboard_id: str
    tool_id: str
    runtime_tool_id: str
    rank: int
    runner_script: str
    command_argv: list[str]
    out_dir: str
    required_inputs: list[PlannedInput]
    expected_artifacts: list[dict[str, Any]]
    validators: list[dict[str, Any]]
    metric_targets: list[dict[str, Any]]
    scorer_inputs: dict[str, str] = field(default_factory=dict)
    output_contract: str = "agent_function_result_contract.v1.json"
    working_dir: str = "."
    would_execute: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.command_id:
            raise ValueError("PlannedCommand.command_id is required")
        if not self.command_argv:
            raise ValueError("PlannedCommand.command_argv is required")
        if self.would_execute:
            raise ValueError("Execution manifests may not mark commands as executable")
        if self.executes_tools:
            raise ValueError("Execution manifests may not execute tools")

    def to_dict(self) -> dict[str, Any]:
        return {
            "command_id": self.command_id,
            "function": self.function,
            "leaderboard_id": self.leaderboard_id,
            "tool_id": self.tool_id,
            "runtime_tool_id": self.runtime_tool_id,
            "rank": self.rank,
            "runner_script": self.runner_script,
            "command_argv": list(self.command_argv),
            "out_dir": self.out_dir,
            "required_inputs": [item.to_dict() for item in self.required_inputs],
            "expected_artifacts": list(self.expected_artifacts),
            "validators": list(self.validators),
            "metric_targets": list(self.metric_targets),
            "scorer_inputs": dict(self.scorer_inputs),
            "output_contract": self.output_contract,
            "working_dir": self.working_dir,
            "would_execute": self.would_execute,
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class TaskExecutionManifest:
    leaderboard_id: str
    function: str
    fresh_execution_status: str
    readiness_status: str
    manifest_status: str
    planned_commands: list[PlannedCommand] = field(default_factory=list)
    blocked_reasons: list[str] = field(default_factory=list)
    candidate_count: int = 0
    executes_tools: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "fresh_execution_status": self.fresh_execution_status,
            "readiness_status": self.readiness_status,
            "manifest_status": self.manifest_status,
            "candidate_count": self.candidate_count,
            "planned_commands": [
                command.to_dict() for command in self.planned_commands
            ],
            "blocked_reasons": list(self.blocked_reasons),
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class AgentRuntimeExecutionManifest:
    tasks: list[TaskExecutionManifest]
    generated_from: str = ""
    readiness_generated_from: str = ""
    root: str = "."
    would_execute: bool = False
    executes_tools: bool = False

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.manifest_status] = counts.get(task.manifest_status, 0) + 1
        return dict(sorted(counts.items()))

    def command_count(self) -> int:
        return sum(len(task.planned_commands) for task in self.tasks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": EXECUTION_MANIFEST_SCHEMA_VERSION,
            "generated_from": self.generated_from,
            "readiness_generated_from": self.readiness_generated_from,
            "root": self.root,
            "task_count": len(self.tasks),
            "command_count": self.command_count(),
            "status_counts": self.status_counts(),
            "would_execute": self.would_execute,
            "executes_tools": self.executes_tools,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _planned_input(
    *,
    name: str,
    argument: str,
    resolution: ExecutionInputResolution,
    required: bool = True,
) -> PlannedInput:
    resolved = resolution.inputs.get(name)
    if resolved is not None:
        return PlannedInput(
            name=name,
            argument=argument,
            value=resolved.path,
            status=resolved.status,
            required=resolved.required if required else False,
            source=resolved.source,
        )
    return PlannedInput(
        name=name,
        argument=argument,
        value=f"<REQUIRED:{resolution.leaderboard_id}:{name}>",
        status="unresolved_placeholder",
        required=required,
        source="placeholder",
    )


def _command_inputs_for_function(
    task: FunctionTaskContract,
    *,
    resolution: ExecutionInputResolution,
) -> list[PlannedInput]:
    if task.function == "spatial_domain_detection":
        return [
            _planned_input(
                name="h5ad_path",
                argument="--h5ad-path",
                resolution=resolution,
            )
        ]
    if task.function == "spatial_variable_genes":
        return [
            _planned_input(
                name="h5ad_path",
                argument="--h5ad-path",
                resolution=resolution,
            )
        ]
    if task.function == "cell_type_annotation":
        return [
            _planned_input(
                name="spatial_h5ad",
                argument="--spatial-h5ad",
                resolution=resolution,
            ),
            _planned_input(
                name="reference_h5ad",
                argument="--reference-h5ad",
                resolution=resolution,
            ),
        ]
    if task.function == "deconvolution":
        return [
            _planned_input(
                name="spatial_h5ad",
                argument="--spatial-h5ad",
                resolution=resolution,
            ),
            _planned_input(
                name="reference_h5ad",
                argument="--reference-h5ad",
                resolution=resolution,
            ),
        ]
    if task.function == "cell_communication":
        inputs = [
            _planned_input(
                name="h5ad_path",
                argument="--h5ad-path",
                resolution=resolution,
            )
        ]
        expression_csv = resolution.inputs.get("expression_csv")
        if expression_csv is not None and expression_csv.status == "resolved":
            inputs.append(
                _planned_input(
                    name="expression_csv",
                    argument="--expression-csv",
                    resolution=resolution,
                    required=False,
                )
            )
        return inputs
    raise ValueError(f"unsupported function for execution manifest: {task.function!r}")


def _base_args_for_function(task: FunctionTaskContract) -> list[str]:
    if task.function == "spatial_domain_detection":
        return ["--dataset-name", task.leaderboard_id, "--seed", "13"]
    if task.function == "spatial_variable_genes":
        return ["--seed", "13"]
    if task.function == "cell_type_annotation":
        return []
    if task.function == "deconvolution":
        return ["--seed", "13"]
    if task.function == "cell_communication":
        return ["--seed", "13"]
    raise ValueError(f"unsupported function for execution manifest: {task.function!r}")


def _csv_data_row_count(path_text: str, root: Path) -> int:
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as handle:
        line_count = sum(1 for _line in handle)
    return max(0, line_count - 1)


def _runner_args_for_function(
    task: FunctionTaskContract,
    *,
    candidate: CandidateToolPlan | None = None,
    resolution: ExecutionInputResolution,
    root: Path,
) -> list[str]:
    if task.function == "spatial_variable_genes":
        truth_csv = resolution.inputs.get("truth_csv")
        if truth_csv is not None and truth_csv.status == "resolved":
            truth_rows = _csv_data_row_count(truth_csv.path, root)
            if truth_rows > 0:
                return ["--max-genes", str(truth_rows)]
    if (
        task.function == "cell_communication"
        and task.leaderboard_id == "cci_mosta_s37b_detail"
        and candidate is not None
        and candidate.tool_id in MOSTA_PAPER_ALIGNED_CCI_TOOLS
    ):
        truth_json = resolution.inputs.get("truth_json")
        if truth_json is not None and truth_json.status == "resolved":
            return [
                "--truth-json",
                truth_json.path,
                "--paper-aligned",
                "--paper-aligned-dataset-id",
                task.leaderboard_id,
                "--method-config-json",
                MOSTA_TOP4_METHOD_CONFIG,
                "--max-cells",
                "0",
                "--max-interactions",
                "0",
                "--timeout-seconds",
                "3600",
            ]
    return []


def _expected_artifacts(
    task: FunctionTaskContract,
    candidate: CandidateToolPlan,
) -> list[dict[str, Any]]:
    candidate_paths = set(candidate.expected_artifacts)
    artifacts: list[dict[str, Any]] = []
    for artifact in task.required_artifacts:
        relative_path = artifact.relative_path.replace("<tool>", candidate.tool_id)
        artifacts.append(
            {
                **artifact.to_dict(),
                "relative_path": relative_path,
                "planned": relative_path in candidate_paths or not candidate_paths,
            }
        )
    if (
        task.function == "cell_communication"
        and task.leaderboard_id == "cci_mosta_s37b_detail"
        and candidate.tool_id in MOSTA_PAPER_ALIGNED_CCI_TOOLS
    ):
        for artifact in artifacts:
            if artifact.get("artifact_type") == "prediction":
                artifact["validator"] = "cci_pathway_prediction_table"
                artifact["description"] = "Paper-aligned pathway-level CCI predictions."
    return artifacts


def _scorer_inputs_for_function(
    task: FunctionTaskContract,
    *,
    resolution: ExecutionInputResolution,
) -> dict[str, str]:
    if task.function == "deconvolution":
        inputs: dict[str, str] = {}
        truth_csv = resolution.inputs.get("truth_csv")
        if truth_csv is not None and truth_csv.status == "resolved":
            inputs["truth_csv"] = truth_csv.path
        row_alignment_csv = resolution.inputs.get("row_alignment_csv")
        if row_alignment_csv is not None and row_alignment_csv.status == "resolved":
            inputs["row_alignment_csv"] = row_alignment_csv.path
            inputs["prediction_row_id_column"] = "rect_index"
            inputs["truth_row_id_column"] = "spatialdwls_spot_id"
        return inputs
    if task.function in {
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
    }:
        truth_csv = resolution.inputs.get("truth_csv")
        if truth_csv is not None and truth_csv.status == "resolved":
            return {"truth_csv": truth_csv.path}
    if task.function == "cell_communication":
        truth_json = resolution.inputs.get("truth_json")
        if truth_json is not None and truth_json.status == "resolved":
            return {"truth_json": truth_json.path}
    return {}


def _build_command(
    task: FunctionTaskContract,
    readiness: TaskReadiness,
    candidate: CandidateToolPlan,
    *,
    resolution: ExecutionInputResolution,
    root: Path,
    output_root: str,
) -> PlannedCommand:
    runner_script = RUNNER_SCRIPT_BY_FUNCTION[task.function]
    out_dir = (
        Path(output_root)
        / task.leaderboard_id
        / f"rank{candidate.rank:02d}_{candidate.tool_id}"
    ).as_posix()
    required_inputs = _command_inputs_for_function(task, resolution=resolution)
    runtime_id = candidate.runtime_tool_id or candidate.tool_id
    if (
        task.function == "cell_communication"
        and task.leaderboard_id == "cci_mosta_s37b_detail"
        and candidate.tool_id == "commot"
    ):
        runtime_id = "commot_native_spatial_communication"
    argv = [HOST_PYTHON, runner_script, "--tool", runtime_id]
    for planned_input in required_inputs:
        argv.extend([planned_input.argument, planned_input.value])
    if task.function == "deconvolution":
        label_column = resolution.inputs.get("label_column")
        if label_column is not None and label_column.status == "resolved":
            argv.extend(["--label-column", label_column.path])
    argv.extend(["--out-dir", out_dir])
    argv.extend(
        _runner_args_for_function(
            task,
            candidate=candidate,
            resolution=resolution,
            root=root,
        )
    )
    argv.extend(_base_args_for_function(task))

    return PlannedCommand(
        command_id=f"{task.leaderboard_id}::{candidate.rank:02d}::{candidate.tool_id}",
        function=task.function,
        leaderboard_id=task.leaderboard_id,
        tool_id=candidate.tool_id,
        runtime_tool_id=runtime_id,
        rank=candidate.rank,
        runner_script=runner_script,
        command_argv=argv,
        out_dir=out_dir,
        required_inputs=required_inputs,
        expected_artifacts=_expected_artifacts(task, candidate),
        validators=list(readiness.validators),
        metric_targets=[metric.to_dict() for metric in task.metrics],
        scorer_inputs=_scorer_inputs_for_function(task, resolution=resolution),
        working_dir=root.as_posix(),
    )


def _manifest_status(task: FunctionTaskContract, readiness: TaskReadiness) -> str:
    if task.fresh_execution_status == "blocked" or readiness.readiness_status == "blocked":
        return "blocked"
    if readiness.readiness_status == "needs_resource_review":
        return "needs_resource_review"
    if readiness.readiness_status == "ready_for_execution_planning":
        return "planned"
    return readiness.readiness_status


def _blocked_reasons(
    task: FunctionTaskContract,
    readiness: TaskReadiness,
    *,
    sdd_runner_plan_by_id: dict[str, dict[str, Any]] | None = None,
    cci_runner_plan_by_id: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    reasons: list[str] = []
    for reason in [*task.blockers, *readiness.blockers]:
        if reason and reason not in reasons:
            reasons.append(reason)
    if _needs_sdd_multislice_runner_adapter(task, sdd_runner_plan_by_id=sdd_runner_plan_by_id):
        reasons.append(
            "Selected SDD leaderboard requires a multi-slice SDD runner adapter; "
            f"resolved inputs are documented in {SDD_MULTISLICE_CONTRACT_PATH}."
        )
    if _needs_cci_multislice_runner_adapter(task, cci_runner_plan_by_id=cci_runner_plan_by_id):
        reasons.append(
            "Selected CCI DLPFC S36B leaderboard requires a multi-slice CCI runner "
            "adapter; resolved inputs are documented in "
            "docs/leaderboard10_20260609/agent_runtime_cci_multislice_input_contract.v1.json."
        )
    return reasons


def _needs_sdd_multislice_runner_adapter(
    task: FunctionTaskContract,
    *,
    sdd_runner_plan_by_id: dict[str, dict[str, Any]] | None = None,
) -> bool:
    return (
        task.function == "spatial_domain_detection"
        and task.leaderboard_id
        in {
            "sdd_dlpfc_12_slices_crossbenchmark",
            "sdd_istbench_dlpfc_block_f",
        }
        and task.leaderboard_id not in (sdd_runner_plan_by_id or {})
    )


def _needs_cci_multislice_runner_adapter(
    task: FunctionTaskContract,
    *,
    cci_runner_plan_by_id: dict[str, dict[str, Any]] | None = None,
) -> bool:
    return (
        task.function == "cell_communication"
        and task.leaderboard_id == "cci_dlpfc_s36b"
        and task.leaderboard_id not in (cci_runner_plan_by_id or {})
    )


def _planned_inputs_from_sdd_command(command: dict[str, Any]) -> list[PlannedInput]:
    argv = [str(item) for item in command.get("command_argv") or []]

    def _arg_value(flag: str) -> str:
        try:
            return argv[argv.index(flag) + 1]
        except (ValueError, IndexError):
            return ""

    return [
        PlannedInput(
            name="input_contract",
            argument="--input-contract",
            value=_arg_value("--input-contract"),
            status="resolved",
            required=True,
            source="agent_runtime_sdd_multislice_input_contract",
        ),
        PlannedInput(
            name="subjob_strategy",
            argument="--subjob-strategy",
            value=_arg_value("--subjob-strategy"),
            status="resolved",
            required=True,
            source="agent_runtime_sdd_multislice_runner_plan",
        ),
    ]


def _planned_inputs_from_cci_command(command: dict[str, Any]) -> list[PlannedInput]:
    argv = [str(item) for item in command.get("command_argv") or []]

    def _arg_value(flag: str) -> str:
        try:
            return argv[argv.index(flag) + 1]
        except (ValueError, IndexError):
            return ""

    return [
        PlannedInput(
            name="input_contract",
            argument="--input-contract",
            value=_arg_value("--input-contract"),
            status="resolved",
            required=True,
            source="agent_runtime_cci_multislice_input_contract",
        ),
        PlannedInput(
            name="subjob_strategy",
            argument="--subjob-strategy",
            value=_arg_value("--subjob-strategy"),
            status="resolved",
            required=True,
            source="agent_runtime_cci_multislice_runner_plan",
        ),
    ]


def _build_sdd_multislice_command(
    task: FunctionTaskContract,
    readiness: TaskReadiness,
    command: dict[str, Any],
    *,
    resolution: ExecutionInputResolution,
) -> PlannedCommand:
    if str(command.get("runner_script") or "") != SDD_MULTISLICE_RUNNER_SCRIPT:
        raise ValueError("expected SDD multi-slice runner command")
    candidate = next(
        (
            item
            for item in task.candidate_tools
            if item.tool_id == str(command.get("tool_id") or "")
        ),
        None,
    )
    if candidate is None:
        raise ValueError(
            f"SDD runner plan command uses non-candidate tool: {command.get('tool_id')!r}"
        )
    runtime_id = str(command.get("runtime_tool_id") or candidate.runtime_tool_id or candidate.tool_id)
    argv = [str(item) for item in command.get("command_argv") or []]
    if "--tool" in argv:
        try:
            command_tool_arg = argv[argv.index("--tool") + 1]
        except IndexError:
            command_tool_arg = ""
        if command_tool_arg and command_tool_arg != runtime_id:
            raise ValueError(
                "SDD runner plan command --tool does not match runtime_tool_id: "
                f"{command_tool_arg!r} != {runtime_id!r}"
            )
    return PlannedCommand(
        command_id=str(command.get("command_id") or ""),
        function=task.function,
        leaderboard_id=task.leaderboard_id,
        tool_id=candidate.tool_id,
        runtime_tool_id=runtime_id,
        rank=candidate.rank,
        runner_script=SDD_MULTISLICE_RUNNER_SCRIPT,
        command_argv=argv,
        out_dir=str(command.get("out_dir") or ""),
        required_inputs=_planned_inputs_from_sdd_command(command),
        expected_artifacts=_expected_artifacts(task, candidate),
        validators=list(readiness.validators),
        metric_targets=[metric.to_dict() for metric in task.metrics],
        scorer_inputs=_scorer_inputs_for_function(task, resolution=resolution),
    )


def _build_cci_multislice_command(
    task: FunctionTaskContract,
    readiness: TaskReadiness,
    command: dict[str, Any],
    *,
    resolution: ExecutionInputResolution,
) -> PlannedCommand:
    if str(command.get("runner_script") or "") != CCI_MULTISLICE_RUNNER_SCRIPT:
        raise ValueError("expected CCI multi-slice runner command")
    candidate = next(
        (
            item
            for item in task.candidate_tools
            if item.tool_id == str(command.get("tool_id") or "")
        ),
        None,
    )
    if candidate is None:
        raise ValueError(
            f"CCI runner plan command uses non-candidate tool: {command.get('tool_id')!r}"
        )
    runtime_id = str(command.get("runtime_tool_id") or candidate.runtime_tool_id or candidate.tool_id)
    argv = [str(item) for item in command.get("command_argv") or []]
    if "--tool" in argv:
        try:
            command_tool_arg = argv[argv.index("--tool") + 1]
        except IndexError:
            command_tool_arg = ""
        if command_tool_arg and command_tool_arg != runtime_id:
            raise ValueError(
                "CCI runner plan command --tool does not match runtime_tool_id: "
                f"{command_tool_arg!r} != {runtime_id!r}"
            )
    return PlannedCommand(
        command_id=str(command.get("command_id") or ""),
        function=task.function,
        leaderboard_id=task.leaderboard_id,
        tool_id=candidate.tool_id,
        runtime_tool_id=runtime_id,
        rank=candidate.rank,
        runner_script=CCI_MULTISLICE_RUNNER_SCRIPT,
        command_argv=argv,
        out_dir=str(command.get("out_dir") or ""),
        required_inputs=_planned_inputs_from_cci_command(command),
        expected_artifacts=_expected_artifacts(task, candidate),
        validators=list(readiness.validators),
        metric_targets=[metric.to_dict() for metric in task.metrics],
        scorer_inputs=_scorer_inputs_for_function(task, resolution=resolution),
    )


def build_execution_manifest(
    plan: AgentRuntimeDryRunPlan,
    readiness_report: AgentRuntimeReadinessReport,
    *,
    root: Path | str = Path("."),
    output_root: str = DEFAULT_OUTPUT_ROOT,
    sdd_multislice_runner_plan_path: str | Path = DEFAULT_SDD_MULTISLICE_RUNNER_PLAN,
    cci_multislice_runner_plan_path: str | Path = DEFAULT_CCI_MULTISLICE_RUNNER_PLAN,
) -> AgentRuntimeExecutionManifest:
    """Build a conservative command manifest without executing any command."""

    root_path = Path(root)
    readiness_by_id = {
        task.leaderboard_id: task
        for task in readiness_report.tasks
    }
    manifest_items = _load_manifest_items(plan.generated_from)
    sdd_runner_plan_by_id = _load_sdd_runner_plan(sdd_multislice_runner_plan_path)
    cci_runner_plan_by_id = _load_cci_runner_plan(cci_multislice_runner_plan_path)
    task_manifests: list[TaskExecutionManifest] = []
    for task in plan.tasks:
        readiness = readiness_by_id.get(task.leaderboard_id)
        if readiness is None:
            raise ValueError(f"missing readiness row for {task.leaderboard_id!r}")
        manifest_item = manifest_items.get(task.leaderboard_id, {})
        if not manifest_item:
            manifest_item = {
                "leaderboard_id": task.leaderboard_id,
                "function": task.function,
                "agent_status": task.source_agent_status,
            }
        resolution = resolve_execution_inputs(manifest_item, root=root_path)
        status = _manifest_status(task, readiness)
        commands: list[PlannedCommand] = []
        if status == "planned":
            if task.leaderboard_id in sdd_runner_plan_by_id:
                candidate_tool_ids = {
                    candidate.tool_id
                    for candidate in task.candidate_tools
                }
                commands = [
                    _build_sdd_multislice_command(
                        task,
                        readiness,
                        command,
                        resolution=resolution,
                    )
                    for command in sdd_runner_plan_by_id[task.leaderboard_id].get("planned_commands") or []
                    if str(command.get("tool_id") or "") in candidate_tool_ids
                ]
            elif task.leaderboard_id in cci_runner_plan_by_id:
                candidate_tool_ids = {
                    candidate.tool_id
                    for candidate in task.candidate_tools
                }
                commands = [
                    _build_cci_multislice_command(
                        task,
                        readiness,
                        command,
                        resolution=resolution,
                    )
                    for command in cci_runner_plan_by_id[task.leaderboard_id].get("planned_commands") or []
                    if str(command.get("tool_id") or "") in candidate_tool_ids
                ]
            else:
                commands = [
                    _build_command(
                        task,
                        readiness,
                        candidate,
                        resolution=resolution,
                        root=root_path,
                        output_root=output_root,
                    )
                    for candidate in task.candidate_tools
                ]
        task_manifests.append(
            TaskExecutionManifest(
                leaderboard_id=task.leaderboard_id,
                function=task.function,
                fresh_execution_status=task.fresh_execution_status,
                readiness_status=readiness.readiness_status,
                manifest_status=status,
                planned_commands=commands,
                blocked_reasons=_blocked_reasons(
                    task,
                    readiness,
                    sdd_runner_plan_by_id=sdd_runner_plan_by_id,
                    cci_runner_plan_by_id=cci_runner_plan_by_id,
                ),
                candidate_count=len(task.candidate_tools),
            )
        )
    return AgentRuntimeExecutionManifest(
        tasks=task_manifests,
        generated_from=plan.generated_from,
        readiness_generated_from=readiness_report.generated_from,
        root=root_path.as_posix(),
    )
