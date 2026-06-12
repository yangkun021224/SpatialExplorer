import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_resolution_audit import (
    SCORER_INPUT_RESOLUTION_AUDIT_SCHEMA_VERSION,
    build_scorer_input_resolution_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCORER_INPUT_AUDIT = ROOT / "agent_runtime_scorer_input_audit.v1.json"
SDD_TRUTH_EXPORT = ROOT / "agent_runtime_sdd_truth_export.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_scorer_input_resolution_audit.py")


def _execution_manifest() -> dict:
    return json.loads(EXECUTION.read_text(encoding="utf-8"))


def _scorer_input_audit() -> dict:
    return json.loads(SCORER_INPUT_AUDIT.read_text(encoding="utf-8"))


def _sdd_truth_export() -> dict:
    return json.loads(SDD_TRUTH_EXPORT.read_text(encoding="utf-8"))


def test_scorer_input_resolution_audit_classifies_current_resources():
    payload = build_scorer_input_resolution_audit(
        execution_manifest=_execution_manifest(),
        scorer_input_audit=_scorer_input_audit(),
        sdd_truth_export=_sdd_truth_export(),
        repo_root=Path("."),
    ).to_dict()

    assert payload["schema_version"] == SCORER_INPUT_RESOLUTION_AUDIT_SCHEMA_VERSION
    assert payload["resolution_status"] == "passed"
    assert payload["command_count"] == 36
    assert payload["status_counts"] == {"explicit_in_manifest": 36}
    assert payload["directly_mappable_missing_command_count"] == 0
    assert payload["requires_export_command_count"] == 0
    assert payload["missing_candidate_command_count"] == 0
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_update_selection"] is False


def test_scorer_input_resolution_audit_keeps_all_commands_as_explicit_manifest_mappings():
    payload = build_scorer_input_resolution_audit(
        execution_manifest=_execution_manifest(),
        scorer_input_audit=_scorer_input_audit(),
        sdd_truth_export=_sdd_truth_export(),
        repo_root=Path("."),
    ).to_dict()

    assert len(payload["commands"]) == 36
    assert all(command["status"] == "explicit_in_manifest" for command in payload["commands"])
    assert all(command["recommended_action"] == "none" for command in payload["commands"])


def test_scorer_input_resolution_audit_finds_direct_non_svg_truth_candidates():
    payload = build_scorer_input_resolution_audit(
        execution_manifest=_execution_manifest(),
        scorer_input_audit=_scorer_input_audit(),
        sdd_truth_export=_sdd_truth_export(),
        repo_root=Path("."),
    ).to_dict()

    by_id = {command["command_id"]: command for command in payload["commands"]}
    celltype = by_id["celltype_merfish_hypothalamic::01::stamapper"]
    assert celltype["status"] == "explicit_in_manifest"
    assert celltype["candidate_resource"]["candidate_path"].endswith(
        "MERFISH_hypothalamic_MERFISH_hypothalamic_1_truth.csv"
    )
    assert celltype["candidate_resource"]["resource_kind"] == "truth_csv"
    assert celltype["candidate_resource"]["schema_status"] == "dispatch_ready"

    deconv = by_id["deconv_seqfish_figure3a::01::spatialdwls"]
    assert deconv["status"] == "explicit_in_manifest"
    assert deconv["candidate_resource"]["candidate_path"].endswith(
        "seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv"
    )
    assert deconv["candidate_resource"]["schema_status"] == "dispatch_ready"

    cci = by_id["cci_dlpfc_s36b::01::spacci"]
    assert cci["status"] == "explicit_in_manifest"
    assert cci["candidate_resource"]["candidate_path"].endswith("table_s2_pathway_truth.v1.json")
    assert cci["candidate_resource"]["resource_kind"] == "truth_json"
    assert cci["candidate_resource"]["schema_status"] == "dispatch_ready"
    assert cci["scope_warnings"] == []

    mosta = by_id["cci_mosta_s37b_detail::01::spacci"]
    assert mosta["status"] == "explicit_in_manifest"
    assert mosta["candidate_resource"]["candidate_path"].endswith("table_s3_pathway_truth.v1.json")
    assert mosta["candidate_resource"]["resource_kind"] == "truth_json"
    assert mosta["candidate_resource"]["schema_status"] == "dispatch_ready"


def test_scorer_input_resolution_audit_marks_sdd_as_truth_export_required():
    payload = build_scorer_input_resolution_audit(
        execution_manifest=_execution_manifest(),
        scorer_input_audit=_scorer_input_audit(),
        sdd_truth_export=_sdd_truth_export(),
        repo_root=Path("."),
    ).to_dict()

    sdd_commands = [
        command
        for command in payload["commands"]
        if command["function"] == "spatial_domain_detection"
    ]
    assert len(sdd_commands) == 8
    assert all(command["status"] == "explicit_in_manifest" for command in sdd_commands)
    assert all(command["candidate_resource"]["resource_kind"] == "truth_csv" for command in sdd_commands)
    assert all(command["candidate_resource"]["schema_status"] == "dispatch_ready" for command in sdd_commands)
    assert all(command["recommended_action"] == "none" for command in sdd_commands)


def test_scorer_input_resolution_audit_keeps_blocked_scopes_explicitly_missing():
    payload = build_scorer_input_resolution_audit(
        execution_manifest=_execution_manifest(),
        scorer_input_audit=_scorer_input_audit(),
        sdd_truth_export=_sdd_truth_export(),
        repo_root=Path("."),
    ).to_dict()

    by_leaderboard = payload["commands_by_leaderboard"]
    assert by_leaderboard["deconv_merfish_figure3b"]["command_count"] == 0
    assert by_leaderboard["deconv_merfish_figure3b"]["status"] == "blocked_not_planned"
    assert by_leaderboard["cci_mosta_s37b_detail"]["command_count"] == 4
    assert by_leaderboard["cci_mosta_s37b_detail"]["status"] == "planned_commands_audited"


def test_build_agent_runtime_scorer_input_resolution_audit_script(tmp_path):
    out = tmp_path / "scorer_input_resolution_audit.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(EXECUTION),
            "--scorer-input-audit",
            str(SCORER_INPUT_AUDIT),
            "--sdd-truth-export",
            str(SDD_TRUTH_EXPORT),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "resolution_status=passed" in result.stdout
    assert payload["schema_version"] == SCORER_INPUT_RESOLUTION_AUDIT_SCHEMA_VERSION
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
