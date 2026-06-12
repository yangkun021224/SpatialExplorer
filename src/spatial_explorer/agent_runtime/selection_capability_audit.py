"""No-execution audit for Agent runtime selection metadata readiness."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SELECTION_CAPABILITY_AUDIT_SCHEMA_VERSION = (
    "agent_runtime_selection_capability_audit.v1"
)


@dataclass(frozen=True)
class SelectionCapabilityFunctionAudit:
    function: str
    candidate_count: int
    data_feature_ready_count: int
    registry_tool_missing_count: int
    data_feature_match_missing_count: int
    runner_unavailable_count: int
    data_feature_ranking_ready: bool
    selection_bases: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SelectionCapabilityAudit:
    functions: list[SelectionCapabilityFunctionAudit]
    blocker_counts: dict[str, int]
    source_path: str = ""
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def __post_init__(self) -> None:
        if self.executes_tools or self.would_execute or self.would_score:
            raise ValueError("SelectionCapabilityAudit must remain non-executable")

    @property
    def audit_status(self) -> str:
        if self.blocker_counts:
            return "data_feature_ranking_blocked"
        return "data_feature_ranking_ready"

    def candidate_count(self) -> int:
        return sum(function.candidate_count for function in self.functions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SELECTION_CAPABILITY_AUDIT_SCHEMA_VERSION,
            "audit_status": self.audit_status,
            "source_path": self.source_path,
            "candidate_count": self.candidate_count(),
            "blocker_counts": dict(sorted(self.blocker_counts.items())),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "functions": [function.to_dict() for function in self.functions],
        }


def _risk_counts(candidate_tools: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for candidate in candidate_tools:
        for risk in candidate.get("risks", []) or []:
            risk_key = str(risk or "")
            if risk_key:
                counts[risk_key] = counts.get(risk_key, 0) + 1
    return counts


def _function_audit(function: str, tasks: list[dict[str, Any]]) -> SelectionCapabilityFunctionAudit:
    candidates = [
        dict(candidate)
        for task in tasks
        for candidate in task.get("candidate_tools", []) or []
    ]
    risk_counts = _risk_counts(candidates)
    ready_count = sum(
        1
        for candidate in candidates
        if (candidate.get("capability_audit") or {}).get(
            "data_feature_match_ready_for_ranking"
        )
        is True
    )
    selection_bases = sorted(
        {
            str(candidate.get("selection_basis") or "")
            for candidate in candidates
            if str(candidate.get("selection_basis") or "")
        }
    )
    return SelectionCapabilityFunctionAudit(
        function=function,
        candidate_count=len(candidates),
        data_feature_ready_count=ready_count,
        registry_tool_missing_count=risk_counts.get("registry_tool_missing", 0),
        data_feature_match_missing_count=risk_counts.get(
            "data_feature_match_missing",
            0,
        ),
        runner_unavailable_count=risk_counts.get("runner_unavailable", 0),
        data_feature_ranking_ready=bool(candidates) and ready_count == len(candidates),
        selection_bases=selection_bases,
    )


def build_selection_capability_audit(
    selection_report: dict[str, Any],
    *,
    source_path: str = "",
) -> SelectionCapabilityAudit:
    """Summarize whether current selected candidates can support data-feature ranking."""

    tasks_by_function: dict[str, list[dict[str, Any]]] = {}
    for task in selection_report.get("tasks", []) or []:
        function = str(task.get("function") or "")
        if not function:
            continue
        tasks_by_function.setdefault(function, []).append(dict(task))

    functions = [
        _function_audit(function, tasks_by_function[function])
        for function in sorted(tasks_by_function)
    ]
    blocker_counts: dict[str, int] = {}
    for function in functions:
        if function.registry_tool_missing_count:
            blocker_counts["registry_tool_missing"] = (
                blocker_counts.get("registry_tool_missing", 0)
                + function.registry_tool_missing_count
            )
        if function.data_feature_match_missing_count:
            blocker_counts["data_feature_match_missing"] = (
                blocker_counts.get("data_feature_match_missing", 0)
                + function.data_feature_match_missing_count
            )
        if function.runner_unavailable_count:
            blocker_counts["runner_unavailable"] = (
                blocker_counts.get("runner_unavailable", 0)
                + function.runner_unavailable_count
            )

    return SelectionCapabilityAudit(
        functions=functions,
        blocker_counts=blocker_counts,
        source_path=source_path,
    )
