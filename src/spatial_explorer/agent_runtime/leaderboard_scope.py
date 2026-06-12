"""Central active/historical leaderboard scope definitions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LeaderboardScope:
    leaderboard_id: str
    function: str
    status: str
    reason: str = ""


LEADERBOARD_SCOPES: tuple[LeaderboardScope, ...] = (
    LeaderboardScope("sdd_dlpfc_12_slices_crossbenchmark", "spatial_domain_detection", "active"),
    LeaderboardScope("sdd_istbench_dlpfc_block_f", "spatial_domain_detection", "active"),
    LeaderboardScope("svg_01_10x_visium_mouse_brain", "spatial_variable_genes", "active"),
    LeaderboardScope("svg_02_10x_visium_human_heart_mi", "spatial_variable_genes", "active"),
    LeaderboardScope("celltype_merfish_hypothalamic", "cell_type_annotation", "active"),
    LeaderboardScope("celltype_merfish_retina", "cell_type_annotation", "active"),
    LeaderboardScope("deconv_seqfish_figure3a", "deconvolution", "active"),
    LeaderboardScope("cci_dlpfc_s36b", "cell_communication", "active"),
    LeaderboardScope("cci_mosta_s37b_detail", "cell_communication", "active"),
    LeaderboardScope(
        "deconv_merfish_figure3b",
        "deconvolution",
        "excluded",
        "excluded_by_user_due_to_unverified_ground_truth",
    ),
)

ACTIVE_LEADERBOARD_IDS = tuple(
    scope.leaderboard_id
    for scope in LEADERBOARD_SCOPES
    if scope.status == "active"
)
EXCLUDED_LEADERBOARD_IDS = tuple(
    scope.leaderboard_id
    for scope in LEADERBOARD_SCOPES
    if scope.status == "excluded"
)
EXCLUDED_LEADERBOARD_REASONS = {
    scope.leaderboard_id: scope.reason
    for scope in LEADERBOARD_SCOPES
    if scope.status == "excluded"
}
ALL_LEADERBOARD_IDS = tuple(scope.leaderboard_id for scope in LEADERBOARD_SCOPES)


def is_active_leaderboard(leaderboard_id: str) -> bool:
    return leaderboard_id in ACTIVE_LEADERBOARD_IDS


def active_leaderboard_count() -> int:
    return len(ACTIVE_LEADERBOARD_IDS)


def all_leaderboard_count() -> int:
    return len(ALL_LEADERBOARD_IDS)
