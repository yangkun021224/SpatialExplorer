"""No-execution scorer support preflight for paper metric targets."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from spatial_explorer.agent_runtime.scorer_dispatch import DISPATCH_PRODUCIBLE_OUTPUT_KEYS
from spatial_explorer.agent_runtime.task_contract import AgentRuntimeDryRunPlan


SCORER_PREFLIGHT_SCHEMA_VERSION = "agent_runtime_scorer_preflight.v1"

SUPPORTED_METRIC_OUTPUT_KEYS = {
    "spatial_domain_detection": {
        "ARI": "ARI",
        "NMI": "NMI",
        "PAS": "PAS",
        "CHAOS": "CHAOS",
    },
    "spatial_variable_genes": {
        "Kendall": "Kendall",
        "auPRC": "auPRC",
    },
    "cell_type_annotation": {
        "Accuracy": "accuracy",
        "median_Accuracy": "median_accuracy",
    },
    "deconvolution": {
        "JSD": "JSD",
        "RMSE": "RMSE",
    },
    "cell_communication": {
        "F1": "f1",
        "Precision": "precision",
        "Recall": "recall",
    },
}


@dataclass(frozen=True)
class MetricSupportCheck:
    metric_name: str
    direction: str
    output_key: str
    support_status: str
    detail: str = ""

    def __post_init__(self) -> None:
        if self.direction not in {"higher", "lower", "unknown"}:
            raise ValueError("MetricSupportCheck.direction is invalid")
        if self.support_status not in {"supported", "unsupported"}:
            raise ValueError("MetricSupportCheck.support_status is invalid")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskScorerPreflight:
    leaderboard_id: str
    function: str
    scorer_id: str
    support_status: str
    metric_checks: list[MetricSupportCheck]
    gate_status: str = ""
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def __post_init__(self) -> None:
        if self.support_status not in {"supported", "unsupported"}:
            raise ValueError("TaskScorerPreflight.support_status is invalid")
        if self.executes_tools or self.would_execute or self.would_score:
            raise ValueError("TaskScorerPreflight must remain non-executable")

    def unsupported_metric_count(self) -> int:
        return sum(
            1 for metric in self.metric_checks
            if metric.support_status == "unsupported"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "scorer_id": self.scorer_id,
            "gate_status": self.gate_status,
            "support_status": self.support_status,
            "unsupported_metric_count": self.unsupported_metric_count(),
            "metric_checks": [metric.to_dict() for metric in self.metric_checks],
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
        }


@dataclass(frozen=True)
class AgentRuntimeScorerPreflightReport:
    tasks: list[TaskScorerPreflight] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.support_status] = counts.get(task.support_status, 0) + 1
        return dict(sorted(counts.items()))

    def unsupported_metric_count(self) -> int:
        return sum(task.unsupported_metric_count() for task in self.tasks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCORER_PREFLIGHT_SCHEMA_VERSION,
            "task_count": len(self.tasks),
            "status_counts": self.status_counts(),
            "unsupported_metric_count": self.unsupported_metric_count(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _scoring_tasks_by_id(scoring_gate: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in scoring_gate.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _metric_directions(metrics: list[Any]) -> dict[str, set[str]]:
    directions: dict[str, set[str]] = {}
    for metric in metrics:
        name = str(metric.name)
        directions.setdefault(name, set()).add(str(metric.direction))
    return directions


def _metric_check(
    function: str,
    metric: Any,
    *,
    directions_by_metric: dict[str, set[str]],
) -> MetricSupportCheck:
    metric_name = str(metric.name)
    output_key = SUPPORTED_METRIC_OUTPUT_KEYS.get(function, {}).get(metric_name, "")
    producible_output_keys = DISPATCH_PRODUCIBLE_OUTPUT_KEYS.get(function, set())
    directions = directions_by_metric.get(metric_name, set())
    has_direction_conflict = len(directions) > 1
    supported = bool(output_key) and output_key in producible_output_keys and not has_direction_conflict
    detail = "metric target has a declared scorer output key"
    if not output_key:
        detail = "metric target has no dispatch-producible scorer output key"
    elif output_key not in producible_output_keys:
        detail = (
            "metric target output key is declared but not produced by scorer dispatch"
        )
    elif has_direction_conflict:
        detail = (
            "metric target has conflicting directions within the same task: "
            + ", ".join(sorted(directions))
        )
    return MetricSupportCheck(
        metric_name=metric_name,
        direction=str(metric.direction),
        output_key=output_key,
        support_status="supported" if supported else "unsupported",
        detail=detail,
    )


def build_scorer_preflight_report(
    dry_run_plan: AgentRuntimeDryRunPlan,
    *,
    scoring_gate: dict[str, Any],
) -> AgentRuntimeScorerPreflightReport:
    """Check metric-target scorer support without executing scorers."""

    if scoring_gate.get("schema_version") != "agent_runtime_scoring_arbitration_gate.v1":
        raise ValueError("expected agent_runtime_scoring_arbitration_gate.v1")
    scoring_by_id = _scoring_tasks_by_id(scoring_gate)
    tasks: list[TaskScorerPreflight] = []
    for task in dry_run_plan.tasks:
        scoring_task = scoring_by_id.get(task.leaderboard_id, {})
        directions_by_metric = _metric_directions(task.metrics)
        checks = [
            _metric_check(
                task.function,
                metric,
                directions_by_metric=directions_by_metric,
            )
            for metric in task.metrics
        ]
        support_status = (
            "unsupported"
            if any(check.support_status == "unsupported" for check in checks)
            else "supported"
        )
        scorer = scoring_task.get("scorer") or {}
        tasks.append(
            TaskScorerPreflight(
                leaderboard_id=task.leaderboard_id,
                function=task.function,
                scorer_id=str(scorer.get("scorer_id") or ""),
                gate_status=str(scoring_task.get("gate_status") or ""),
                support_status=support_status,
                metric_checks=checks,
            )
        )
    return AgentRuntimeScorerPreflightReport(tasks=tasks)
