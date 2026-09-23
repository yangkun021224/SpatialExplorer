from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from scripts.build_core7_tool_authenticity_audit import build_core7_authenticity_audit


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _rows_by_key(audit: dict) -> dict[tuple[str, str], dict]:
    return {(row["function"], row["tool"]): row for row in audit["rows"]}


def test_core7_authenticity_audit_downgrades_high_risk_route_evidence(tmp_path):
    matrix_path = _write_json(
        tmp_path / "agent_tool_gap_matrix.v1.json",
        {
            "schema_version": "agent_tool_gap_matrix.v1",
            "summary": {},
            "rows": [
                {
                    "function": "deconvolution",
                    "tool": "spicemix",
                    "agent_connected": True,
                    "metric_evidence_available": True,
                    "status": "agent_connected_with_metric_evidence",
                    "reason": "retained prediction route",
                    "agent_evidence": ["outputs/spicemix"],
                    "metric_evidence": ["data/seqfish_metrics.json"],
                },
                {
                    "function": "cell_type_annotation",
                    "tool": "celltrek",
                    "agent_connected": True,
                    "metric_evidence_available": False,
                    "status": "agent_connected_coordinate_mapping_evidence",
                    "reason": "coordinate mapping",
                    "agent_evidence": ["outputs/celltrek"],
                    "metric_evidence": [],
                },
                {
                    "function": "cell_communication",
                    "tool": "cellnest",
                    "agent_connected": True,
                    "metric_evidence_available": True,
                    "status": "agent_connected_with_metric_evidence",
                    "reason": "bounded route/schema",
                    "agent_evidence": ["outputs/cellnest"],
                    "metric_evidence": ["data/cellnest_metric.json"],
                },
                {
                    "function": "spatial_domain_detection",
                    "tool": "nicheformer",
                    "agent_connected": False,
                    "metric_evidence_available": False,
                    "status": "agent_route_blocked_by_runtime_requirements",
                    "reason": "missing checkpoint",
                    "agent_evidence": ["outputs/nicheformer_old_fallback"],
                    "agent_blocked_evidence": ["outputs/nicheformer_blocked"],
                    "metric_evidence": [],
                },
                {
                    "function": "spatial_variable_genes",
                    "tool": "squidpy",
                    "agent_connected": False,
                    "metric_evidence_available": False,
                    "status": "blocked_or_environment_only",
                    "reason": "support package",
                    "agent_evidence": [],
                    "metric_evidence": [],
                },
            ],
        },
    )

    audit = build_core7_authenticity_audit(tmp_path, matrix_path=matrix_path)
    rows = _rows_by_key(audit)

    spicemix = rows[("deconvolution", "spicemix")]
    assert spicemix["authenticity_status"] == "retained_prediction_validation_only"
    assert spicemix["real_algorithm_execution"] == "no_current_original_algorithm_execution"
    assert spicemix["from_raw_input_to_output"] == "no"
    assert spicemix["rerun_priority"] == "high_original_algorithm_rerun"

    celltrek = rows[("cell_type_annotation", "celltrek")]
    assert celltrek["authenticity_status"] == "coordinate_mapping_evidence_only"
    assert celltrek["metric_evidence_level"] == "coordinate_mapping_no_spot_label_metric"
    assert "not_spot_label_accuracy" in celltrek["risk_flags"]

    cellnest = rows[("cell_communication", "cellnest")]
    assert cellnest["authenticity_status"] == "bounded_route_schema_evidence"
    assert cellnest["from_raw_input_to_output"] == "partial"
    assert "not_full_leaderboard" in cellnest["risk_flags"]

    nicheformer = rows[("spatial_domain_detection", "nicheformer")]
    assert nicheformer["authenticity_status"] == "blocked_missing_external_resource"
    assert nicheformer["needs_user_resource"] is True
    assert any("nicheformer.ckpt" in item for item in nicheformer["required_resources"])

    squidpy = rows[("spatial_variable_genes", "squidpy")]
    assert squidpy["authenticity_status"] == "support_or_resource_not_independent_tool"
    assert squidpy["real_algorithm_execution"] == "not_independent_tool"


# The fresh-rerun evidence this classifies against lived in a pruned run directory.
@requires_artifacts('outputs/core7_realdata_rerun_full_20260608_1200')
def test_core7_authenticity_audit_current_matrix_has_expected_scope():
    audit = build_core7_authenticity_audit(
        Path("."),
        matrix_path=Path("docs/agent_tool_gap_matrix_20260606.v1.json"),
    )

    assert audit["schema_version"] == "core7_tool_authenticity_audit.v1"
    assert audit["summary"]["function_count"] == 7
    assert audit["summary"]["tool_row_count"] == 85
    assert audit["summary"]["agent_connected_count"] == 74
    assert audit["summary"]["retained_prediction_validation_only_count"] == 4
    assert audit["summary"]["high_original_algorithm_rerun_count"] == 4
    assert audit["summary"]["blocked_missing_external_resource_count"] == 2
    assert audit["summary"]["proxy_or_fallback_not_counted_count"] == 3

    rows = _rows_by_key(audit)
    assert rows[("cell_type_annotation", "azimuth")]["needs_user_resource"] is True
    assert rows[("spatial_domain_detection", "bayestme")]["authenticity_status"] == "semantic_mismatch_not_counted"
    assert rows[("deconvolution", "nmfreg")]["authenticity_status"] == "bounded_real_data_algorithm_execution"
    assert rows[("deconvolution", "nmfreg")]["real_algorithm_execution"] == "yes_bounded_original_adapter"
    assert rows[("deconvolution", "spatialdwls")]["authenticity_status"] == "bounded_real_data_algorithm_execution"
    assert rows[("deconvolution", "stereoscope")]["authenticity_status"] == "bounded_real_data_algorithm_execution"
    assert rows[("deconvolution", "stereoscope")]["real_algorithm_execution"] == "yes_bounded_original_adapter"
    assert rows[("deconvolution", "stride")]["authenticity_status"] == "bounded_real_data_algorithm_execution"
    assert rows[("deconvolution", "stride")]["real_algorithm_execution"] == "yes_bounded_original_adapter"
    assert rows[("cell_communication", "commot_lr_coexpression")]["authenticity_status"] == "bounded_bridge_or_proxy_metric_evidence"


def test_core7_authenticity_audit_script_writes_outputs(tmp_path):
    out_json = tmp_path / "audit.json"
    out_md = tmp_path / "audit.md"
    out_csv = tmp_path / "audit.csv"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_core7_tool_authenticity_audit.py",
            "--root",
            ".",
            "--matrix",
            "docs/agent_tool_gap_matrix_20260606.v1.json",
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
            "--out-csv",
            out_csv.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert "core7_rows=85" in completed.stdout
    assert payload["summary"]["agent_connected_count"] == 74
    assert "Core7 Tool Authenticity Audit" in out_md.read_text(encoding="utf-8")
    assert "authenticity_status" in out_csv.read_text(encoding="utf-8").splitlines()[0]
