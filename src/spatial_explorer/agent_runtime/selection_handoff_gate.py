"""No-execution gate for switching selection ranking sources.

The gate decides whether a data-feature shadow ranking is safe to promote into
the retained selector. It is intentionally conservative: any changed order
requires manual review before the static-prior selector can be replaced.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SELECTION_HANDOFF_GATE_SCHEMA_VERSION = "agent_runtime_selection_handoff_gate.v1"


@dataclass(frozen=True)
class SelectionHandoffIssue:
    issue_type: str
    severity: str
    detail: str
    leaderboard_id: str = ""
    function: str = ""

    def __post_init__(self) -> None:
        if not self.issue_type:
            raise ValueError("SelectionHandoffIssue.issue_type is required")
        if self.severity not in {"blocker", "warning"}:
            raise ValueError("SelectionHandoffIssue.severity is invalid")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SelectionHandoffTask:
    leaderboard_id: str
    function: str
    shadow_status: str
    current_static_order: list[str]
    shadow_data_feature_order: list[str]
    order_changed: bool
    handoff_decision: str
    issues: list[SelectionHandoffIssue] = field(default_factory=list)
    would_update_selection: bool = False
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def __post_init__(self) -> None:
        if (
            self.would_update_selection
            or self.executes_tools
            or self.would_execute
            or self.would_score
        ):
            raise ValueError("SelectionHandoffTask must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "shadow_status": self.shadow_status,
            "current_static_order": list(self.current_static_order),
            "shadow_data_feature_order": list(self.shadow_data_feature_order),
            "order_changed": self.order_changed,
            "handoff_decision": self.handoff_decision,
            "issues": [issue.to_dict() for issue in self.issues],
            "would_update_selection": self.would_update_selection,
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
        }


@dataclass(frozen=True)
class SelectionHandoffGate:
    tasks: list[SelectionHandoffTask]
    issues: list[SelectionHandoffIssue] = field(default_factory=list)
    source_paths: dict[str, str] = field(default_factory=dict)
    auto_handoff_allowed: bool = False
    would_update_selection: bool = False
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def __post_init__(self) -> None:
        if (
            self.would_update_selection
            or self.executes_tools
            or self.would_execute
            or self.would_score
        ):
            raise ValueError("SelectionHandoffGate must remain non-executable")

    @property
    def handoff_status(self) -> str:
        issues = [
            *self.issues,
            *[issue for task in self.tasks for issue in task.issues],
        ]
        if any(issue.severity == "blocker" for issue in issues):
            if any(issue.issue_type == "shadow_order_changed" for issue in issues):
                non_change_blockers = [
                    issue
                    for issue in issues
                    if issue.severity == "blocker"
                    and issue.issue_type != "shadow_order_changed"
                ]
                if not non_change_blockers:
                    return "manual_review_required"
            return "blocked"
        return "auto_handoff_ready" if self.auto_handoff_allowed else "blocked"

    def order_changed_count(self) -> int:
        return sum(1 for task in self.tasks if task.order_changed)

    def _issue_counts(self, severity: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for issue in self.issues:
            if issue.severity != severity:
                continue
            counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        for task in self.tasks:
            for issue in task.issues:
                if issue.severity != severity:
                    continue
                counts[issue.issue_type] = counts.get(issue.issue_type, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SELECTION_HANDOFF_GATE_SCHEMA_VERSION,
            "handoff_status": self.handoff_status,
            "auto_handoff_allowed": self.auto_handoff_allowed,
            "task_count": len(self.tasks),
            "order_changed_count": self.order_changed_count(),
            "blocker_counts": self._issue_counts("blocker"),
            "warning_counts": self._issue_counts("warning"),
            "source_paths": dict(self.source_paths),
            "would_update_selection": self.would_update_selection,
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "issues": [issue.to_dict() for issue in self.issues],
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _true_flags(payload: dict[str, Any]) -> list[str]:
    return [
        flag
        for flag in (
            "executes_tools",
            "would_execute",
            "would_score",
            "would_update_selection",
        )
        if payload.get(flag) is True
    ]


def _top_level_issues(
    *,
    capability_audit: dict[str, Any],
    shadow_ranking: dict[str, Any],
) -> list[SelectionHandoffIssue]:
    issues: list[SelectionHandoffIssue] = []
    if capability_audit.get("audit_status") != "data_feature_ranking_ready":
        issues.append(
            SelectionHandoffIssue(
                issue_type="capability_audit_not_ready",
                severity="blocker",
                detail=(
                    "Selection capability audit must be data_feature_ranking_ready "
                    "before promoting data-feature ranking."
                ),
            )
        )
    for context, payload in (
        ("capability_audit", capability_audit),
        ("shadow_ranking", shadow_ranking),
    ):
        for flag in _true_flags(payload):
            issues.append(
                SelectionHandoffIssue(
                    issue_type="execution_flag_violation",
                    severity="blocker",
                    detail=f"{context} has {flag}=true",
                )
            )
    if shadow_ranking.get("comparison_scope") != "current_selected_candidates_only":
        issues.append(
            SelectionHandoffIssue(
                issue_type="unexpected_shadow_scope",
                severity="blocker",
                detail="Shadow ranking must compare only current selected candidates.",
            )
        )
    return issues


def _task_handoff(task: dict[str, Any]) -> SelectionHandoffTask:
    leaderboard_id = str(task.get("leaderboard_id") or "")
    function = str(task.get("function") or "")
    shadow_status = str(task.get("shadow_status") or "")
    current_order = [str(tool_id) for tool_id in task.get("current_static_order") or []]
    shadow_order = [
        str(tool_id) for tool_id in task.get("shadow_data_feature_order") or []
    ]
    order_changed = bool(task.get("order_changed"))
    issues: list[SelectionHandoffIssue] = []
    if order_changed:
        issues.append(
            SelectionHandoffIssue(
                issue_type="shadow_order_changed",
                severity="blocker",
                leaderboard_id=leaderboard_id,
                function=function,
                detail=(
                    "Shadow data-feature order differs from current static-prior "
                    f"order: {current_order} -> {shadow_order}."
                ),
            )
        )
    if shadow_status == "no_selected_candidates":
        issues.append(
            SelectionHandoffIssue(
                issue_type="no_selected_candidates",
                severity="warning",
                leaderboard_id=leaderboard_id,
                function=function,
                detail="No current selected candidates were available for shadow comparison.",
            )
        )
    for flag in _true_flags(task):
        issues.append(
            SelectionHandoffIssue(
                issue_type="execution_flag_violation",
                severity="blocker",
                leaderboard_id=leaderboard_id,
                function=function,
                detail=f"Shadow task has {flag}=true.",
            )
        )
    blocker_present = any(issue.severity == "blocker" for issue in issues)
    decision = "manual_review_required" if order_changed else "auto_handoff_ready"
    if blocker_present and not order_changed:
        decision = "blocked"
    return SelectionHandoffTask(
        leaderboard_id=leaderboard_id,
        function=function,
        shadow_status=shadow_status,
        current_static_order=current_order,
        shadow_data_feature_order=shadow_order,
        order_changed=order_changed,
        handoff_decision=decision,
        issues=issues,
    )


def build_selection_handoff_gate(
    *,
    capability_audit: dict[str, Any],
    shadow_ranking: dict[str, Any],
    capability_audit_source: str = "",
    shadow_ranking_source: str = "",
) -> SelectionHandoffGate:
    """Return a no-execution gate for promoting shadow ranking to selection."""

    top_level_issues = _top_level_issues(
        capability_audit=capability_audit,
        shadow_ranking=shadow_ranking,
    )
    tasks = [_task_handoff(dict(task)) for task in shadow_ranking.get("tasks", []) or []]
    all_issues = [
        *top_level_issues,
        *[issue for task in tasks for issue in task.issues if issue.severity == "blocker"],
    ]
    auto_handoff_allowed = (
        not all_issues
        and capability_audit.get("audit_status") == "data_feature_ranking_ready"
        and shadow_ranking.get("order_changed_count", 0) == 0
    )
    source_paths = {
        key: value
        for key, value in {
            "capability_audit": capability_audit_source,
            "shadow_ranking": shadow_ranking_source,
        }.items()
        if value
    }
    return SelectionHandoffGate(
        tasks=tasks,
        issues=top_level_issues,
        source_paths=source_paths,
        auto_handoff_allowed=auto_handoff_allowed,
    )
