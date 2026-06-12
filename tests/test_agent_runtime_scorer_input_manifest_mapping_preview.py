import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_audit import build_scorer_input_audit
from spatial_explorer.agent_runtime.scorer_input_manifest_mapping_preview import (
    SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION,
    apply_scorer_input_manifest_mapping_preview,
    build_scorer_input_manifest_mapping_preview,
)


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCORER_PREFLIGHT = ROOT / "agent_runtime_scorer_preflight.v1.json"
RESOLUTION = ROOT / "agent_runtime_scorer_input_resolution_audit.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_scorer_input_manifest_mapping_preview.py")


def _execution_manifest() -> dict:
    return json.loads(EXECUTION.read_text(encoding="utf-8"))


def _scorer_preflight() -> dict:
    return json.loads(SCORER_PREFLIGHT.read_text(encoding="utf-8"))


def _resolution_audit() -> dict:
    return json.loads(RESOLUTION.read_text(encoding="utf-8"))


def test_manifest_mapping_preview_proposes_all_direct_scorer_input_mappings():
    payload = build_scorer_input_manifest_mapping_preview(
        execution_manifest=_execution_manifest(),
        scorer_input_resolution_audit=_resolution_audit(),
    ).to_dict()

    assert payload["schema_version"] == SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION
    assert payload["preview_status"] == "passed"
    assert payload["command_count"] == 36
    assert payload["status_counts"] == {"already_mapped": 36}
    assert payload["proposed_mapping_count"] == 0
    assert payload["already_mapped_count"] == 36
    assert payload["blocked_mapping_count"] == 0
    assert payload["scope_warning_count"] == 0
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_update_selection"] is False
    assert payload["would_apply_manifest_changes"] is False


def test_manifest_mapping_preview_clears_cci_scope_warnings_after_multislice_manifest():
    payload = build_scorer_input_manifest_mapping_preview(
        execution_manifest=_execution_manifest(),
        scorer_input_resolution_audit=_resolution_audit(),
    ).to_dict()

    cci_records = [
        record
        for record in payload["mappings"]
        if record["leaderboard_id"] == "cci_dlpfc_s36b"
    ]
    assert len(cci_records) == 4
    assert all(record["status"] == "already_mapped" for record in cci_records)
    assert all(record["target_key"] == "truth_json" for record in cci_records)
    assert all(
        record["target_path"].endswith("table_s2_pathway_truth.v1.json")
        for record in cci_records
    )
    assert all(record["scope_warnings"] == [] for record in cci_records)

    mosta_records = [
        record
        for record in payload["mappings"]
        if record["leaderboard_id"] == "cci_mosta_s37b_detail"
    ]
    assert len(mosta_records) == 4
    assert all(record["status"] == "already_mapped" for record in mosta_records)
    assert all(
        record["target_path"].endswith("table_s3_pathway_truth.v1.json")
        for record in mosta_records
    )


def test_manifest_mapping_preview_can_build_in_memory_manifest_that_passes_scorer_input_audit():
    execution_manifest = _execution_manifest()
    preview = build_scorer_input_manifest_mapping_preview(
        execution_manifest=execution_manifest,
        scorer_input_resolution_audit=_resolution_audit(),
    ).to_dict()

    patched_manifest = apply_scorer_input_manifest_mapping_preview(
        execution_manifest=execution_manifest,
        mapping_preview=preview,
    )
    audit = build_scorer_input_audit(
        execution_manifest=patched_manifest,
        scorer_preflight=_scorer_preflight(),
    ).to_dict()

    assert audit["audit_status"] == "passed"
    assert audit["status_counts"] == {"explicit_scorer_inputs": 36}
    assert audit["required_key_counts"] == {}
    assert audit["missing_by_function"] == {}


def test_build_agent_runtime_scorer_input_manifest_mapping_preview_script(tmp_path):
    out = tmp_path / "mapping_preview.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(EXECUTION),
            "--scorer-input-resolution-audit",
            str(RESOLUTION),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "preview_status=passed" in result.stdout
    assert payload["schema_version"] == SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION
    assert payload["proposed_mapping_count"] == 0
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
