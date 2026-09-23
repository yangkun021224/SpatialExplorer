import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.leaderboard10_integrity_audit import (
    LEADERBOARD10_INTEGRITY_AUDIT_SCHEMA_VERSION,
    build_leaderboard10_integrity_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
MANIFEST = ROOT / "leaderboard10_manifest.v1.json"
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_leaderboard10_integrity_audit.py")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_leaderboard10_integrity_audit_uses_strict_not_yet_run_scope():
    payload = build_leaderboard10_integrity_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )

    assert payload["schema_version"] == LEADERBOARD10_INTEGRITY_AUDIT_SCHEMA_VERSION
    assert payload["formal_run_completed_count"] == 0
    assert payload["leaderboard_count"] == all_leaderboard_count()
    assert payload["paper_target_verified_count"] == all_leaderboard_count()
    assert payload["planned_leaderboard_count"] == 9
    assert payload["blocked_leaderboard_count"] == 1
    assert payload["overall_status"] == "blocked_merfish_missing_truth"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False


def test_leaderboard10_integrity_audit_detects_deconv_merfish_gap_after_zip_unpack():
    payload = build_leaderboard10_integrity_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
        deconvolution_zip_audit_root=Path("data/derived/_audits/deconvolution_zip_audit_20260610"),
    )
    by_id = {item["leaderboard_id"]: item for item in payload["leaderboards"]}

    merfish = by_id["deconv_merfish_figure3b"]
    assert merfish["resource_status"] == "blocked_missing_truth"
    assert merfish["formal_run_status"] == "not_run"
    assert merfish["truth_status"] == "missing"
    assert merfish["deconvolution_zip_audit"]["sim_merfish_rds_found"] is False
    assert merfish["deconvolution_zip_audit"]["gt_spot_topics_file_found"] is False
    assert merfish["stdeconv_benchmark_main_zip_audit"]["has_sim_merfish_20_rds"] is False
    assert merfish["stdeconv_benchmark_main_zip_audit"]["has_gt_spot_topics_file"] is False
    assert (
        merfish["stdeconv_benchmark_main_zip_audit"]["seqfish_10000_result_csv_count"]
        == 16
    )
    assert "simMERFISH_20.RDS" in "; ".join(merfish["blockers"])
    assert "gtSpotTopics" in "; ".join(merfish["blockers"])
    supplement = merfish["deconvolution_supplement_audit"]
    assert supplement["status"] == "raw_single_cell_available_reconstruction_required"
    assert supplement["dryad_row_count"] == 1027848
    assert supplement["bin_100_spot_count"] == 17338
    assert supplement["ready_for_paper_exact_scoring"] is False


def test_leaderboard10_integrity_audit_separates_target_data_and_truth_statuses():
    payload = build_leaderboard10_integrity_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )
    by_id = {item["leaderboard_id"]: item for item in payload["leaderboards"]}

    seqfish = by_id["deconv_seqfish_figure3a"]
    assert seqfish["paper_target_status"] == "verified"
    assert seqfish["runner_input_status"] == "resolved"
    assert seqfish["truth_status"] == "supplemental_not_paper_exact"
    assert seqfish["formal_run_status"] == "not_run"

    mosta = by_id["cci_mosta_s37b_detail"]
    assert mosta["paper_target_status"] == "verified"
    assert mosta["runner_input_status"] == "resolved"
    assert mosta["truth_status"] == "dispatch_ready"
    assert mosta["formal_run_status"] == "not_run"

    svg = by_id["svg_01_10x_visium_mouse_brain"]
    assert svg["paper_target_status"] == "verified"
    assert svg["runner_input_status"] == "resolved"
    assert svg["truth_status"] == "dispatch_ready"
    assert svg["formal_run_status"] == "not_run"


