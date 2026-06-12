"""Serializable contracts for dry-run Agent function execution planning."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from spatial_explorer.agent_runtime.taxonomy import (
    canonical_function,
    registry_category_for_function,
    runtime_skill_for_function,
)
from spatial_explorer.runtime_tool_ids import runtime_tool_id

FUNCTION_TASK_SCHEMA_VERSION = "function_task_contract.v1"
DRY_RUN_PLAN_SCHEMA_VERSION = "agent_runtime_dry_run_plan.v1"


@dataclass(frozen=True)
class MetricTarget:
    name: str
    direction: str
    paper_best_method: str = ""
    paper_best_value: float | int | None = None
    target_id: str = ""

    def __post_init__(self) -> None:
        if not str(self.name or "").strip():
            raise ValueError("MetricTarget.name is required")
        if self.direction not in {"higher", "lower", "unknown"}:
            raise ValueError("MetricTarget.direction must be higher, lower, or unknown")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RequiredArtifact:
    artifact_type: str
    relative_path: str
    required: bool = True
    validator: str = ""
    description: str = ""

    def __post_init__(self) -> None:
        if not str(self.artifact_type or "").strip():
            raise ValueError("RequiredArtifact.artifact_type is required")
        if not str(self.relative_path or "").strip():
            raise ValueError("RequiredArtifact.relative_path is required")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CandidateToolPlan:
    tool_id: str
    rank: int
    selection_reason: str
    expected_artifacts: list[str] = field(default_factory=list)
    execution_route: str = "agent_function_contract"
    runtime_tool_id: str = ""
    registry_tool_id: str = ""
    selector_score: float = 0.0
    selector_rationale: list[str] = field(default_factory=list)
    selection_source: str = ""
    selection_basis: str = ""
    capability_audit: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not str(self.tool_id or "").strip():
            raise ValueError("CandidateToolPlan.tool_id is required")
        if int(self.rank) < 1:
            raise ValueError("CandidateToolPlan.rank must be >= 1")
        if not str(self.runtime_tool_id or "").strip():
            object.__setattr__(
                self,
                "runtime_tool_id",
                runtime_tool_id(self.tool_id),
            )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FunctionTaskContract:
    leaderboard_id: str
    function: str
    metrics: list[MetricTarget]
    required_artifacts: list[RequiredArtifact]
    candidate_tools: list[CandidateToolPlan] = field(default_factory=list)
    dataset_filter: dict[str, Any] = field(default_factory=dict)
    target_file: str = ""
    paper_or_source: str = ""
    source_agent_status: str = ""
    fresh_execution_status: str = "planned"
    claim_boundary: str = ""
    blockers: list[str] = field(default_factory=list)
    selection_reason: str = ""

    def __post_init__(self) -> None:
        if not str(self.leaderboard_id or "").strip():
            raise ValueError("FunctionTaskContract.leaderboard_id is required")
        canonical = canonical_function(self.function)
        object.__setattr__(self, "function", canonical)
        if not self.metrics:
            raise ValueError("FunctionTaskContract.metrics must not be empty")
        if not self.required_artifacts:
            raise ValueError("FunctionTaskContract.required_artifacts must not be empty")
        if self.fresh_execution_status not in {"planned", "needs_resource_review", "blocked"}:
            raise ValueError(
                "FunctionTaskContract.fresh_execution_status must be planned, "
                "needs_resource_review, or blocked"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": FUNCTION_TASK_SCHEMA_VERSION,
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "registry_category": registry_category_for_function(self.function),
            "runtime_skill_category": runtime_skill_for_function(self.function),
            "dataset_filter": dict(self.dataset_filter),
            "target_file": self.target_file,
            "paper_or_source": self.paper_or_source,
            "metrics": [metric.to_dict() for metric in self.metrics],
            "required_artifacts": [
                artifact.to_dict() for artifact in self.required_artifacts
            ],
            "candidate_tools": [tool.to_dict() for tool in self.candidate_tools],
            "source_agent_status": self.source_agent_status,
            "fresh_execution_status": self.fresh_execution_status,
            "claim_boundary": self.claim_boundary,
            "blockers": list(self.blockers),
            "selection_reason": self.selection_reason,
            "executes_tools": False,
        }


@dataclass(frozen=True)
class AgentRuntimeDryRunPlan:
    tasks: list[FunctionTaskContract]
    generated_from: str = ""
    top_n: int = 4

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.fresh_execution_status] = (
                counts.get(task.fresh_execution_status, 0) + 1
            )
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": DRY_RUN_PLAN_SCHEMA_VERSION,
            "generated_from": self.generated_from,
            "task_count": len(self.tasks),
            "top_n": self.top_n,
            "status_counts": self.status_counts(),
            "executes_tools": False,
            "tasks": [task.to_dict() for task in self.tasks],
        }
