import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

import pytest

from spatial_explorer.agent_runtime.selection_policy import (
    SELECTION_MODE_RETAINED_STATIC,
    build_selection_report,
    select_candidate_tools,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
HYBRID_POLICY_SPEC = Path(
    "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_policy_spec.v1.json"
)
SCRIPT = Path("scripts/build_agent_runtime_selection_report.py")


def _manifest_item(leaderboard_id: str) -> dict:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return next(
        item
        for item in data["leaderboards"]
        if item["leaderboard_id"] == leaderboard_id
    )


def test_selection_policy_ranks_sdd_dlpfc_candidates_from_dataset_hints():
    item = _manifest_item("sdd_dlpfc_12_slices_crossbenchmark")

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=4)

    assert [candidate.tool_id for candidate in candidates[:2]] == ["graphst", "banksy"]
    assert all(candidate.selector_score > 0 for candidate in candidates)
    assert all(candidate.selector_rationale for candidate in candidates)
    assert candidates[0].selection_source == "agent_runtime_selection_policy.v1"


def test_selection_policy_exposes_machine_checkable_capability_audit():
    item = _manifest_item("sdd_dlpfc_12_slices_crossbenchmark")

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=4)
    payload = candidates[0].to_dict()

    assert payload["selection_basis"] == "static_prior_with_capability_audit"
    assert payload["capability_audit"]["registry_tool_found"] is True
    assert payload["capability_audit"]["has_data_feature_match"] is True
    assert payload["capability_audit"]["registry_category"] == "spatial_domain_detection"
    assert payload["capability_audit"]["runner_available"] is True
    assert payload["capability_audit"]["data_feature_match_ready_for_ranking"] is True


def test_selection_policy_uses_runtime_overlay_for_svg_capability_audit():
    item = _manifest_item("svg_01_10x_visium_mouse_brain")

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=2)
    payload = candidates[0].to_dict()

    assert candidates[0].tool_id == "sparkx"
    assert payload["selection_basis"] == "static_prior_with_capability_audit"
    assert payload["capability_audit"]["registry_tool_found"] is True
    assert payload["capability_audit"]["registry_source"] == "runtime_overlay"
    assert payload["capability_audit"]["registry_category"] == "svg_detection"
    assert payload["capability_audit"]["has_data_feature_match"] is True
    assert payload["capability_audit"]["data_feature_match_ready_for_ranking"] is True
    assert "registry_tool_missing" not in payload["risks"]
    assert "data_feature_match_missing" not in payload["risks"]


def test_selection_policy_ranks_svg_visium_candidates_from_evidence_and_objective(monkeypatch):
    # Objective-keyed priors (metric -> tool) are LEAKAGE for the Tier-2 blind claim
    # and are disabled by default; this test validates that opt-in mechanism, so it
    # explicitly enables it. The dataset-name-independent ranking below holds either way.
    monkeypatch.setenv("SE_ALLOW_SELECTION_LEAKAGE", "1")
    item = _manifest_item("svg_01_10x_visium_mouse_brain")

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=4)

    assert [candidate.tool_id for candidate in candidates[:4]] == [
        "sparkx",
        "moran_i",
        "spanve",
        "nnsvg",
    ]
    assert any("auPRC" in reason or "Kendall" in reason for reason in candidates[0].selector_rationale)


def test_selection_policy_does_not_depend_on_paper_best_or_local_evidence_hints():
    item = _manifest_item("svg_01_10x_visium_mouse_brain")
    clean = {
        **item,
        "paper_best": [],
        "local_data_or_evidence": [],
        "agent_status": "",
    }
    poisoned = {
        **item,
        "paper_best": [
            {
                "metric": "not_a_real_selection_metric",
                "method": "nnSVG",
                "target_value": 999,
            }
        ],
        "local_data_or_evidence": [
            "outputs/postrun/metric_best_nnsvg_should_not_influence_selection.csv",
            "data/derived/svg_expansion_assets_20260604_full50_sparkx_moran",
        ],
        "agent_status": "already_run_metric_best_nnsvg",
    }

    clean_candidates = select_candidate_tools(
        clean,
        fresh_execution_status="planned",
        top_n=4,
    )
    poisoned_candidates = select_candidate_tools(
        poisoned,
        fresh_execution_status="planned",
        top_n=4,
    )

    assert [candidate.tool_id for candidate in poisoned_candidates] == [
        candidate.tool_id for candidate in clean_candidates
    ]
    assert [candidate.selector_score for candidate in poisoned_candidates] == [
        candidate.selector_score for candidate in clean_candidates
    ]
    assert not any(
        "prior_agent_evidence_available" in reason
        for candidate in poisoned_candidates
        for reason in candidate.selector_rationale
    )