def test_leaderboard10_integrity_audit_does_not_treat_subjob_strategy_as_file_path():
    payload = build_leaderboard10_integrity_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )
    by_id = {item["leaderboard_id"]: item for item in payload["leaderboards"]}

    for leaderboard_id in [
        "sdd_dlpfc_12_slices_crossbenchmark",
        "sdd_istbench_dlpfc_block_f",
        "cci_dlpfc_s36b",
    ]:
        row = by_id[leaderboard_id]
        assert row["runner_input_status"] == "resolved"
        assert row["runner_input_details"] == []
        assert row["resource_status"] == "resource_mapping_verified"


def test_leaderboard10_integrity_audit_exposes_paper_source_cautions_separately():
    payload = build_leaderboard10_integrity_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )
    by_id = {item["leaderboard_id"]: item for item in payload["leaderboards"]}

    svg = by_id["svg_01_10x_visium_mouse_brain"]
    assert svg["paper_source_status"] == "source_verified"
    assert svg["paper_source_audit"]["missing_source_files"] == []
    assert svg["paper_source_cautions"] == []

    sdd = by_id["sdd_dlpfc_12_slices_crossbenchmark"]
    assert sdd["paper_source_status"] == "source_verified_with_cautions"
    assert "definition_check_required" in sdd["paper_source_cautions"]
    assert sdd["paper_source_audit"]["missing_source_files"] == []

    celltype = by_id["celltype_merfish_retina"]
    assert celltype["paper_source_status"] == "source_verified_with_cautions"
    # The 2026-09-22 target table re-derivation reclassified the retina baseline
    # (a figure-estimated boxplot value) from bounded_baseline_target to
    # excluded_estimate_only; it still has to surface as a caution.
    assert "excluded_estimate_only" in celltype["paper_source_cautions"]

    deconv = by_id["deconv_seqfish_figure3a"]
    assert deconv["paper_source_status"] == "source_verified_with_cautions"
    # Re-derived 2026-09-22: the seqFISH+ rows are now
    # benchmark_unavailable_gt_unpublished (was ..._scoring_requires_gt).
    assert "benchmark_unavailable_gt_unpublished" in deconv["paper_source_cautions"]

    # 2026-09-22 target re-derivation: MERFISH hypothalamic's STAMapper target is
    # now "ready" (verified), so it no longer carries a caution.
    assert payload["paper_source_status_counts"] == {
        "source_verified": 3,
        "source_verified_with_cautions": 7,
    }


def test_leaderboard10_integrity_audit_exposes_truth_resource_shapes():
    payload = build_leaderboard10_integrity_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )
    by_id = {item["leaderboard_id"]: item for item in payload["leaderboards"]}

    sdd = by_id["sdd_dlpfc_12_slices_crossbenchmark"]["truth_resource_audit"][0]
    assert sdd["exists"] is True
    assert sdd["format"] == "csv"
    assert sdd["row_count"] > 0
    assert {"spot_id", "ground_truth"}.issubset(set(sdd["columns"]))

    deconv = by_id["deconv_seqfish_figure3a"]["truth_resource_audit"][0]
    assert deconv["exists"] is True
    assert deconv["format"] == "csv"
    assert deconv["row_count"] > 0
    assert "celltype" in deconv["columns"]

    cci = by_id["cci_dlpfc_s36b"]["truth_resource_audit"][0]
    assert cci["exists"] is True
    assert cci["format"] == "json"
    assert cci["json_schema_version"] == "cell_communication_pathway_truth.v1"
    assert cci["json_summary"]["pathway_count"] > 0

    merfish = by_id["deconv_merfish_figure3b"]
    assert merfish["truth_resource_audit"] == []


def test_build_agent_runtime_leaderboard10_integrity_audit_script(tmp_path):
    out_json = tmp_path / "integrity.json"
    out_md = tmp_path / "integrity.md"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--manifest",
            str(MANIFEST),
            "--execution-manifest",
            str(EXECUTION),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert payload["schema_version"] == LEADERBOARD10_INTEGRITY_AUDIT_SCHEMA_VERSION
    assert "formal_run_completed=0/10" in result.stdout
    assert "deconv_merfish_figure3b" in markdown
    assert "simMERFISH_20.RDS" in markdown
