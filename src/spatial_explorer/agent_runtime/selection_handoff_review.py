"""No-execution review for selection handoff decisions."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SELECTION_HANDOFF_REVIEW_SCHEMA_VERSION = "agent_runtime_selection_handoff_review.v1"


@dataclass(frozen=True)
class SelectionHandoffChangedTaskReview:
    leaderboard_id: str
    function: str
    current_static_order: list[str]
    shadow_data_feature_order: list[str]
    top_static_tool: str
    top_shadow_tool: str
    top_static_score: float
    top_shadow_score: float
    top_static_rationale: list[str] = field(default_factory=list)
    top_shadow_rationale: list[str] = field(default_factory=list)
    top_shadow_warnings: list[str] = field(default_factory=list)
    profile_assumptions: dict[str, Any] = field(default_factory=dict)
    review_decision: str = "do_not_auto_promote"
    review_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SelectionHandoffReview:
    review_status: str
    recommended_action: str
    changed_tasks: list[SelectionHandoffChangedTaskReview]
    source_paths: dict[str, str] = field(default_factory=dict)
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
            raise ValueError("SelectionHandoffReview must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SELECTION_HANDOFF_REVIEW_SCHEMA_VERSION,
            "review_status": self.review_status,
            "recommended_action": self.recommended_action,
            "changed_task_count": len(self.changed_tasks),
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "changed_tasks": [task.to_dict() for task in self.changed_tasks],
        }


def _by_leaderboard_id(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in payload.get("tasks", []) or []
        if str(task.get("leaderboard_id") or "")
    }


def _candidate_by_tool_id(task: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(candidate.get("tool_id") or ""): dict(candidate)
        for candidate in task.get("candidate_tools", []) or []
        if str(candidate.get("tool_id") or "")
    }


def _shadow_candidate_by_tool_id(task: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(candidate.get("tool_id") or ""): dict(candidate)
        for candidate in task.get("shadow_candidates", []) or []
        if str(candidate.get("tool_id") or "")
    }


def _score(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return 0.0


def _review_notes(
    *,
    top_static_tool: str,
    top_shadow_tool: str,
    top_static_rationale: list[str],
    top_shadow_rationale: list[str],
    top_shadow_warnings: list[str],
) -> list[str]:
    notes = [
        (
            "Static selector and data-feature shadow selector disagree on the "
            f"top tool ({top_static_tool} vs {top_shadow_tool})."
        )
    ]
    if any("base_prior" in item for item in top_static_rationale):
        notes.append("Static order is driven by curated base/dataset/objective priors.")
    if any("pilot_prior" in item for item in top_shadow_rationale):
        notes.append("Shadow order is influenced by ToolSelector pilot platform priors.")
    if top_shadow_warnings:
        notes.append(
            "Shadow top tool has warnings that must be reviewed before promotion: "
            + " | ".join(top_shadow_warnings)
        )
    notes.append("Do not replace the retained selector until a hybrid policy is reviewed.")
    return notes


def _changed_task_review(
    *,
    selection_task: dict[str, Any],
    shadow_task: dict[str, Any],
) -> SelectionHandoffChangedTaskReview:
    current_order = [
        str(tool_id) for tool_id in shadow_task.get("current_static_order", []) or []
    ]
    shadow_order = [
        str(tool_id)
        for tool_id in shadow_task.get("shadow_data_feature_order", []) or []
    ]
    top_static_tool = current_order[0] if current_order else ""
    top_shadow_tool = shadow_order[0] if shadow_order else ""
    static_candidates = _candidate_by_tool_id(selection_task)
    shadow_candidates = _shadow_candidate_by_tool_id(shadow_task)
    static_top = static_candidates.get(top_static_tool, {})
    shadow_top = shadow_candidates.get(top_shadow_tool, {})
    top_static_rationale = [
        str(item) for item in static_top.get("selector_rationale", []) or []
    ]
    top_shadow_rationale = [
        str(item) for item in shadow_top.get("shadow_rationale", []) or []
    ]
    top_shadow_warnings = [
        str(item) for item in shadow_top.get("shadow_warnings", []) or []
    ]
    return SelectionHandoffChangedTaskReview(
        leaderboard_id=str(shadow_task.get("leaderboard_id") or ""),
        function=str(shadow_task.get("function") or selection_task.get("function") or ""),
        current_static_order=current_order,
        shadow_data_feature_order=shadow_order,
        top_static_tool=top_static_tool,
        top_shadow_tool=top_shadow_tool,
        top_static_score=_score(static_top.get("selector_score")),
        top_shadow_score=_score(shadow_top.get("shadow_score")),
        top_static_rationale=top_static_rationale,
        top_shadow_rationale=top_shadow_rationale,
        top_shadow_warnings=top_shadow_warnings,
        profile_assumptions=dict(shadow_task.get("profile_assumptions") or {}),
        review_notes=_review_notes(
            top_static_tool=top_static_tool,
            top_shadow_tool=top_shadow_tool,
            top_static_rationale=top_static_rationale,
            top_shadow_rationale=top_shadow_rationale,
            top_shadow_warnings=top_shadow_warnings,
        ),
    )


def _recommended_action(handoff_gate: dict[str, Any]) -> str:
    status = str(handoff_gate.get("handoff_status") or "")
    if status == "auto_handoff_ready" and handoff_gate.get("auto_handoff_allowed") is True:
        return "promote_data_feature_ranking_after_standard_preflight"
    if status == "manual_review_required":
        return "keep_static_selector_until_hybrid_policy_reviewed"
    return "do_not_promote_data_feature_ranking_until_blockers_clear"


def build_selection_handoff_review(
    *,
    selection_report: dict[str, Any],
    shadow_ranking: dict[str, Any],
    handoff_gate: dict[str, Any],
    selection_report_source: str = "",
    shadow_ranking_source: str = "",
    handoff_gate_source: str = "",
) -> SelectionHandoffReview:
    """Build a pure review artifact for selection handoff decisions."""

    selection_by_id = _by_leaderboard_id(selection_report)
    changed_tasks = [
        _changed_task_review(
            selection_task=selection_by_id.get(str(task.get("leaderboard_id") or ""), {}),
            shadow_task=dict(task),
        )
        for task in shadow_ranking.get("tasks", []) or []
        if task.get("order_changed") is True
    ]
    source_paths = {
        key: value
        for key, value in {
            "selection_report": selection_report_source,
            "shadow_ranking": shadow_ranking_source,
            "handoff_gate": handoff_gate_source,
        }.items()
        if value
    }
    return SelectionHandoffReview(
        review_status=str(handoff_gate.get("handoff_status") or "unknown"),
        recommended_action=_recommended_action(handoff_gate),
        changed_tasks=changed_tasks,
        source_paths=source_paths,
    )
