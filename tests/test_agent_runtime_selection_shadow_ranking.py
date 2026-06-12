import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.selection_policy import build_selection_report
from spatial_explorer.agent_runtime.selection_shadow_ranking import (
    SELECTION_SHADOW_RANKING_SCHEMA_VERSION,
    build_selection_shadow_ranking_report,
    profile_assumptions_for_leaderboard,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
SCRIPT = Path("scripts/build_agent_runtime_selection_shadow_ranking.py")


def _manifest_payload() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _selection_payload() -> dict:
    manifest = _manifest_payload()
    return build_selection_report(manifest["leaderboards"], top_n=4).to_dict()


def test_selection_shadow_ranking_compares_without_changing_selection():
    manifest = _manifest_payload()
    selection = _selection_payload()

    payload = build_selection_shadow_ranking_report(
        selection_report=selection,
        leaderboard_manifest=manifest,
        selection_report_source="selection.json",
        manifest_source="manifest.json",
    ).to_dict()

    assert payload["schema_version"] == SELECTION_SHADOW_RANKING_SCHEMA_VERSION
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_update_selection"] is False
    assert payload["comparison_scope"] == "current_selected_candidates_only"
    assert payload["ranking_source"] == "shadow_data_feature_runtime_overlay"
    assert payload["source_paths"] == {
        "selection_report": "selection.json",
        "leaderboard_manifest": "manifest.json",
    }

    selection_by_id = {
        task["leaderboard_id"]: task for task in selection["tasks"]
    }
    shadow_by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    for leaderboard_id, task in shadow_by_id.items():
        assert task["current_static_order"] == [
            candidate["tool_id"]
            for candidate in selection_by_id[leaderboard_id].get("candidate_tools", [])
        ]
        assert task["selection_action"] == "compare_only_keep_current_selection"
        assert task["would_update_selection"] is False


def test_selection_shadow_ranking_exposes_data_feature_reorder_for_sdd():
    manifest = _manifest_payload()
    payload = build_selection_shadow_ranking_report(
        selection_report=_selection_payload(),
        leaderboard_manifest=manifest,
    ).to_dict()

    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    sdd = by_id["sdd_dlpfc_12_slices_crossbenchmark"]

    assert sdd["profile_assumptions"]["platform_guess"] == "visium"
    assert sdd["profile_assumptions"]["topology"] == "layered"
    assert sdd["current_static_order"] == ["graphst", "banksy", "stagate", "spagcn"]
    assert sdd["shadow_data_feature_order"] == [
        "stagate",
        "banksy",
        "graphst",
        "spagcn",
    ]
    assert sdd["order_changed"] is True
    assert sdd["shadow_candidates"][0]["tool_id"] == "stagate"
    assert any(
        "topology=layered" in reason
        for reason in sdd["shadow_candidates"][0]["shadow_rationale"]
    )


def test_selection_shadow_ranking_uses_runtime_overlay_for_non_sdd_candidates():
    manifest = _manifest_payload()
    payload = build_selection_shadow_ranking_report(
        selection_report=_selection_payload(),
        leaderboard_manifest=manifest,
    ).to_dict()

    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    svg = by_id["svg_01_10x_visium_mouse_brain"]
    assert svg["profile_assumptions"]["platform_guess"] == "visium"
    assert svg["shadow_data_feature_order"] == svg["current_static_order"]
    assert {
        candidate["registry_source"] for candidate in svg["shadow_candidates"]
    } == {"runtime_overlay"}

    celltype = by_id["celltype_merfish_hypothalamic"]
    assert celltype["profile_assumptions"]["platform_guess"] == "merfish"
    assert celltype["profile_assumptions"]["has_reference_scrna"] is True
    assert {
        candidate["registry_source"] for candidate in celltype["shadow_candidates"]
    } == {"runtime_overlay"}


def test_selection_shadow_ranking_does_not_depend_on_paper_or_prior_run_hints():
    clean = {
        "leaderboard_id": "synthetic_svg_clean",
        "function": "spatial_variable_genes",
        "paper_or_source": "Synthetic no-leak source",
        "selection_reason": "Visium SVG benchmark",
        "target_file": "targets/synthetic_svg.csv",
        "target_filter": {"dataset_id": "synthetic_visium_mouse_brain"},
        "target_summary": {
            "metrics": {"Kendall": 1, "auPRC": 1},
        },
        "paper_best": [],
        "local_data_or_evidence": [],
        "agent_status": "",
    }
    poisoned = {
        **clean,
        "paper_best": [
            {
                "metric": "F1",
                "method": "SpaCCI",
                "target_value": 1.0,
                "dataset_hint": "MERFISH Stereo-seq DLPFC layered",
            }
        ],
        "local_data_or_evidence": [
            "outputs/old_runs/metric_best_spacci_on_merfish_stereo_seq_dlpfc.csv",
            "data/derived/data4DestVI/seqFISH+/spatialdwls_oracle_hint.csv",
        ],
        "agent_status": "already_run_metric_best_spacci_merfish_dlpfc",
    }
    selection_report = {
        "tasks": [
            {
                "leaderboard_id": clean["leaderboard_id"],
                "function": clean["function"],
                "fresh_execution_status": "planned",
                "candidate_tools": [
                    {"tool_id": "sparkx", "rank": 1},
                    {"tool_id": "moran_i", "rank": 2},
                    {"tool_id": "spanve", "rank": 3},
                    {"tool_id": "nnsvg", "rank": 4},
                ],
            }
        ]
    }
    clean_manifest = {"leaderboards": [clean]}
    poisoned_manifest = {"leaderboards": [poisoned]}

    clean_profile = profile_assumptions_for_leaderboard(clean)
    poisoned_profile = profile_assumptions_for_leaderboard(poisoned)
    clean_task = build_selection_shadow_ranking_report(
        selection_report=selection_report,
        leaderboard_manifest=clean_manifest,
    ).to_dict()["tasks"][0]
    poisoned_task = build_selection_shadow_ranking_report(
        selection_report=selection_report,
        leaderboard_manifest=poisoned_manifest,
    ).to_dict()["tasks"][0]

    assert poisoned_profile == clean_profile
    assert poisoned_task["profile_assumptions"] == clean_task["profile_assumptions"]
    assert poisoned_task["shadow_data_feature_order"] == clean_task["shadow_data_feature_order"]
    assert [
        candidate["shadow_score"] for candidate in poisoned_task["shadow_candidates"]
    ] == [candidate["shadow_score"] for candidate in clean_task["shadow_candidates"]]


def test_selection_shadow_ranking_prefers_target_filter_for_platform():
    manifest = _manifest_payload()
    payload = build_selection_shadow_ranking_report(
        selection_report=_selection_payload(),
        leaderboard_manifest=manifest,
    ).to_dict()

    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    cci_dlpfc = by_id["cci_dlpfc_s36b"]
    assert cci_dlpfc["profile_assumptions"]["platform_guess"] == "visium"
    assert cci_dlpfc["profile_assumptions"]["platform_source"] == "target_filter"
    assert cci_dlpfc["profile_assumptions"]["topology"] == "layered"
    assert cci_dlpfc["profile_assumptions"]["topology_source"] == "target_filter"

    cci_mosta = by_id["cci_mosta_s37b_detail"]
    assert cci_mosta["profile_assumptions"]["platform_guess"] == "stereo_seq"
    assert cci_mosta["profile_assumptions"]["platform_source"] == "target_filter"
    assert cci_mosta["profile_assumptions"]["topology"] == "mixed"
    assert cci_mosta["profile_assumptions"]["topology_source"] == "target_filter"


def test_selection_shadow_ranking_keeps_blocked_task_empty():
    manifest = _manifest_payload()
    payload = build_selection_shadow_ranking_report(
        selection_report=_selection_payload(),
        leaderboard_manifest=manifest,
    ).to_dict()

    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    blocked = by_id["deconv_merfish_figure3b"]

    assert blocked["shadow_status"] == "no_selected_candidates"
    assert blocked["current_static_order"] == []
    assert blocked["shadow_data_feature_order"] == []
    assert blocked["order_changed"] is False
    assert blocked["shadow_candidates"] == []


def test_build_agent_runtime_selection_shadow_ranking_script(tmp_path):
    manifest = tmp_path / "leaderboard10_manifest.v1.json"
    selection = tmp_path / "agent_runtime_selection_report.v1.json"
    out = tmp_path / "agent_runtime_selection_shadow_ranking.v1.json"
    manifest.write_text(
        json.dumps(_manifest_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    selection.write_text(
        json.dumps(_selection_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--selection-report",
            str(selection),
            "--manifest",
            str(manifest),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "wrote" in result.stdout
    assert "would_update_selection=False" in result.stdout
    assert payload["schema_version"] == SELECTION_SHADOW_RANKING_SCHEMA_VERSION
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
