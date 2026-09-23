from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from scripts.build_core7_real_data_rerun_plan import build_core7_real_data_rerun_plan


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def _rows_by_key(plan: dict) -> dict[tuple[str, str], dict]:
    return {(row["function"], row["tool"]): row for row in plan["rows"]}


def test_core7_real_data_rerun_plan_classifies_actions(tmp_path):
    audit_path = _write_json(
        tmp_path / "audit.json",
        {
            "schema_version": "core7_tool_authenticity_audit.v1",
            "rows": [
                {
                    "function": "quality_control",
                    "tool": "scrublet",
                    "authenticity_status": "bounded_real_data_algorithm_execution",
                    "rerun_priority": "low_or_medium_expand_scale",
                    "needs_user_resource": False,
                    "required_resources": [],
                },
                {
                    "function": "deconvolution",
                    "tool": "spicemix",
                    "authenticity_status": "retained_prediction_validation_only",
                    "rerun_priority": "high_original_algorithm_rerun",
                    "needs_user_resource": False,
                    "required_resources": [],
                },
                {
                    "function": "spatial_domain_detection",
                    "tool": "nicheformer",
                    "authenticity_status": "blocked_missing_external_resource",
                    "rerun_priority": "needs_user_resource_then_rerun",
                    "needs_user_resource": True,
                    "required_resources": ["nicheformer.ckpt"],
                },
                {
                    "function": "spatial_variable_genes",
                    "tool": "squidpy",
                    "authenticity_status": "support_or_resource_not_independent_tool",
                    "rerun_priority": "not_a_standalone_rerun_target",
                    "needs_user_resource": False,
                    "required_resources": [],
                },
            ],
        },
    )

    plan = build_core7_real_data_rerun_plan(tmp_path, audit_path=audit_path)
    rows = _rows_by_key(plan)

    scrublet = rows[("quality_control", "scrublet")]
    assert scrublet["action"] == "fresh_bounded_rerun_available"
    assert "scripts/run_agent_function_qc_contract.py" in scrublet["command"]

    spicemix = rows[("deconvolution", "spicemix")]
    assert spicemix["action"] == "needs_original_runner_implementation"
    assert spicemix["estimated_download_required"] == "no_known_download"

    nicheformer = rows[("spatial_domain_detection", "nicheformer")]
    assert nicheformer["action"] == "needs_user_resource"
    assert nicheformer["download_policy"] == "user_download_required_if_over_2_min"

    squidpy = rows[("spatial_variable_genes", "squidpy")]
    assert squidpy["action"] == "do_not_rerun_as_independent_tool"


# The fresh-rerun evidence this classifies against lived in a pruned run directory.
@requires_artifacts('outputs/core7_realdata_rerun_full_20260608_1200')
def test_core7_real_data_rerun_plan_current_audit_summary():
    plan = build_core7_real_data_rerun_plan(
        Path("."),
        audit_path=Path("docs/core7_tool_authenticity_audit_20260608.v1.json"),
    )

    assert plan["schema_version"] == "core7_real_data_rerun_plan.v1"
    assert plan["summary"]["tool_row_count"] == 85
    assert plan["summary"]["fresh_bounded_rerun_available_count"] >= 50
    assert plan["summary"]["needs_original_runner_implementation_count"] == 4
    assert plan["summary"]["needs_user_resource_count"] == 2
    assert plan["summary"]["do_not_rerun_as_independent_tool_count"] == 9

    rows = _rows_by_key(plan)
    assert rows[("deconvolution", "spicemix")]["action"] == "needs_original_runner_implementation"
    assert rows[("deconvolution", "nmfreg")]["action"] == "fresh_bounded_rerun_available"
    assert rows[("deconvolution", "stereoscope")]["action"] == "fresh_bounded_rerun_available"
    assert rows[("deconvolution", "stride")]["action"] == "fresh_bounded_rerun_available"
    assert rows[("cell_type_annotation", "azimuth")]["action"] == "needs_user_resource"
    assert rows[("cell_communication", "commot_lr_coexpression")]["action"] == "fresh_bounded_rerun_available_with_caveat"
    assert rows[("deconvolution", "card")]["local_dataset_ready"] is True
    assert "--max-obs 640" in rows[("spatial_domain_detection", "novae")]["command"]
    assert "--max-vars 0" in rows[("deconvolution", "rctd")]["command"]
    assert "--max-spots 120" in rows[("deconvolution", "rctd")]["command"]
    assert "--max-vars 0" in rows[("deconvolution", "stdeconvolve")]["command"]
    assert "--max-spots 80" in rows[("deconvolution", "stdeconvolve")]["command"]


def test_core7_real_data_rerun_plan_script_writes_outputs(tmp_path):
    out_json = tmp_path / "rerun_plan.json"
    out_md = tmp_path / "rerun_plan.md"
    out_csv = tmp_path / "rerun_plan.csv"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_core7_real_data_rerun_plan.py",
            "--root",
            ".",
            "--audit",
            "docs/core7_tool_authenticity_audit_20260608.v1.json",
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
    assert "rerun_rows=85" in completed.stdout
    assert payload["summary"]["needs_original_runner_implementation_count"] == 4
    assert "Core7 Real-Data Rerun Plan" in out_md.read_text(encoding="utf-8")
    assert "action" in out_csv.read_text(encoding="utf-8").splitlines()[0]
