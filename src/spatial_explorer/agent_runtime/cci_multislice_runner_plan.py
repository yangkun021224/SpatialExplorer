"""No-execution runner plan for CCI DLPFC S36B multi-slice scope."""

from __future__ import annotations

from spatial_explorer.env_paths import host_python
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.cci_multislice_inputs import (
    AgentRuntimeCciMultisliceInputContract,
    CCI_MULTISLICE_CONTRACT_PATH,
    CciMultisliceTaskInput,
)
from spatial_explorer.agent_runtime.task_contract import AgentRuntimeDryRunPlan
from spatial_explorer.runtime_tool_ids import runtime_tool_id


CCI_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION = (
    "agent_runtime_cci_multislice_runner_plan.v1"
)
CCI_MULTISLICE_RUNNER_SCRIPT = "scripts/run_agent_function_cci_multislice_contract.py"
HOST_PYTHON = str(host_python())
DEFAULT_OUTPUT_ROOT = "outputs/agent_runtime_leaderboard10"


@dataclass(frozen=True)
class CciMultisliceSubjob:
    subjob_id: str
    h5ad_path: str
    expression_csv: str
    slice_id: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CciMultislicePlannedCommand:
    command_id: str
    leaderboard_id: str
    tool_id: str
    runtime_tool_id: str
    rank: int
    runner_script: str
    command_argv: list[str]
    out_dir: str
    subjob_strategy: str
    subjobs: list[CciMultisliceSubjob]
    would_execute: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.command_id:
            raise ValueError("CciMultislicePlannedCommand.command_id is required")
        if not self.runtime_tool_id:
            raise ValueError("CciMultislicePlannedCommand.runtime_tool_id is required")
        if self.would_execute or self.executes_tools:
            raise ValueError("CCI multi-slice runner plan must remain non-executable")

    @property
    def subjob_count(self) -> int:
        return len(self.subjobs)

    def to_dict(self) -> dict[str, Any]:
        return {
            "command_id": self.command_id,
            "leaderboard_id": self.leaderboard_id,
            "tool_id": self.tool_id,
            "runtime_tool_id": self.runtime_tool_id,
            "rank": self.rank,
            "runner_script": self.runner_script,
            "command_argv": list(self.command_argv),
            "out_dir": self.out_dir,
            "subjob_strategy": self.subjob_strategy,
            "subjob_count": self.subjob_count,
            "subjobs": [subjob.to_dict() for subjob in self.subjobs],
            "would_execute": self.would_execute,
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class CciMultisliceRunnerTaskPlan:
    leaderboard_id: str
    function: str
    adapter_status: str
    subjob_strategy: str
    slice_count: int
    metric_targets: list[dict[str, Any]]
    planned_commands: list[CciMultislicePlannedCommand]
    input_contract_path: str
    scientific_guardrails: list[str] = field(default_factory=list)
    would_execute: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if self.adapter_status != "adapter_planned":
            raise ValueError("adapter_status must be adapter_planned")
        if self.would_execute or self.executes_tools:
            raise ValueError("CCI multi-slice runner task plan must remain non-executable")

    @property
    def command_count(self) -> int:
        return len(self.planned_commands)

    @property
    def subjob_count(self) -> int:
        return self.planned_commands[0].subjob_count if self.planned_commands else 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "adapter_status": self.adapter_status,
            "subjob_strategy": self.subjob_strategy,
            "slice_count": self.slice_count,
            "subjob_count": self.subjob_count,
            "metric_targets": list(self.metric_targets),
            "planned_commands": [command.to_dict() for command in self.planned_commands],
            "input_contract_path": self.input_contract_path,
            "scientific_guardrails": list(self.scientific_guardrails),
            "would_execute": self.would_execute,
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class AgentRuntimeCciMultisliceRunnerPlan:
    tasks: list[CciMultisliceRunnerTaskPlan]
    input_contract_path: str
    output_root: str = DEFAULT_OUTPUT_ROOT
    would_execute: bool = False
    executes_tools: bool = False

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.adapter_status] = counts.get(task.adapter_status, 0) + 1
        return dict(sorted(counts.items()))

    @property
    def command_count(self) -> int:
        return sum(task.command_count for task in self.tasks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": CCI_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION,
            "input_contract_path": self.input_contract_path,
            "output_root": self.output_root,
            "task_count": len(self.tasks),
            "command_count": self.command_count,
            "status_counts": self.status_counts(),
            "would_execute": self.would_execute,
            "executes_tools": self.executes_tools,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _contract_tasks_by_id(
    input_contract: AgentRuntimeCciMultisliceInputContract,
) -> dict[str, CciMultisliceTaskInput]:
    return {task.leaderboard_id: task for task in input_contract.tasks}


def _dry_run_tasks_by_id(plan: AgentRuntimeDryRunPlan) -> dict[str, Any]:
    return {task.leaderboard_id: task for task in plan.tasks}


def _subjobs(input_task: CciMultisliceTaskInput) -> list[CciMultisliceSubjob]:
    return [
        CciMultisliceSubjob(
            subjob_id=f"{input_task.leaderboard_id}::{slice_input.slice_id}",
            h5ad_path=slice_input.h5ad_path,
            expression_csv=slice_input.csv_path,
            slice_id=slice_input.slice_id,
        )
        for slice_input in input_task.slices
    ]


def _planned_command(
    *,
    leaderboard_id: str,
    tool_id: str,
    runtime_id: str,
    rank: int,
    subjobs: list[CciMultisliceSubjob],
    input_contract_path: str,
    output_root: str,
) -> CciMultislicePlannedCommand:
    out_dir = (
        Path(output_root)
        / leaderboard_id
        / f"rank{rank:02d}_{tool_id}"
    ).as_posix()
    argv = [
        HOST_PYTHON,
        CCI_MULTISLICE_RUNNER_SCRIPT,
        "--tool",
        runtime_id,
        "--leaderboard-id",
        leaderboard_id,
        "--input-contract",
        input_contract_path,
        "--subjob-strategy",
        "slicewise_prepared_h5ad_jobs",
        "--slice-ids",
        ",".join(subjob.slice_id for subjob in subjobs),
        "--out-dir",
        out_dir,
        "--seed",
        "13",
    ]
    return CciMultislicePlannedCommand(
        command_id=f"{leaderboard_id}::{rank:02d}::{tool_id}",
        leaderboard_id=leaderboard_id,
        tool_id=tool_id,
        runtime_tool_id=runtime_id,
        rank=rank,
        runner_script=CCI_MULTISLICE_RUNNER_SCRIPT,
        command_argv=argv,
        out_dir=out_dir,
        subjob_strategy="slicewise_prepared_h5ad_jobs",
        subjobs=subjobs,
    )


def _task_plan(
    *,
    input_task: CciMultisliceTaskInput,
    dry_run_task: Any,
    input_contract_path: str,
    output_root: str,
) -> CciMultisliceRunnerTaskPlan:
    subjobs = _subjobs(input_task)
    commands = [
        _planned_command(
            leaderboard_id=input_task.leaderboard_id,
            tool_id=candidate.tool_id,
            runtime_id=runtime_tool_id(candidate.tool_id, candidate.runtime_tool_id),
            rank=candidate.rank,
            subjobs=subjobs,
            input_contract_path=input_contract_path,
            output_root=output_root,
        )
        for candidate in dry_run_task.candidate_tools
    ]
    return CciMultisliceRunnerTaskPlan(
        leaderboard_id=input_task.leaderboard_id,
        function=input_task.function,
        adapter_status="adapter_planned",
        subjob_strategy="slicewise_prepared_h5ad_jobs",
        slice_count=input_task.slice_count,
        metric_targets=[metric.to_dict() for metric in dry_run_task.metrics],
        planned_commands=commands,
        input_contract_path=input_contract_path,
        scientific_guardrails=[
            "This is a no-execution adapter plan; commands are not run here.",
            "Do not replace DLPFC S36B with a single slice.",
            "Paper-aligned scoring must aggregate slice-level outputs before Avg_F1 claims.",
        ],
    )


def build_cci_multislice_runner_plan(
    input_contract: AgentRuntimeCciMultisliceInputContract,
    dry_run_plan: AgentRuntimeDryRunPlan,
    *,
    input_contract_path: Path | str = CCI_MULTISLICE_CONTRACT_PATH,
    output_root: str = DEFAULT_OUTPUT_ROOT,
) -> AgentRuntimeCciMultisliceRunnerPlan:
    """Build a no-execution adapter plan for CCI DLPFC S36B."""

    input_contract_path_text = Path(input_contract_path).as_posix()
    dry_run_by_id = _dry_run_tasks_by_id(dry_run_plan)
    tasks: list[CciMultisliceRunnerTaskPlan] = []
    for input_task in _contract_tasks_by_id(input_contract).values():
        dry_run_task = dry_run_by_id.get(input_task.leaderboard_id)
        if dry_run_task is None:
            raise ValueError(f"missing dry-run task for {input_task.leaderboard_id!r}")
        tasks.append(
            _task_plan(
                input_task=input_task,
                dry_run_task=dry_run_task,
                input_contract_path=input_contract_path_text,
                output_root=output_root,
            )
        )
    return AgentRuntimeCciMultisliceRunnerPlan(
        tasks=tasks,
        input_contract_path=input_contract_path_text,
        output_root=output_root,
    )
