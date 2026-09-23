from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard9_dataset_metric_audit import (
    LEADERBOARD9_DATASET_METRIC_AUDIT_SCHEMA_VERSION,
    build_leaderboard9_dataset_metric_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
MANIFEST = ROOT / "leaderboard10_manifest.v1.json"
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_leaderboard9_dataset_metric_audit.py")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# Passing needs the June runs' local evidence, pruned since.
@requires_artifacts('outputs/overnight_core8_20260604_2224', 'outputs/agent_runtime_representative_top4_20260611', 'outputs/contract_direct_sdd_smoke_sdmbench_09_151673_20260602', 'docs/validation_audits/representative_execution_table_20260602.csv')
def test_leaderboard9_dataset_metric_audit_excludes_unverified_merfish_scope():
    payload = build_leaderboard9_dataset_metric_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )

    assert payload["schema_version"] == LEADERBOARD9_DATASET_METRIC_AUDIT_SCHEMA_VERSION
    assert payload["audit_status"] == "passed"
    assert payload["leaderboard_count"] == 9
    assert payload["excluded_leaderboards"] == [
        {
            "leaderboard_id": "deconv_merfish_figure3b",
            "reason": "excluded_by_user_due_to_unverified_ground_truth",
        }
    ]
    assert payload["error_counts"] == {}
    assert payload["target_row_total"] == 191
    assert payload["function_counts"] == {
        "cell_communication": 2,
        "cell_type_annotation": 2,
        "deconvolution": 1,
        "spatial_domain_detection": 2,
        "spatial_variable_genes": 2,
    }


# Passing needs the June runs' local evidence, pruned since.
@requires_artifacts('outputs/overnight_core8_20260604_2224', 'outputs/agent_runtime_representative_top4_20260611', 'outputs/contract_direct_sdd_smoke_sdmbench_09_151673_20260602', 'docs/validation_audits/representative_execution_table_20260602.csv')
def test_leaderboard9_dataset_metric_audit_checks_expected_targets_and_inputs():
    payload = build_leaderboard9_dataset_metric_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )
    by_id = {row["leaderboard_id"]: row for row in payload["leaderboards"]}

    assert set(by_id) == {
        "sdd_dlpfc_12_slices_crossbenchmark",
        "sdd_istbench_dlpfc_block_f",
        "svg_01_10x_visium_mouse_brain",
        "svg_02_10x_visium_human_heart_mi",
        "celltype_merfish_hypothalamic",
        "celltype_merfish_retina",
        "deconv_seqfish_figure3a",
        "cci_dlpfc_s36b",
        "cci_mosta_s37b_detail",
    }
    for row in by_id.values():
        assert row["audit_status"] == "passed", row
        assert row["target_rows_status"] == "matched"
        assert row["source_files_status"] == "all_present"
        assert row["local_evidence_status"] == "all_present"
        assert row["runner_input_status"] == "all_required_present"
        assert row["scorer_input_status"] == "all_present"
        assert row["planned_command_count"] == 4

    assert by_id["sdd_dlpfc_12_slices_crossbenchmark"]["metric_counts"] == {
        "ARI": 2,
        "CHAOS": 2,
        "NMI": 2,
        "PAS": 2,
    }
    assert by_id["sdd_istbench_dlpfc_block_f"]["metric_counts"] == {
        "ARI": 1,
        "CHAOS": 1,
        "GC": 1,
        "NMI": 1,
        "PAS": 1,
        "bASW": 1,
        "iLISI": 1,
    }
    assert by_id["svg_01_10x_visium_mouse_brain"]["source_value_audit"]["status"] == (
        "xlsx_values_match"
    )
    assert by_id["svg_02_10x_visium_human_heart_mi"]["source_value_audit"]["status"] == (
        "xlsx_values_match"
    )
    assert by_id["deconv_seqfish_figure3a"]["source_value_audit"]["status"] == (
        "derived_json_values_match"
    )
    assert by_id["cci_dlpfc_s36b"]["source_value_audit"]["status"] == (
        "derived_json_values_match"
    )
    assert by_id["cci_mosta_s37b_detail"]["source_value_audit"]["status"] == (
        "derived_json_values_match"
    )


def test_leaderboard9_dataset_metric_audit_exposes_truth_shapes_and_cautions():
    payload = build_leaderboard9_dataset_metric_audit(
        manifest=_load(MANIFEST),
        execution_manifest=_load(EXECUTION),
        repo_root=Path("."),
    )
    by_id = {row["leaderboard_id"]: row for row in payload["leaderboards"]}

    sdd = by_id["sdd_dlpfc_12_slices_crossbenchmark"]["scorer_input_shapes"][0]
    assert sdd["format"] == "csv"
    assert sdd["row_count"] == 47329
    assert {"spot_id", "ground_truth"}.issubset(set(sdd["columns"]))

    deconv = by_id["deconv_seqfish_figure3a"]["scorer_input_shapes"][0]
    assert deconv["format"] == "csv"
    assert deconv["row_count"] == 71
    assert deconv["first_column"] == "celltype"
    assert "first column is used as spot index" in "; ".join(
        by_id["deconv_seqfish_figure3a"]["cautions"]
    )

    cci = by_id["cci_mosta_s37b_detail"]["scorer_input_shapes"][0]
    assert cci["format"] == "json"
    assert cci["json_schema_version"] == "cell_communication_pathway_truth.v1"
    assert cci["json_summary"]["pathway_count"] == 132
    assert cci["json_summary"]["positive_count"] == 33


# Passing needs the June runs' local evidence, pruned since.
@requires_artifacts('outputs/overnight_core8_20260604_2224', 'outputs/agent_runtime_representative_top4_20260611', 'outputs/contract_direct_sdd_smoke_sdmbench_09_151673_20260602', 'docs/validation_audits/representative_execution_table_20260602.csv')
def test_build_agent_runtime_leaderboard9_dataset_metric_audit_script(tmp_path):
    out_json = tmp_path / "leaderboard9_audit.json"
    out_md = tmp_path / "leaderboard9_audit.md"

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
    assert "status=passed leaderboards=9 excluded=1" in result.stdout
    assert payload["schema_version"] == LEADERBOARD9_DATASET_METRIC_AUDIT_SCHEMA_VERSION
    assert "Leaderboard9 Dataset And Metric Audit" in markdown
    assert "deconv_merfish_figure3b" in markdown
