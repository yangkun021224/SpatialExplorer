import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_mapping_gate import (
    SCORER_INPUT_MAPPING_GATE_SCHEMA_VERSION,
    build_scorer_input_mapping_gate,
)


ROOT = Path("docs/leaderboard10_20260609")
MAPPING_PREVIEW = ROOT / "agent_runtime_scorer_input_manifest_mapping_preview.v1.json"
CCI_SCOPE = ROOT / "agent_runtime_cci_scope_resolution_audit.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_scorer_input_mapping_gate.py")


def _preview_payload() -> dict:
    return json.loads(MAPPING_PREVIEW.read_text(encoding="utf-8"))


def _cci_scope_payload() -> dict:
    return json.loads(CCI_SCOPE.read_text(encoding="utf-8"))


def test_mapping_gate_allows_apply_after_cci_scope_alignment():
    payload = build_scorer_input_mapping_gate(
        mapping_preview=_preview_payload(),
        cci_scope_resolution_audit=_cci_scope_payload(),
        mapping_preview_source="mapping_preview.json",
        cci_scope_resolution_audit_source="cci_scope.json",
    ).to_dict()

    assert payload["schema_version"] == SCORER_INPUT_MAPPING_GATE_SCHEMA_VERSION
    assert payload["gate_status"] == "apply_ready"
    assert payload["apply_allowed"] is True
    assert payload["eligible_mapping_count"] == 0
    assert payload["review_required_mapping_count"] == 0
    assert payload["blocked_mapping_count"] == 0
    assert payload["gate_counts"] == {
        "blocked": 0,
        "passed": 4,
        "review_required": 0,
    }
    assert payload["review_required_counts"] == {}
    assert payload["cci_scope_resolution_status"] == "scope_aligned"
    assert payload["cci_scope_missing_manifest_slice_ids"] == []
    assert payload["source_paths"] == {
        "mapping_preview": "mapping_preview.json",
        "cci_scope_resolution_audit": "cci_scope.json",
    }
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_update_selection"] is False
    assert payload["would_apply_manifest_changes"] is False


def test_mapping_gate_requires_review_when_scope_warnings_are_present():
    preview = _preview_payload()
    for mapping in preview["mappings"]:
        if mapping["leaderboard_id"] == "cci_dlpfc_s36b":
            mapping["status"] = "proposed_mapping"
            mapping["scope_warnings"] = ["synthetic old CCI scope warning"]

    cci_scope = {
        **_cci_scope_payload(),
        "audit_status": "needs_multislice_manifest_expansion",
        "missing_manifest_slice_ids": ["151508", "151509", "151510"],
        "missing_prepared_h5ad_slice_ids": [],
    }
    payload = build_scorer_input_mapping_gate(
        mapping_preview=preview,
        cci_scope_resolution_audit=cci_scope,
    ).to_dict()

    assert payload["gate_status"] == "review_required_before_manifest_update"
    assert payload["apply_allowed"] is False
    assert payload["eligible_mapping_count"] == 0
    assert payload["review_required_mapping_count"] == 4
    assert payload["review_required_counts"] == {"scope_warning": 4}


def test_mapping_gate_can_allow_apply_when_scope_warnings_are_cleared():
    preview = _preview_payload()
    for mapping in preview["mappings"]:
        mapping["scope_warnings"] = []

    cci_scope = {
        **_cci_scope_payload(),
        "audit_status": "scope_aligned",
        "missing_manifest_slice_ids": [],
        "missing_prepared_h5ad_slice_ids": [],
    }
    payload = build_scorer_input_mapping_gate(
        mapping_preview=preview,
        cci_scope_resolution_audit=cci_scope,
    ).to_dict()

    assert payload["gate_status"] == "apply_ready"
    assert payload["apply_allowed"] is True
    assert payload["eligible_mapping_count"] == 0
    assert payload["review_required_mapping_count"] == 0
    assert payload["blocked_mapping_count"] == 0
    assert payload["review_required_counts"] == {}


def test_mapping_gate_blocks_execution_flag_violation():
    preview = {**_preview_payload(), "would_apply_manifest_changes": True}

    payload = build_scorer_input_mapping_gate(mapping_preview=preview).to_dict()

    assert payload["gate_status"] == "blocked"
    assert payload["apply_allowed"] is False
    assert payload["blocked_counts"]["execution_flag_violation"] == 1


def test_build_agent_runtime_scorer_input_mapping_gate_script(tmp_path):
    out = tmp_path / "mapping_gate.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--mapping-preview",
            str(MAPPING_PREVIEW),
            "--cci-scope-resolution-audit",
            str(CCI_SCOPE),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=apply_ready" in result.stdout
    assert "apply_allowed=True" in result.stdout
    assert payload["schema_version"] == SCORER_INPUT_MAPPING_GATE_SCHEMA_VERSION
    assert payload["gate_status"] == "apply_ready"
