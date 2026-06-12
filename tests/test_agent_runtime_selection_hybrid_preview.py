import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.selection_hybrid_preview import (
    SELECTION_HYBRID_PREVIEW_SCHEMA_VERSION,
    build_selection_hybrid_preview,
)


ROOT = Path("docs/leaderboard10_20260609")
SELECTION = ROOT / "agent_runtime_selection_report.v1.json"
SHADOW = ROOT / "agent_runtime_selection_shadow_ranking.v1.json"
REVIEW = ROOT / "agent_runtime_selection_handoff_review.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_selection_hybrid_preview.py")


def _selection_payload() -> dict:
    return json.loads(SELECTION.read_text(encoding="utf-8"))


def _shadow_payload() -> dict:
    return json.loads(SHADOW.read_text(encoding="utf-8"))


def _review_payload() -> dict:
    return json.loads(REVIEW.read_text(encoding="utf-8"))


def test_selection_hybrid_preview_is_compare_only_and_conservative():
    payload = build_selection_hybrid_preview(
        selection_report=_selection_payload(),
        shadow_ranking=_shadow_payload(),
        handoff_review=_review_payload(),
        selection_report_source="selection.json",
        shadow_ranking_source="shadow.json",
        handoff_review_source="review.json",
    ).to_dict()

    assert payload["schema_version"] == SELECTION_HYBRID_PREVIEW_SCHEMA_VERSION
    assert payload["preview_status"] == "preview_only_keep_retained_static_selector"
    assert payload["recommended_action"] == "retain_static_selector_and_design_hybrid_policy"
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["hybrid_order_changed_count"] == 0
    assert payload["data_feature_top_disagreement_count"] == 2
    assert payload["status_counts"] == {"no_selected_candidates": 1, "previewed": 9}
    assert payload["rank_fusion_weights"] == {"static_rank": 0.6, "data_feature_rank": 0.4}
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_update_selection"] is False
    assert payload["source_paths"] == {
        "selection_report": "selection.json",
        "shadow_ranking": "shadow.json",
        "handoff_review": "review.json",
    }


def test_selection_hybrid_preview_keeps_sdd_static_top_but_records_shadow_signal():
    payload = build_selection_hybrid_preview(
        selection_report=_selection_payload(),
        shadow_ranking=_shadow_payload(),
        handoff_review=_review_payload(),
    ).to_dict()

    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    for leaderboard_id in (
        "sdd_dlpfc_12_slices_crossbenchmark",
        "sdd_istbench_dlpfc_block_f",
    ):
        task = by_id[leaderboard_id]
        assert task["preview_status"] == "previewed"
        assert task["current_static_order"] == ["graphst", "banksy", "stagate", "spagcn"]
        assert task["data_feature_order"] == ["stagate", "banksy", "graphst", "spagcn"]
        assert task["hybrid_preview_order"] == ["graphst", "banksy", "stagate", "spagcn"]
        assert task["hybrid_order_changed"] is False
        assert task["data_feature_top_disagrees"] is True
        assert task["top_static_tool"] == "graphst"
        assert task["top_data_feature_tool"] == "stagate"
        assert task["top_hybrid_tool"] == "graphst"
        assert task["preview_decision"] == "retain_static_order_review_data_feature_signal"

        by_tool = {candidate["tool_id"]: candidate for candidate in task["hybrid_candidates"]}
        assert by_tool["graphst"]["hybrid_rank"] == 1
        assert by_tool["stagate"]["hybrid_rank"] == 3
        assert by_tool["stagate"]["data_feature_rank"] == 1
        assert by_tool["stagate"]["data_feature_signal"] == "promoted_by_data_feature_rank"


def test_selection_hybrid_preview_keeps_blocked_task_empty():
    payload = build_selection_hybrid_preview(
        selection_report=_selection_payload(),
        shadow_ranking=_shadow_payload(),
        handoff_review=_review_payload(),
    ).to_dict()

    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    blocked = by_id["deconv_merfish_figure3b"]
    assert blocked["preview_status"] == "no_selected_candidates"
    assert blocked["current_static_order"] == []
    assert blocked["data_feature_order"] == []
    assert blocked["hybrid_preview_order"] == []
    assert blocked["hybrid_candidates"] == []


def test_build_agent_runtime_selection_hybrid_preview_script(tmp_path):
    selection = tmp_path / "selection.json"
    shadow = tmp_path / "shadow.json"
    review = tmp_path / "review.json"
    out = tmp_path / "hybrid_preview.json"
    selection.write_text(
        json.dumps(_selection_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    shadow.write_text(
        json.dumps(_shadow_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    review.write_text(
        json.dumps(_review_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--selection-report",
            str(selection),
            "--shadow-ranking",
            str(shadow),
            "--handoff-review",
            str(review),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=preview_only_keep_retained_static_selector" in result.stdout
    assert "hybrid_order_changed=0" in result.stdout
    assert payload["schema_version"] == SELECTION_HYBRID_PREVIEW_SCHEMA_VERSION
    assert payload["data_feature_top_disagreement_count"] == 2
