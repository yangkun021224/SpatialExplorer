"""No-execution shadow comparison for data-feature candidate ranking.

This module compares the current static-prior Agent runtime selection order
against a data-feature-driven order. It never updates the retained selection and
never executes or scores tool outputs.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.runtime_selection_capabilities import (
    runtime_selection_capability_card,
)
from spatial_explorer.agent_runtime.selection_policy import REGISTRY_TOOL_ID
from spatial_explorer.agent_runtime.taxonomy import (
    canonical_function,
    registry_category_for_function,
)
from spatial_explorer.data_io.platform_aliases import canonical_platform
from spatial_explorer.data_scout.data_profile import bin_scale, bin_sparsity
from spatial_explorer.tool_registry.tool_selector import ToolSelector


SELECTION_SHADOW_RANKING_SCHEMA_VERSION = (
    "agent_runtime_selection_shadow_ranking.v1"
)
SHADOW_RANKING_SOURCE = "shadow_data_feature_runtime_overlay"
COMPARISON_SCOPE = "current_selected_candidates_only"
SELECTION_ACTION = "compare_only_keep_current_selection"
_TOOLS_JSON_PATH = Path(__file__).resolve().parents[1] / "tool_registry" / "tools.json"


@dataclass(frozen=True)
class ShadowCandidate:
    tool_id: str
    current_rank: int
    shadow_rank: int
    shadow_score: float
    shadow_rationale: list[str] = field(default_factory=list)
    shadow_warnings: list[str] = field(default_factory=list)
    registry_tool_id: str = ""
    registry_source: str = ""
    category: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ShadowExcludedCandidate:
    tool_id: str
    current_rank: int
    registry_tool_id: str = ""
    registry_source: str = ""
    disqualify_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskShadowRanking:
    leaderboard_id: str
    function: str
    fresh_execution_status: str
    current_static_order: list[str]
    shadow_data_feature_order: list[str]
    order_changed: bool
    profile_assumptions: dict[str, Any]
    shadow_candidates: list[ShadowCandidate]
    shadow_excluded_candidates: list[ShadowExcludedCandidate] = field(
        default_factory=list
    )
    shadow_status: str = "compared"
    ranking_source: str = SHADOW_RANKING_SOURCE
    selection_action: str = SELECTION_ACTION
    would_update_selection: bool = False
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def __post_init__(self) -> None:
        if (
            self.executes_tools
            or self.would_execute
            or self.would_score
            or self.would_update_selection
        ):
            raise ValueError("TaskShadowRanking must remain compare-only")

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "fresh_execution_status": self.fresh_execution_status,
            "shadow_status": self.shadow_status,
            "ranking_source": self.ranking_source,
            "selection_action": self.selection_action,
            "current_static_order": list(self.current_static_order),
            "shadow_data_feature_order": list(self.shadow_data_feature_order),
            "order_changed": self.order_changed,
            "profile_assumptions": dict(self.profile_assumptions),
            "shadow_candidates": [
                candidate.to_dict() for candidate in self.shadow_candidates
            ],
            "shadow_excluded_candidates": [
                candidate.to_dict() for candidate in self.shadow_excluded_candidates
            ],
            "would_update_selection": self.would_update_selection,
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
        }


@dataclass(frozen=True)
class SelectionShadowRankingReport:
    tasks: list[TaskShadowRanking]
    source_paths: dict[str, str] = field(default_factory=dict)
    ranking_source: str = SHADOW_RANKING_SOURCE
    comparison_scope: str = COMPARISON_SCOPE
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
            raise ValueError("SelectionShadowRankingReport must remain compare-only")

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.shadow_status] = counts.get(task.shadow_status, 0) + 1
        return dict(sorted(counts.items()))

    def order_changed_count(self) -> int:
        return sum(1 for task in self.tasks if task.order_changed)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SELECTION_SHADOW_RANKING_SCHEMA_VERSION,
            "ranking_source": self.ranking_source,
            "comparison_scope": self.comparison_scope,
            "selection_action": SELECTION_ACTION,
            "task_count": len(self.tasks),
            "order_changed_count": self.order_changed_count(),
            "status_counts": self.status_counts(),
            "source_paths": dict(self.source_paths),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _text_blob(item: dict[str, Any]) -> str:
    parts = [
        str(item.get("leaderboard_id") or ""),
        str(item.get("function") or ""),
        str(item.get("paper_or_source") or ""),
        str(item.get("selection_reason") or ""),
        str(item.get("target_file") or ""),
        str(item.get("target_filter") or {}),
        str(item.get("target_summary") or {}),
    ]
    return " ".join(parts).lower()


def _target_filter_text(item: dict[str, Any]) -> str:
    return str(item.get("target_filter") or {}).lower()


def _infer_platform_from_text(text: str) -> tuple[str, str] | None:
    if "seqfish" in text:
        return "seqfish", "manifest_text"
    if "merfish" in text:
        return "merfish", "manifest_text"
    if "mosta" in text or "stereo-seq" in text or "stereo_seq" in text:
        return "stereo_seq", "manifest_text"
    if "visium" in text or "dlpfc" in text or "10x" in text:
        return "visium", "manifest_text"
    if "xenium" in text:
        return "xenium", "manifest_text"
    if "cosmx" in text:
        return "cosmx", "manifest_text"
    if "starmap" in text:
        return "starmap", "manifest_text"
    return None


def _infer_platform(item: dict[str, Any], text: str) -> tuple[str, str]:
    target_filter_match = _infer_platform_from_text(_target_filter_text(item))
    if target_filter_match is not None:
        platform, _source = target_filter_match
        return platform, "target_filter"
    text_match = _infer_platform_from_text(text)
    if text_match is not None:
        return text_match
    return "unknown", "not_in_manifest"


def _infer_topology_from_text(text: str) -> tuple[str, str] | None:
    if "dlpfc" in text or "layer" in text:
        return "layered", "manifest_text"
    if "mosta" in text or "stereo-seq" in text or "stereo_seq" in text:
        return "mixed", "manifest_text"
    if (
        "merfish" in text
        or "seqfish" in text
        or "xenium" in text
        or "cosmx" in text
        or "starmap" in text
    ):
        return "mixed", "manifest_text"
    return None


def _infer_topology(
    item: dict[str, Any],
    text: str,
    function_name: str,
    platform: str,
) -> tuple[str, str]:
    target_filter_match = _infer_topology_from_text(_target_filter_text(item))
    if target_filter_match is not None:
        topology, _source = target_filter_match
        return topology, "target_filter"
    text_match = _infer_topology_from_text(text)
    if text_match is not None:
        return text_match
    if function_name == "spatial_domain_detection" and platform == "visium":
        return "layered", "platform_prior"
    if platform in {"merfish", "seqfish", "xenium", "cosmx", "starmap"}:
        return "mixed", "platform_prior"
    if platform == "stereo_seq":
        return "mixed", "platform_prior"
    return "mixed", "default_conservative"


def _infer_n_obs(text: str, platform: str) -> tuple[int, str]:
    if "dlpfc" in text:
        return 4000, "per_slice_dlpfc_assumption"
    if platform == "visium":
        return 3000, "visium_typical_small_spot_array"
    if platform == "seqfish":
        return 10000, "seqfish_benchmark_scope"
    if platform == "merfish":
        return 20000, "merfish_benchmark_scope"
    if platform == "stereo_seq":
        return 20000, "stereo_seq_bounded_benchmark_scope"
    return 5000, "default_medium_profile"


def _infer_zero_ratio(platform: str) -> tuple[float, str]:
    if platform in {"merfish", "seqfish", "xenium", "cosmx", "starmap"}:
        return 0.96, "single_cell_resolution_high_sparsity_prior"
    if platform == "stereo_seq":
        return 0.95, "high_resolution_spatial_prior"
    return 0.9, "visium_or_default_medium_sparsity_prior"


def _function_requires_reference_profile(function_name: str) -> bool:
    return function_name in {"cell_type_annotation", "deconvolution"}


def profile_assumptions_for_leaderboard(item: dict[str, Any]) -> dict[str, Any]:
    """Build explicit conservative data-profile assumptions from manifest text."""

    function_name = canonical_function(str(item.get("function") or ""))
    text = _text_blob(item)
    platform, platform_source = _infer_platform(item, text)
    platform = canonical_platform(platform)
    topology, topology_source = _infer_topology(item, text, function_name, platform)
    n_obs, n_obs_source = _infer_n_obs(text, platform)
    zero_ratio, sparsity_source = _infer_zero_ratio(platform)
    return {
        "source": "manifest_text_conservative_assumption",
        "leaderboard_id": str(item.get("leaderboard_id") or ""),
        "function": function_name,
        "topology": topology,
        "topology_source": topology_source,
        "n_obs": n_obs,
        "n_obs_source": n_obs_source,
        "n_vars": 20000,
        "zero_ratio": zero_ratio,
        "sparsity_source": sparsity_source,
        "median_umi": 1000.0,
        "spatial_bbox_width": 100.0,
        "spatial_bbox_height": 100.0,
        "spot_density": 1.0,
        "platform_guess": platform,
        "platform_source": platform_source,
        "platform_confidence": "medium" if platform != "unknown" else "low",
        "morans_I_top20_mean": 0.1,
        "morans_I_top20_max": 0.2,
        "morans_I_top20_min": 0.0,
        "morans_I_top5_genes": {},
        "morans_computation_status": "not_computed_shadow_assumption",
        "has_he_image": False,
        "has_reference_scrna": _function_requires_reference_profile(function_name),
        "has_ground_truth": False,
        "ground_truth_col": None,
        "ground_truth_n_classes": None,
        "species_guess": "unknown",
        "species_confidence": "low",
        "scale_bin": bin_scale(n_obs),
        "sparsity_bin": bin_sparsity(zero_ratio),
        "dataset_name": str(item.get("leaderboard_id") or ""),
    }


def _load_registry_tools_by_id() -> dict[str, dict[str, Any]]:
    if not _TOOLS_JSON_PATH.exists():
        return {}
    data = json.loads(_TOOLS_JSON_PATH.read_text(encoding="utf-8"))
    return {
        str(tool.get("id") or "").strip().lower(): dict(tool)
        for tool in data.get("tools", []) or []
        if str(tool.get("id") or "").strip()
    }


def _tool_card_for_shadow(
    *,
    function_name: str,
    tool_id: str,
    registry_tools_by_id: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any] | None, str]:
    expected_category = registry_category_for_function(function_name)
    normalized_tool_id = str(tool_id or "").strip().lower()
    direct_card = registry_tools_by_id.get(normalized_tool_id)
    alias_tool_id = str(REGISTRY_TOOL_ID.get(normalized_tool_id, "") or "").strip().lower()
    alias_card = registry_tools_by_id.get(alias_tool_id) if alias_tool_id else None

    for source, card in (("tools_json", direct_card), ("tools_json_alias", alias_card)):
        if not card:
            continue
        if card.get("category") == expected_category and card.get("data_feature_match"):
            copied = deepcopy(card)
            copied["id"] = normalized_tool_id
            return copied, source

    overlay_card = runtime_selection_capability_card(function_name, normalized_tool_id)
    if overlay_card:
        return overlay_card, "runtime_overlay"
    return None, "missing"


def _rank_shadow_candidates(
    *,
    function_name: str,
    candidate_tools: list[dict[str, Any]],
    profile_assumptions: dict[str, Any],
    registry_tools_by_id: dict[str, dict[str, Any]],
) -> tuple[list[ShadowCandidate], list[ShadowExcludedCandidate]]:
    selector = ToolSelector()
    topology = str(profile_assumptions.get("topology") or "mixed")
    profile_dict = {
        key: value
        for key, value in profile_assumptions.items()
        if key != "topology"
    }
    scored_rows: list[
        tuple[float, float, int, int, str, dict[str, Any], str, list[str], list[str]]
    ] = []
    excluded: list[ShadowExcludedCandidate] = []
    for index, candidate in enumerate(candidate_tools):
        tool_id = str(candidate.get("tool_id") or "").strip().lower()
        current_rank = int(candidate.get("rank") or index + 1)
        card, source = _tool_card_for_shadow(
            function_name=function_name,
            tool_id=tool_id,
            registry_tools_by_id=registry_tools_by_id,
        )
        registry_tool_id = str((card or {}).get("id") or tool_id)
        if not card:
            excluded.append(
                ShadowExcludedCandidate(
                    tool_id=tool_id,
                    current_rank=current_rank,
                    registry_tool_id=registry_tool_id,
                    registry_source=source,
                    disqualify_reasons=["no registry or runtime overlay capability card"],
                )
            )
            continue
        passes, disqualify_reasons = selector._passes_hard_requirements(
            card,
            profile_dict,
        )
        if not passes:
            excluded.append(
                ShadowExcludedCandidate(
                    tool_id=tool_id,
                    current_rank=current_rank,
                    registry_tool_id=registry_tool_id,
                    registry_source=source,
                    disqualify_reasons=list(disqualify_reasons),
                )
            )
            continue
        score, rationale, warnings = selector._score_tool(card, profile_dict, topology)
        benchmark_tie_breaker = selector._tie_breaker_benchmark(card, topology=topology)
        confidence_tie_breaker = selector._tie_breaker_confidence_order(card)
        scored_rows.append(
            (
                float(score),
                float(benchmark_tie_breaker),
                int(confidence_tie_breaker),
                current_rank,
                tool_id,
                card,
                source,
                list(rationale),
                list(warnings),
            )
        )

    scored_rows.sort(
        key=lambda row: (
            -row[0],
            -row[1],
            row[2],
            row[3],
            row[4],
        )
    )
    shadow_candidates: list[ShadowCandidate] = []
    for shadow_rank, row in enumerate(scored_rows, start=1):
        (
            score,
            _benchmark_tie_breaker,
            _confidence_tie_breaker,
            current_rank,
            tool_id,
            card,
            source,
            rationale,
            warnings,
        ) = row
        if current_rank == shadow_rank:
            rationale = [*rationale, "current_static_rank_tie_breaker=unchanged"]
        shadow_candidates.append(
            ShadowCandidate(
                tool_id=tool_id,
                current_rank=current_rank,
                shadow_rank=shadow_rank,
                shadow_score=round(score, 4),
                shadow_rationale=rationale,
                shadow_warnings=warnings,
                registry_tool_id=str(card.get("id") or tool_id),
                registry_source=source,
                category=str(card.get("category") or ""),
            )
        )
    return shadow_candidates, excluded


def _manifest_by_leaderboard_id(
    leaderboard_manifest: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    return {
        str(item.get("leaderboard_id") or ""): dict(item)
        for item in leaderboard_manifest.get("leaderboards", []) or []
        if str(item.get("leaderboard_id") or "")
    }


def _task_shadow_ranking(
    *,
    selection_task: dict[str, Any],
    manifest_item: dict[str, Any],
    registry_tools_by_id: dict[str, dict[str, Any]],
) -> TaskShadowRanking:
    function_name = canonical_function(str(selection_task.get("function") or ""))
    candidate_tools = [
        dict(candidate)
        for candidate in selection_task.get("candidate_tools", []) or []
    ]
    current_order = [
        str(candidate.get("tool_id") or "").strip().lower()
        for candidate in candidate_tools
        if str(candidate.get("tool_id") or "").strip()
    ]
    profile = profile_assumptions_for_leaderboard(manifest_item or selection_task)
    if not candidate_tools:
        return TaskShadowRanking(
            leaderboard_id=str(selection_task.get("leaderboard_id") or ""),
            function=function_name,
            fresh_execution_status=str(
                selection_task.get("fresh_execution_status") or ""
            ),
            current_static_order=current_order,
            shadow_data_feature_order=[],
            order_changed=False,
            profile_assumptions=profile,
            shadow_candidates=[],
            shadow_status="no_selected_candidates",
        )

    shadow_candidates, excluded = _rank_shadow_candidates(
        function_name=function_name,
        candidate_tools=candidate_tools,
        profile_assumptions=profile,
        registry_tools_by_id=registry_tools_by_id,
    )
    shadow_order = [candidate.tool_id for candidate in shadow_candidates]
    shadow_status = "compared" if shadow_candidates else "no_data_feature_survivors"
    return TaskShadowRanking(
        leaderboard_id=str(selection_task.get("leaderboard_id") or ""),
        function=function_name,
        fresh_execution_status=str(selection_task.get("fresh_execution_status") or ""),
        current_static_order=current_order,
        shadow_data_feature_order=shadow_order,
        order_changed=shadow_order != current_order[: len(shadow_order)],
        profile_assumptions=profile,
        shadow_candidates=shadow_candidates,
        shadow_excluded_candidates=excluded,
        shadow_status=shadow_status,
    )


def build_selection_shadow_ranking_report(
    *,
    selection_report: dict[str, Any],
    leaderboard_manifest: dict[str, Any],
    selection_report_source: str = "",
    manifest_source: str = "",
) -> SelectionShadowRankingReport:
    """Build a compare-only data-feature ranking shadow report."""

    manifest_by_id = _manifest_by_leaderboard_id(leaderboard_manifest)
    registry_tools_by_id = _load_registry_tools_by_id()
    tasks = [
        _task_shadow_ranking(
            selection_task=dict(task),
            manifest_item=manifest_by_id.get(
                str(task.get("leaderboard_id") or ""),
                {},
            ),
            registry_tools_by_id=registry_tools_by_id,
        )
        for task in selection_report.get("tasks", []) or []
    ]
    source_paths = {
        key: value
        for key, value in {
            "selection_report": selection_report_source,
            "leaderboard_manifest": manifest_source,
        }.items()
        if value
    }
    return SelectionShadowRankingReport(tasks=tasks, source_paths=source_paths)
