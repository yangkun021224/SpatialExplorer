"""No-execution runner plan for selected SDD multi-slice leaderboards."""

from __future__ import annotations

from spatial_explorer.env_paths import host_python
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.sdd_multislice_inputs import (
    AgentRuntimeSddMultisliceInputContract,
    SddMultisliceTaskInput,
)
from spatial_explorer.agent_runtime.task_contract import AgentRuntimeDryRunPlan
from spatial_explorer.runtime_tool_ids import runtime_tool_id


SDD_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION = (
    "agent_runtime_sdd_multislice_runner_plan.v1"
)
SDD_MULTISLICE_RUNNER_SCRIPT = "scripts/run_agent_function_sdd_multislice_contract.py"
HOST_PYTHON = str(host_python())
DEFAULT_OUTPUT_ROOT = "outputs/agent_runtime_leaderboard10"


@dataclass(frozen=True)
class SddMultisliceSubjob:
    subjob_id: str
    sample_id: str
    h5ad_path: str
    slice_id: str = ""
    slice_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SddMultislicePlannedCommand:
    command_id: str
    leaderboard_id: str
    tool_id: str
    runtime_tool_id: str
    rank: int
    runner_script: str
    command_argv: list[str]
    out_dir: str
    subjob_strategy: str
    subjobs: list[SddMultisliceSubjob]
    would_execute: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.command_id:
            raise ValueError("SddMultislicePlannedCommand.command_id is required")
        if not self.runtime_tool_id:
            raise ValueError("SddMultislicePlannedCommand.runtime_tool_id is required")
        if self.would_execute or self.executes_tools:
            raise ValueError("SDD multi-slice runner plan must remain non-executable")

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
class SddMultisliceRunnerTaskPlan:
    leaderboard_id: str
    function: str
    adapter_status: str
    subjob_strategy: str
    sample_group_count: int
    original_slice_count: int
    metric_targets: list[dict[str, Any]]
    planned_commands: list[SddMultislicePlannedCommand]
    input_contract_path: str
    scientific_guardrails: list[str] = field(default_factory=list)
    would_execute: bool = False
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if self.adapter_status != "adapter_planned":
            raise ValueError("adapter_status must be adapter_planned")
        if self.would_execute or self.executes_tools:
            raise ValueError("SDD multi-slice runner task plan must remain non-executable")

    @property
    def command_count(self) -> int:
        return len(self.planned_commands)

    @property
    def subjob_count(self) -> int:
        return (
            self.planned_commands[0].subjob_count
            if self.planned_commands
            else 0
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "adapter_status": self.adapter_status,
            "subjob_strategy": self.subjob_strategy,
            "sample_group_count": self.sample_group_count,
            "original_slice_count": self.original_slice_count,
            "subjob_count": self.subjob_count,
            "metric_targets": list(self.metric_targets),
            "planned_commands": [command.to_dict() for command in self.planned_commands],
            "input_contract_path": self.input_contract_path,
            "scientific_guardrails": list(self.scientific_guardrails),
            "would_execute": self.would_execute,
            "executes_tools": self.executes_tools,
        }


@dataclass(frozen=True)
class AgentRuntimeSddMultisliceRunnerPlan:
    tasks: list[SddMultisliceRunnerTaskPlan]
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
            "schema_version": SDD_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION,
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
    input_contract: AgentRuntimeSddMultisliceInputContract,
) -> dict[str, SddMultisliceTaskInput]:
    return {task.leaderboard_id: task for task in input_contract.tasks}


def _dry_run_tasks_by_id(plan: AgentRuntimeDryRunPlan) -> dict[str, Any]:
    return {task.leaderboard_id: task for task in plan.tasks}


def _subjob_strategy(leaderboard_id: str) -> str:
    if leaderboard_id == "sdd_dlpfc_12_slices_crossbenchmark":
        return "slicewise_original_h5ad_jobs"
    if leaderboard_id == "sdd_istbench_dlpfc_block_f":
        return "sample_group_combined_h5ad_jobs"
    raise ValueError(f"unsupported SDD multi-slice leaderboard: {leaderboard_id!r}")


