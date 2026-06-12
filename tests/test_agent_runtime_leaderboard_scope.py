from spatial_explorer.agent_runtime.leaderboard_scope import (
    ACTIVE_LEADERBOARD_IDS,
    ALL_LEADERBOARD_IDS,
    EXCLUDED_LEADERBOARD_IDS,
    EXCLUDED_LEADERBOARD_REASONS,
    active_leaderboard_count,
    all_leaderboard_count,
    is_active_leaderboard,
)
import json
from pathlib import Path


def test_leaderboard_scope_defines_active_9_and_historical_10():
    assert len(ACTIVE_LEADERBOARD_IDS) == 9
    assert len(ALL_LEADERBOARD_IDS) == 10
    assert active_leaderboard_count() == 9
    assert all_leaderboard_count() == 10
    assert EXCLUDED_LEADERBOARD_IDS == ("deconv_merfish_figure3b",)
    assert EXCLUDED_LEADERBOARD_REASONS == {
        "deconv_merfish_figure3b": "excluded_by_user_due_to_unverified_ground_truth"
    }
    assert is_active_leaderboard("deconv_merfish_figure3b") is False
    assert is_active_leaderboard("deconv_seqfish_figure3a") is True


def test_leaderboard_scope_matches_current_manifest_ids():
    manifest = json.loads(
        Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json").read_text(
            encoding="utf-8"
        )
    )
    manifest_ids = {
        str(item["leaderboard_id"])
        for item in manifest.get("leaderboards") or []
    }

    assert set(ALL_LEADERBOARD_IDS) == manifest_ids


def test_leaderboard_scope_is_exported_from_agent_runtime_package():
    from spatial_explorer.agent_runtime import ACTIVE_LEADERBOARD_IDS as exported_active
    from spatial_explorer.agent_runtime import ALL_LEADERBOARD_IDS as exported_all

    assert exported_active == ACTIVE_LEADERBOARD_IDS
    assert exported_all == ALL_LEADERBOARD_IDS