def test_selection_policy_blocks_known_missing_resource_leaderboard():
    item = _manifest_item("deconv_merfish_figure3b")

    candidates = select_candidate_tools(item, fresh_execution_status="blocked", top_n=4)

    assert candidates == []


def test_selection_policy_uses_mosta_native_commot_runtime_without_affecting_dlpfc():
    dlpfc = _manifest_item("cci_dlpfc_s36b")
    mosta = _manifest_item("cci_mosta_s37b_detail")

    dlpfc_commot = next(
        candidate
        for candidate in select_candidate_tools(
            dlpfc,
            fresh_execution_status="planned",
            top_n=4,
        )
        if candidate.tool_id == "commot"
    )
    mosta_commot = next(
        candidate
        for candidate in select_candidate_tools(
            mosta,
            fresh_execution_status="planned",
            top_n=4,
        )
        if candidate.tool_id == "commot"
    )

    assert dlpfc_commot.runtime_tool_id == "commot"
    assert mosta_commot.runtime_tool_id == "commot_native_spatial_communication"


def test_selection_policy_builds_no_execution_report_for_all_leaderboards():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))

    report = build_selection_report(data["leaderboards"], top_n=4).to_dict()

    assert report["schema_version"] == "agent_runtime_selection_report.v1"
    assert report["selector_mode"] == SELECTION_MODE_RETAINED_STATIC
    assert report["task_count"] == all_leaderboard_count()
    assert report["executes_tools"] is False
    assert report["would_execute"] is False
    assert report["would_update_selection"] is False
    assert report["selection_rebuild_guard"]["guard_status"] == "retained_static_rebuild_allowed"
    assert report["selection_rebuild_guard"]["hybrid_policy_spec_status"] == "not_provided"
    assert report["status_counts"]["blocked"] == 1
    assert "needs_resource_review" not in report["status_counts"]
    assert report["status_counts"]["planned"] == 9
    by_id = {task["leaderboard_id"]: task for task in report["tasks"]}
    assert by_id["deconv_merfish_figure3b"]["candidate_tools"] == []
    assert by_id["cci_mosta_s37b_detail"]["fresh_execution_status"] == "planned"
    assert by_id["cci_mosta_s37b_detail"]["candidate_tools"]


def test_selection_report_records_inactive_hybrid_policy_spec_guard():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    policy_spec = json.loads(HYBRID_POLICY_SPEC.read_text(encoding="utf-8"))

    report = build_selection_report(
        data["leaderboards"],
        top_n=4,
        hybrid_policy_spec=policy_spec,
        hybrid_policy_spec_source="policy_spec.json",
    ).to_dict()

    guard = report["selection_rebuild_guard"]
    assert report["selector_mode"] == SELECTION_MODE_RETAINED_STATIC
    assert guard["guard_status"] == "retained_static_rebuild_allowed"
    assert guard["hybrid_policy_spec_status"] == "draft_not_active"
    assert guard["hybrid_activation_allowed"] is False
    assert guard["hybrid_selection_report_rebuild_allowed"] is False
    assert guard["static_selection_report_rebuild_allowed"] is True
    assert guard["source_path"] == "policy_spec.json"


def test_selection_report_blocks_hybrid_selector_when_policy_spec_is_inactive():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    policy_spec = json.loads(HYBRID_POLICY_SPEC.read_text(encoding="utf-8"))

    with pytest.raises(ValueError, match="Hybrid selector requested"):
        build_selection_report(
            data["leaderboards"],
            top_n=4,
            hybrid_policy_spec=policy_spec,
            requested_selector_mode="hybrid_policy",
        )


