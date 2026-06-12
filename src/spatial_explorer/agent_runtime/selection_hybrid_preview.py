"""No-execution hybrid selection preview.

This module previews a conservative rank-fusion policy over the retained static
selector and the data-feature shadow ranking. It does not replace the retained
selector and does not execute tools or score outputs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SELECTION_HYBRID_PREVIEW_SCHEMA_VERSION = "agent_runtime_selection_hybrid_preview.v1"
DEFAULT_STATIC_RANK_WEIGHT = 0.6
DEFAULT_DATA_FEATURE_RANK_WEIGHT = 0.4


@dataclass(frozen=True)
class HybridPreviewCandidate:
    tool_id: str
    static_rank: int
    data_feature_rank: int
    hybrid_rank: int
    hybrid_score: float
    selector_score: float = 0.0
    shadow_score: float = 0.0
    data_feature_signal: str = "rank_aligned"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HybridPreviewTask:
    leaderboard_id: str
    function: str
    preview_status: str
    current_static_order: list[str]
    data_feature_order: list[str]
    hybrid_preview_order: list[str]
    hybrid_order_changed: bool
    data_feature_top_disagrees: bool
    top_static_tool: str = ""
    top_data_feature_tool: str = ""
    top_hybrid_tool: str = ""
    preview_decision: str = "retain_static_order"
    hybrid_candidates: list[HybridPreviewCandidate] = field(default_factory=list)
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
            raise ValueError("HybridPreviewTask must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "preview_status": self.preview_status,
            "current_static_order": list(self.current_static_order),
            "data_feature_order": list(self.data_feature_order),
            "hybrid_preview_order": list(self.hybrid_preview_order),
            "hybrid_order_changed": self.hybrid_order_changed,
            "data_feature_top_disagrees": self.data_feature_top_disagrees,
            "top_static_tool": self.top_static_tool,
            "top_data_feature_tool": self.top_data_feature_tool,
            "top_hybrid_tool": self.top_hybrid_tool,
            "preview_decision": self.preview_decision,
            "hybrid_candidates": [
                candidate.to_dict() for candidate in self.hybrid_candidates
            ],
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
        }


@dataclass(frozen=True)
class SelectionHybridPreview:
    tasks: list[HybridPreviewTask]
    source_paths: dict[str, str] = field(default_factory=dict)
    static_rank_weight: float = DEFAULT_STATIC_RANK_WEIGHT
    data_feature_rank_weight: float = DEFAULT_DATA_FEATURE_RANK_WEIGHT
    preview_status: str = "preview_only_keep_retained_static_selector"
    recommended_action: str = "retain_static_selector_and_design_hybrid_policy"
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
            raise ValueError("SelectionHybridPreview must remain non-executable")

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.preview_status] = counts.get(task.preview_status, 0) + 1
        return dict(sorted(counts.items()))

    def hybrid_order_changed_count(self) -> int:
        return sum(1 for task in self.tasks if task.hybrid_order_changed)

    def data_feature_top_disagreement_count(self) -> int:
        return sum(1 for task in self.tasks if task.data_feature_top_disagrees)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SELECTION_HYBRID_PREVIEW_SCHEMA_VERSION,
            "preview_status": self.preview_status,
            "recommended_action": self.recommended_action,
            "task_count": len(self.tasks),
            "status_counts": self.status_counts(),
            "hybrid_order_changed_count": self.hybrid_order_changed_count(),
            "data_feature_top_disagreement_count": (
                self.data_feature_top_disagreement_count()
            ),
            "rank_fusion_weights": {
                "static_rank": self.static_rank_weight,
                "data_feature_rank": self.data_feature_rank_weight,
            },
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "tasks": [task.to_dict() for task in self.tasks],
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


def _float_value(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return 0.0


def _rank_map(order: list[str]) -> dict[str, int]:
    return {tool_id: index for index, tool_id in enumerate(order, start=1)}


def _data_feature_signal(static_rank: int, data_feature_rank: int) -> str:
    if data_feature_rank < static_rank:
        return "promoted_by_data_feature_rank"
    if data_feature_rank > static_rank:
        return "demoted_by_data_feature_rank"
    return "rank_aligned"


def _hybrid_task(
    *,
    selection_task: dict[str, Any],
    shadow_task: dict[str, Any],
    static_weight: float,
    data_feature_weight: float,
) -> HybridPreviewTask:
    leaderboard_id = str(shadow_task.get("leaderboard_id") or "")
    function = str(shadow_task.get("function") or selection_task.get("function") or "")
    static_order = [
        str(tool_id) for tool_id in shadow_task.get("current_static_order", []) or []
    ]
    data_feature_order = [
        str(tool_id)
        for tool_id in shadow_task.get("shadow_data_feature_order", []) or []
    ]
    if not static_order:
        return HybridPreviewTask(
            leaderboard_id=leaderboard_id,
            function=function,
            preview_status="no_selected_candidates",
            current_static_order=[],
            data_feature_order=[],
            hybrid_preview_order=[],
            hybrid_order_changed=False,
            data_feature_top_disagrees=False,
            preview_decision="no_selected_candidates",
            hybrid_candidates=[],
        )

    static_ranks = _rank_map(static_order)
    data_feature_ranks = _rank_map(data_feature_order or static_order)
    static_candidates = _candidate_by_tool_id(selection_task)
    shadow_candidates = _shadow_candidate_by_tool_id(shadow_task)
    fallback_rank = len(static_order) + 1
    rows: list[tuple[float, int, int, str, HybridPreviewCandidate]] = []
    for tool_id in static_order:
        static_rank = static_ranks[tool_id]
        data_feature_rank = data_feature_ranks.get(tool_id, fallback_rank)
        hybrid_score = (
            static_weight * static_rank + data_feature_weight * data_feature_rank
        )
        candidate = HybridPreviewCandidate(
            tool_id=tool_id,
            static_rank=static_rank,
            data_feature_rank=data_feature_rank,
            hybrid_rank=0,
            hybrid_score=round(hybrid_score, 4),
            selector_score=_float_value(
                static_candidates.get(tool_id, {}).get("selector_score")
            ),
            shadow_score=_float_value(
                shadow_candidates.get(tool_id, {}).get("shadow_score")
            ),
            data_feature_signal=_data_feature_signal(static_rank, data_feature_rank),
        )
        rows.append((hybrid_score, static_rank, data_feature_rank, tool_id, candidate))

    rows.sort(key=lambda row: (row[0], row[1], row[2], row[3]))
    hybrid_candidates: list[HybridPreviewCandidate] = []
    for rank, row in enumerate(rows, start=1):
        candidate = row[4]
        hybrid_candidates.append(
            HybridPreviewCandidate(
                tool_id=candidate.tool_id,
                static_rank=candidate.static_rank,
                data_feature_rank=candidate.data_feature_rank,
                hybrid_rank=rank,
                hybrid_score=candidate.hybrid_score,
                selector_score=candidate.selector_score,
                shadow_score=candidate.shadow_score,
                data_feature_signal=candidate.data_feature_signal,
            )
        )

    hybrid_order = [candidate.tool_id for candidate in hybrid_candidates]
    top_static = static_order[0] if static_order else ""
    top_data_feature = data_feature_order[0] if data_feature_order else ""
    top_hybrid = hybrid_order[0] if hybrid_order else ""
    data_feature_top_disagrees = bool(
        top_static and top_data_feature and top_static != top_data_feature
    )
    hybrid_order_changed = hybrid_order != static_order
    if hybrid_order_changed:
        decision = "manual_review_required_before_hybrid_promotion"
    elif data_feature_top_disagrees:
        decision = "retain_static_order_review_data_feature_signal"
    else:
        decision = "retain_static_order"
    return HybridPreviewTask(
        leaderboard_id=leaderboard_id,
        function=function,
        preview_status="previewed",
        current_static_order=static_order,
        data_feature_order=data_feature_order,
        hybrid_preview_order=hybrid_order,
        hybrid_order_changed=hybrid_order_changed,
        data_feature_top_disagrees=data_feature_top_disagrees,
        top_static_tool=top_static,
        top_data_feature_tool=top_data_feature,
        top_hybrid_tool=top_hybrid,
        preview_decision=decision,
        hybrid_candidates=hybrid_candidates,
    )


def build_selection_hybrid_preview(
    *,
    selection_report: dict[str, Any],
    shadow_ranking: dict[str, Any],
    handoff_review: dict[str, Any],
    selection_report_source: str = "",
    shadow_ranking_source: str = "",
    handoff_review_source: str = "",
    static_rank_weight: float = DEFAULT_STATIC_RANK_WEIGHT,
    data_feature_rank_weight: float = DEFAULT_DATA_FEATURE_RANK_WEIGHT,
) -> SelectionHybridPreview:
    """Preview a conservative rank-fusion selector without changing selection."""

    selection_by_id = _by_leaderboard_id(selection_report)
    tasks = [
        _hybrid_task(
            selection_task=selection_by_id.get(str(task.get("leaderboard_id") or ""), {}),
            shadow_task=dict(task),
            static_weight=static_rank_weight,
            data_feature_weight=data_feature_rank_weight,
        )
        for task in shadow_ranking.get("tasks", []) or []
    ]
    source_paths = {
        key: value
        for key, value in {
            "selection_report": selection_report_source,
            "shadow_ranking": shadow_ranking_source,
            "handoff_review": handoff_review_source,
        }.items()
        if value
    }
    recommended_action = "retain_static_selector_and_design_hybrid_policy"
    if (
        handoff_review.get("review_status") == "auto_handoff_ready"
        and not any(task.hybrid_order_changed for task in tasks)
    ):
        recommended_action = "hybrid_preview_ready_for_policy_review"
    return SelectionHybridPreview(
        tasks=tasks,
        source_paths=source_paths,
        static_rank_weight=static_rank_weight,
        data_feature_rank_weight=data_feature_rank_weight,
        recommended_action=recommended_action,
    )