def _subjobs(
    task: SddMultisliceTaskInput,
    *,
    subjob_strategy: str,
) -> list[SddMultisliceSubjob]:
    if subjob_strategy == "slicewise_original_h5ad_jobs":
        jobs: list[SddMultisliceSubjob] = []
        for group in task.sample_groups:
            for slice_input in group.original_slices:
                jobs.append(
                    SddMultisliceSubjob(
                        subjob_id=f"{group.sample_id}::{slice_input.slice_id}",
                        sample_id=group.sample_id,
                        slice_id=slice_input.slice_id,
                        h5ad_path=slice_input.path,
                    )
                )
        return jobs
    if subjob_strategy == "sample_group_combined_h5ad_jobs":
        return [
            SddMultisliceSubjob(
                subjob_id=group.sample_id,
                sample_id=group.sample_id,
                h5ad_path=group.combined_h5ad,
                slice_ids=group.slice_ids,
            )
            for group in task.sample_groups
        ]
    raise ValueError(f"unsupported subjob strategy: {subjob_strategy!r}")


def _planned_command(
    *,
    leaderboard_id: str,
    tool_id: str,
    runtime_id: str,
    rank: int,
    subjob_strategy: str,
    subjobs: list[SddMultisliceSubjob],
    input_contract_path: str,
    output_root: str,
) -> SddMultislicePlannedCommand:
    out_dir = (
        Path(output_root)
        / leaderboard_id
        / f"rank{rank:02d}_{tool_id}"
    ).as_posix()
    argv = [
        HOST_PYTHON,
        SDD_MULTISLICE_RUNNER_SCRIPT,
        "--tool",
        runtime_id,
        "--leaderboard-id",
        leaderboard_id,
        "--input-contract",
        input_contract_path,
        "--subjob-strategy",
        subjob_strategy,
        "--out-dir",
        out_dir,
        "--seed",
        "13",
        "--max-obs",
        "0",
        "--max-vars",
        "0",
    ]
    return SddMultislicePlannedCommand(
        command_id=f"{leaderboard_id}::{rank:02d}::{tool_id}",
        leaderboard_id=leaderboard_id,
        tool_id=tool_id,
        runtime_tool_id=runtime_id,
        rank=rank,
        runner_script=SDD_MULTISLICE_RUNNER_SCRIPT,
        command_argv=argv,
        out_dir=out_dir,
        subjob_strategy=subjob_strategy,
        subjobs=subjobs,
    )


def _task_plan(
    *,
    input_task: SddMultisliceTaskInput,
    dry_run_task: Any,
    input_contract_path: str,
    output_root: str,
) -> SddMultisliceRunnerTaskPlan:
    strategy = _subjob_strategy(input_task.leaderboard_id)
    subjobs = _subjobs(input_task, subjob_strategy=strategy)
    commands = [
        _planned_command(
            leaderboard_id=input_task.leaderboard_id,
            tool_id=candidate.tool_id,
            runtime_id=runtime_tool_id(candidate.tool_id, candidate.runtime_tool_id),
            rank=candidate.rank,
            subjob_strategy=strategy,
            subjobs=subjobs,
            input_contract_path=input_contract_path,
            output_root=output_root,
        )
        for candidate in dry_run_task.candidate_tools
    ]
    return SddMultisliceRunnerTaskPlan(
        leaderboard_id=input_task.leaderboard_id,
        function=input_task.function,
        adapter_status="adapter_planned",
        subjob_strategy=strategy,
        sample_group_count=input_task.sample_group_count,
        original_slice_count=input_task.slice_count,
        metric_targets=[metric.to_dict() for metric in dry_run_task.metrics],
        planned_commands=commands,
        input_contract_path=input_contract_path,
        scientific_guardrails=[
            "This is a no-execution adapter plan; commands are not run here.",
            "Do not replace the multi-slice scope with one representative h5ad.",
            "Use full original slice matrices for SDD leaderboard runs; overly small bounded subsets can break GraphST HVG/PCA assumptions.",
            "Paper-aligned scoring must aggregate subjobs according to the selected leaderboard metric scope.",
        ],
    )


def build_sdd_multislice_runner_plan(
    input_contract: AgentRuntimeSddMultisliceInputContract,
    dry_run_plan: AgentRuntimeDryRunPlan,
    *,
    input_contract_path: Path | str,
    output_root: str = DEFAULT_OUTPUT_ROOT,
) -> AgentRuntimeSddMultisliceRunnerPlan:
    """Build a no-execution adapter plan for selected SDD multi-slice scopes."""

    input_contract_path_text = Path(input_contract_path).as_posix()
    dry_run_by_id = _dry_run_tasks_by_id(dry_run_plan)
    tasks: list[SddMultisliceRunnerTaskPlan] = []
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
    return AgentRuntimeSddMultisliceRunnerPlan(
        tasks=tasks,
        input_contract_path=input_contract_path_text,
        output_root=output_root,
    )