def test_selection_report_blocks_hybrid_selector_until_builder_exists_even_if_spec_ready():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    policy_spec = json.loads(HYBRID_POLICY_SPEC.read_text(encoding="utf-8"))
    policy_spec["spec_status"] = "active_policy_ready"
    policy_spec["activation_allowed"] = True
    policy_spec["selection_report_update_policy"] = {
        "requires_explicit_policy_update": True,
        "current_policy_update_explicit": True,
        "rebuild_selection_report_allowed": True,
    }

    with pytest.raises(ValueError, match="Hybrid selector requested"):
        build_selection_report(
            data["leaderboards"],
            top_n=4,
            hybrid_policy_spec=policy_spec,
            requested_selector_mode="hybrid_policy",
        )

    report = build_selection_report(
        data["leaderboards"],
        top_n=4,
        hybrid_policy_spec=policy_spec,
    ).to_dict()
    guard = report["selection_rebuild_guard"]
    assert guard["hybrid_policy_spec_allows_rebuild"] is True
    assert guard["hybrid_selection_report_builder_available"] is False
    assert guard["hybrid_selection_report_rebuild_allowed"] is False


def test_build_agent_runtime_selection_report_script_records_hybrid_policy_guard(tmp_path):
    out = tmp_path / "selection_report.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--manifest",
            str(MANIFEST),
            "--hybrid-policy-spec",
            str(HYBRID_POLICY_SPEC),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "selector_mode=retained_static_prior" in result.stdout
    assert payload["selection_rebuild_guard"]["hybrid_policy_spec_status"] == "draft_not_active"
    assert payload["selection_rebuild_guard"]["hybrid_selection_report_rebuild_allowed"] is False


def test_selection_policy_accepts_svg_alias_function_name():
    item = {
        **_manifest_item("svg_01_10x_visium_mouse_brain"),
        "function": "svg_detection",
    }

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=2)

    assert [candidate.tool_id for candidate in candidates] == ["sparkx", "moran_i"]


def test_selection_policy_supports_quality_control_candidates():
    item = {
        "leaderboard_id": "core8_pipeline::quality_control",
        "function": "quality_control",
        "paper_or_source": "core8_general_agent_pipeline",
        "target_filter": {"dataset_scope": "visium_unit"},
        "target_summary": {"metrics": {"doublet_rate": 1, "ambient_contamination": 1}},
        "paper_best": [{"metric": "doublet_rate"}, {"metric": "ambient_contamination"}],
        "agent_status": "core8_general_planning",
    }

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=4)

    assert [candidate.tool_id for candidate in candidates] == [
        "scrublet",
        "scdblfinder",
        "dropletutils",
        "soupx",
    ]
    assert candidates[0].expected_output_contract == "qc_metrics+clean_h5ad"


def test_selection_policy_supports_pathway_candidates():
    item = {
        "leaderboard_id": "core8_pipeline::pathway_enrichment",
        "function": "pathway_enrichment",
        "paper_or_source": "core8_general_agent_pipeline",
        "target_filter": {"dataset_scope": "visium_unit"},
        "target_summary": {"metrics": {"known_pathway_recovery": 1}},
        "paper_best": [{"metric": "known_pathway_recovery"}],
        "agent_status": "core8_general_planning",
    }

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=4)

    assert [candidate.tool_id for candidate in candidates] == [
        "gseapy",
        "decoupler",
        "clusterprofiler",
        "fgsea",
    ]
    assert candidates[0].expected_output_contract == (
        "pathway_enrichment_table+pathway_scores"
    )


def test_selection_policy_supports_grn_candidates():
    item = {
        "leaderboard_id": "core8_pipeline::gene_regulatory_network",
        "function": "gene_regulatory_network",
        "paper_or_source": "core8_general_agent_pipeline",
        "target_filter": {"dataset_scope": "visium_unit"},
        "target_summary": {"metrics": {"edge_recovery": 1, "motif_support": 1}},
        "paper_best": [{"metric": "edge_recovery"}, {"metric": "motif_support"}],
        "agent_status": "core8_general_planning",
    }

    candidates = select_candidate_tools(item, fresh_execution_status="planned", top_n=4)

    # pyscenic left the candidates on 2026-09-24 (it ran only the GRNBoost2 step); dictys / scenicplus too
    assert [candidate.tool_id for candidate in candidates] == [
        "arboreto_grnboost2",
        "genie3",
        "celloracle",
        "scripro",
    ]
    assert candidates[0].expected_output_contract == "grn_edge_table+module_summary"
