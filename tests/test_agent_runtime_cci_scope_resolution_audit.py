import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.cci_scope_resolution_audit import (
    CCI_SCOPE_RESOLUTION_AUDIT_SCHEMA_VERSION,
    build_cci_scope_resolution_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
MANIFEST = ROOT / "leaderboard10_manifest.v1.json"
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
PREPARED = ROOT / "agent_runtime_cci_prepared_h5ad_manifest.v1.json"
MAPPING_PREVIEW = ROOT / "agent_runtime_scorer_input_manifest_mapping_preview.v1.json"
TARGET_CSV = Path("data/datasets/targets/cell_communication/cell_communication_target_to_beat.csv")
CCI_DATA_DIR = Path("data/datasets/Cell_Communication/data")
SCRIPT = Path("scripts/build_agent_runtime_cci_scope_resolution_audit.py")


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_cci_scope_resolution_audit_confirms_current_dlpfc_s36b_multislice_plan():
    payload = build_cci_scope_resolution_audit(
        leaderboard_manifest=_json(MANIFEST),
        execution_manifest=_json(EXECUTION),
        prepared_h5ad_manifest=_json(PREPARED),
        mapping_preview=_json(MAPPING_PREVIEW),
        target_csv=TARGET_CSV,
        cci_data_dir=CCI_DATA_DIR,
    ).to_dict()

    assert payload["schema_version"] == CCI_SCOPE_RESOLUTION_AUDIT_SCHEMA_VERSION
    assert payload["audit_status"] == "scope_aligned"
    assert payload["leaderboard_id"] == "cci_dlpfc_s36b"
    assert payload["dataset_scope"] == "DLPFC_S36B"
    assert payload["required_slice_ids"] == ["151507", "151508", "151509", "151510"]
    assert payload["manifest_slice_ids"] == ["151507", "151508", "151509", "151510"]
    assert payload["prepared_slice_ids"] == ["151507", "151508", "151509", "151510"]
    assert payload["available_expression_csv_slice_ids"] == [
        "151507",
        "151508",
        "151509",
        "151510",
    ]
    assert payload["missing_manifest_slice_ids"] == []
    assert payload["missing_prepared_h5ad_slice_ids"] == []
    assert payload["missing_expression_csv_slice_ids"] == []
    assert payload["commands_with_scope_warning_count"] == 0
    assert payload["recommended_next_action"] == "clear_cci_scope_warning_then_apply_mapping_gate"
    assert payload["mapping_apply_recommendation"] == "cci_truth_json_mapping_can_be_reviewed_for_apply"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_convert"] is False
    assert payload["would_update_manifest"] is False


def test_cci_scope_resolution_audit_detects_synthetic_single_slice_regression(tmp_path):
    execution = _json(EXECUTION)
    prepared = _json(PREPARED)
    for task in execution["tasks"]:
        if task["leaderboard_id"] != "cci_dlpfc_s36b":
            continue
        for command in task["planned_commands"]:
            argv = [item for item in command["command_argv"] if item != "151507,151508,151509,151510"]
            command["command_argv"] = argv + ["151507"]
            for required_input in command["required_inputs"]:
                required_input["value"] = required_input["value"].replace(
                    "agent_runtime_cci_multislice_input_contract.v1.json",
                    "DLPFC_151507_exprsn_df.h5ad",
                )
    prepared["prepared_inputs"] = [
        item
        for item in prepared["prepared_inputs"]
        if "151507" in (item.get("csv_path", "") + item.get("out_h5ad", ""))
    ]

    payload = build_cci_scope_resolution_audit(
        leaderboard_manifest=_json(MANIFEST),
        execution_manifest=execution,
        prepared_h5ad_manifest=prepared,
        mapping_preview=_json(MAPPING_PREVIEW),
        target_csv=TARGET_CSV,
        cci_data_dir=CCI_DATA_DIR,
    ).to_dict()

    assert payload["audit_status"] == "needs_multislice_manifest_expansion"
    assert payload["manifest_slice_ids"] == ["151507"]
    assert payload["prepared_slice_ids"] == ["151507"]
    assert payload["missing_manifest_slice_ids"] == ["151508", "151509", "151510"]
    assert payload["missing_prepared_h5ad_slice_ids"] == ["151508", "151509", "151510"]
    assert payload["recommended_next_action"] == "prepare_missing_slices_then_expand_cci_manifest"


def test_build_agent_runtime_cci_scope_resolution_audit_script(tmp_path):
    out = tmp_path / "cci_scope_resolution_audit.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--leaderboard-manifest",
            str(MANIFEST),
            "--execution-manifest",
            str(EXECUTION),
            "--prepared-h5ad-manifest",
            str(PREPARED),
            "--mapping-preview",
            str(MAPPING_PREVIEW),
            "--target-csv",
            str(TARGET_CSV),
            "--cci-data-dir",
            str(CCI_DATA_DIR),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=scope_aligned" in result.stdout
    assert payload["schema_version"] == CCI_SCOPE_RESOLUTION_AUDIT_SCHEMA_VERSION
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_update_manifest"] is False
