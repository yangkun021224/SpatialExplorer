"""No-execution report for unresolved runtime input gaps."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


INPUT_GAP_REPORT_SCHEMA_VERSION = "agent_runtime_input_gap_report.v1"


@dataclass(frozen=True)
class InputGapTask:
    leaderboard_id: str
    function: str
    manifest_status: str
    gap_category: str
    unresolved_count: int
    unresolved_inputs: list[dict[str, Any]]
    recommended_next_step: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimeInputGapReport:
    tasks: list[InputGapTask] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False

    def unresolved_required_input_count(self) -> int:
        return sum(task.unresolved_count for task in self.tasks)

    def gap_category_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.gap_category] = counts.get(task.gap_category, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": INPUT_GAP_REPORT_SCHEMA_VERSION,
            "task_count": len(self.tasks),
            "unresolved_required_input_count": self.unresolved_required_input_count(),
            "gap_category_counts": self.gap_category_counts(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _gap_category(task: dict[str, Any]) -> str:
    function = str(task.get("function") or "")
    leaderboard_id = str(task.get("leaderboard_id") or "")
    if function == "spatial_domain_detection":
        return "multi_slice_sdd_input_model"
    if function == "cell_communication":
        return "cci_expression_csv_to_h5ad_conversion"
    return f"{function or 'unknown'}_input_resolution"


def _recommendation(task: dict[str, Any], category: str) -> str:
    leaderboard_id = str(task.get("leaderboard_id") or "")
    if category == "multi_slice_sdd_input_model":
        return (
            f"Implement a multi-slice SDD runner adapter for {leaderboard_id} using the "
            "resolved SDD multi-slice input contract; do not collapse the selected paper "
            "scope into a single representative h5ad."
        )
    if category == "cci_expression_csv_to_h5ad_conversion":
        return (
            f"Add an explicit CCI CSV-to-AnnData preparation step for {leaderboard_id} "
            "with coordinate, cell-type, and expression schema validation."
        )
    return f"Resolve required runner inputs for {leaderboard_id} before real execution."


def _unresolved_inputs(task: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        dict(item)
        for item in task.get("unresolved_required_inputs") or []
    ]


def _runner_adapter_blockers(task: dict[str, Any]) -> list[dict[str, Any]]:
    blockers: list[dict[str, Any]] = []
    for blocker in task.get("blockers") or []:
        if blocker.get("blocker_type") != "needs_runner_adapter":
            continue
        blockers.append(
            {
                "blocker_type": blocker.get("blocker_type"),
                "detail": blocker.get("detail"),
            }
        )
    return blockers


def build_input_gap_report(
    preflight_gate: dict[str, Any],
) -> AgentRuntimeInputGapReport:
    """Summarize unresolved required inputs from the real-run preflight gate."""

    if preflight_gate.get("schema_version") != "agent_runtime_real_run_preflight_gate.v1":
        raise ValueError("expected agent_runtime_real_run_preflight_gate.v1")
    tasks: list[InputGapTask] = []
    for task in preflight_gate.get("tasks") or []:
        unresolved = _unresolved_inputs(task)
        runner_adapter_blockers = _runner_adapter_blockers(task)
        if not unresolved and not runner_adapter_blockers:
            continue
        category = _gap_category(task)
        gap_items = unresolved if unresolved else runner_adapter_blockers
        unresolved_count = len(unresolved)
        tasks.append(
            InputGapTask(
                leaderboard_id=str(task.get("leaderboard_id") or ""),
                function=str(task.get("function") or ""),
                manifest_status=str(task.get("manifest_status") or ""),
                gap_category=category,
                unresolved_count=unresolved_count,
                unresolved_inputs=gap_items,
                recommended_next_step=_recommendation(task, category),
            )
        )
    return AgentRuntimeInputGapReport(tasks=tasks)
