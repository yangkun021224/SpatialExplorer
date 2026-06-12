from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.core5.deconvolution_gt_audit import audit_deconvolution_gt_resources


def test_deconvolution_gt_audit_can_scan_extra_roots(tmp_path):
    extra = tmp_path / "external_deconv"
    extra.mkdir()
    (extra / "Out_cell_ratio_1x.csv").write_text("spot,A\ns1,1.0\n", encoding="utf-8")

    audit = audit_deconvolution_gt_resources(Path("."), extra_roots=[extra])

    scans = audit["external_resource_scans"]
    assert scans[0]["root"] == extra.as_posix()
    assert scans[0]["has_required_truth_match"] is True
    assert scans[0]["local_truth_matches"]["Out_cell_ratio_1x.csv"] == [
        (extra / "Out_cell_ratio_1x.csv").as_posix()
    ]


def test_deconvolution_gt_audit_records_seqfish_supplemental_gt_and_merfish_blocker():
    audit = audit_deconvolution_gt_resources(Path("."))

    assert audit["schema_version"] == "deconvolution_gt_audit.v1"
    assert audit["status"] == "seqfish_metric_ready_merfish_blocked"
    assert audit["seqfish_10000"]["prediction_tool_count"] == 16
    assert audit["seqfish_10000"]["required_truth_file"] == "Out_cell_ratio_1x.csv"
    assert "Out_cell_ratio_1x.csv" in audit["seqfish_10000"]["required_files_from_script"]
    assert "simMERFISH_20.RDS" in audit["seqfish_10000"]["required_files_from_script"]
    assert audit["seqfish_10000"]["truth_present"] is False
    assert audit["seqfish_10000"]["metric_ready"] is True
    supplemental = audit["seqfish_10000"]["supplemental_spatialdwls_gt"]
    assert supplemental["gt_member_present"] is True
    assert supplemental["location_csv_present"] is True
    assert supplemental["usable_for_real_jsd_rmse"] is True
    assert supplemental["scored_tool_count"] == 16
    assert supplemental["coordinate_aligned_tool_count"] == 9
    assert supplemental["ordinal_fallback_tool_count"] == 7
    assert supplemental["best_by_jsd_coordinate_aligned"]["method"] == "SpatialDWLS"
    assert audit["paper_baseline_metrics"]["source_xlsx_present"] is True
    assert audit["paper_baseline_metrics"]["derived_metrics_json_present"] is True
    assert audit["paper_baseline_metrics"]["usable_for_paper_baseline_comparison"] is True
    assert audit["paper_baseline_metrics"]["usable_for_rescoring_new_agent_outputs"] is True
    assert audit["merfish_20"]["required_truth_file"] == "simMERFISH_20.RDS"
    assert audit["merfish_20"]["truth_present"] is False
    assert audit["merfish_20"]["supplemental_dryad_raw_resource"]["status"] == (
        "raw_single_cell_available_reconstruction_required"
    )
    assert audit["merfish_20"]["supplemental_dryad_raw_resource"]["dryad_row_count"] == 1027848
    assert audit["merfish_20"]["supplemental_dryad_raw_resource"]["bin_100_spot_count"] == 17338
    assert audit["merfish_20"]["available_count_location_files"]["simMERFISH_20_st_count.csv"]
    assert audit["merfish_20"]["available_count_location_files"]["simMERFISH_20_st_location.csv"]
    assert "https://drive.google.com/file/d/1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/view" in audit["download_hints"][0]["url"]
    assert any("exact paper path/file `Out_cell_ratio_1x.csv` is still absent" in warning for warning in audit["warnings"])
    assert any("ordinal-location-order fallback" in warning for warning in audit["warnings"])
    assert any("optional/auxiliary" in warning for warning in audit["warnings"])
    assert any("Dryad raw single-cell MERFISH" in warning for warning in audit["warnings"])
    assert any("simMERFISH_20.RDS" in warning and "gtSpotTopics" in warning for warning in audit["warnings"])


def test_deconvolution_gt_audit_script_writes_json_and_markdown(tmp_path):
    out_json = tmp_path / "deconv_gt_audit.json"
    out_md = tmp_path / "deconv_gt_audit.md"
    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/audit_deconvolution_gt_resources.py",
            "--root",
            ".",
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert "status=seqfish_metric_ready_merfish_blocked predictions=16" in completed.stdout
    assert payload["schema_version"] == "deconvolution_gt_audit.v1"
    assert "Deconvolution GT Audit" in markdown
    assert "Out_cell_ratio_1x.csv" in markdown
    assert "simMERFISH_20.RDS" in markdown
    assert "Paper Baseline Metrics" in markdown
    assert "seqFISH+ Supplemental spatialDWLS GT" in markdown
    assert "coordinate-aligned tools: `9`" in markdown
