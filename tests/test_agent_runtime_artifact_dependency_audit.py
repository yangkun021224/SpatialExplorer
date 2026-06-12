import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.artifact_dependency_audit import (
    ARTIFACT_DEPENDENCY_AUDIT_SCHEMA_VERSION,
    build_artifact_dependency_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
SCRIPT = Path("scripts/build_agent_runtime_artifact_dependency_audit.py")


def test_artifact_dependency_audit_passes_current_leaderboard10_artifacts():
    payload = build_artifact_dependency_audit(ROOT).to_dict()

    assert payload["schema_version"] == ARTIFACT_DEPENDENCY_AUDIT_SCHEMA_VERSION
    assert payload["audit_status"] == "passed"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_update_selection"] is False
    assert payload["artifact_count"] >= 27
    assert payload["error_counts"] == {}
    by_name = {artifact["artifact_name"]: artifact for artifact in payload["artifacts"]}
    assert by_name["agent_runtime_consistency_audit.v1.json"]["declared_dependencies"]
    assert by_name["agent_runtime_scoring_arbitration_gate.v1.json"]["dependency_names"] == [
        "agent_runtime_execution_manifest.v1.json",
    ]
    assert by_name["agent_runtime_scorer_input_manifest_mapping_preview.v1.json"][
        "dependency_names"
    ] == [
        "agent_runtime_execution_manifest.v1.json",
        "agent_runtime_scorer_input_resolution_audit.v1.json",
    ]
    assert by_name["agent_runtime_cci_multislice_input_contract.v1.json"][
        "dependency_names"
    ] == [
        "leaderboard10_manifest.v1.json",
        "agent_runtime_cci_prepared_h5ad_manifest.v1.json",
    ]
    assert by_name["agent_runtime_cci_multislice_runner_plan.v1.json"][
        "dependency_names"
    ] == [
        "leaderboard10_manifest.v1.json",
        "agent_runtime_cci_multislice_input_contract.v1.json",
        "agent_runtime_dry_run_plan.v1.json",
    ]
    assert by_name["agent_runtime_execution_manifest.v1.json"]["dependency_names"] == [
        "leaderboard10_manifest.v1.json",
        "agent_runtime_dry_run_plan.v1.json",
        "agent_runtime_readiness_report.v1.json",
        "agent_runtime_sdd_multislice_runner_plan.v1.json",
        "agent_runtime_cci_multislice_runner_plan.v1.json",
    ]
    assert by_name["agent_runtime_cci_scope_resolution_audit.v1.json"][
        "dependency_names"
    ] == [
        "leaderboard10_manifest.v1.json",
        "agent_runtime_execution_manifest.v1.json",
        "agent_runtime_cci_prepared_h5ad_manifest.v1.json",
        "agent_runtime_scorer_input_manifest_mapping_preview.v1.json",
    ]
    assert by_name["agent_runtime_scorer_input_mapping_gate.v1.json"][
        "dependency_names"
    ] == [
        "agent_runtime_scorer_input_manifest_mapping_preview.v1.json",
        "agent_runtime_cci_scope_resolution_audit.v1.json",
    ]
    assert "agent_runtime_real_run_preflight_gate.v1.json" not in by_name
    assert "agent_runtime_input_gap_report.v1.json" not in by_name


def test_artifact_dependency_audit_detects_missing_declared_source(tmp_path):
    source = tmp_path / "source.v1.json"
    downstream = tmp_path / "downstream.v1.json"
    source.write_text(
        json.dumps({"schema_version": "source.v1", "executes_tools": False}) + "\n",
        encoding="utf-8",
    )
    downstream.write_text(
        json.dumps(
            {
                "schema_version": "downstream.v1",
                "source_paths": {"missing": "docs/leaderboard10_20260609/missing.json"},
                "executes_tools": False,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    payload = build_artifact_dependency_audit(
        tmp_path,
        artifact_specs=[
            {
                "artifact_name": "source.v1.json",
                "expected_schema": "source.v1",
                "dependencies": [],
            },
            {
                "artifact_name": "downstream.v1.json",
                "expected_schema": "downstream.v1",
                "dependencies": ["missing.json"],
            },
        ],
    ).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["error_counts"]["missing_dependency"] >= 1
    assert payload["error_counts"]["unresolved_declared_source_path"] >= 1


def test_artifact_dependency_audit_warns_when_downstream_is_older(tmp_path):
    source = tmp_path / "source.v1.json"
    downstream = tmp_path / "downstream.v1.json"
    source.write_text(
        json.dumps({"schema_version": "source.v1", "executes_tools": False}) + "\n",
        encoding="utf-8",
    )
    downstream.write_text(
        json.dumps({"schema_version": "downstream.v1", "executes_tools": False}) + "\n",
        encoding="utf-8",
    )
    source.touch()

    payload = build_artifact_dependency_audit(
        tmp_path,
        artifact_specs=[
            {
                "artifact_name": "source.v1.json",
                "expected_schema": "source.v1",
                "dependencies": [],
            },
            {
                "artifact_name": "downstream.v1.json",
                "expected_schema": "downstream.v1",
                "dependencies": ["source.v1.json"],
            },
        ],
    ).to_dict()

    assert payload["audit_status"] == "passed"
    assert payload["warning_counts"]["dependency_newer_than_artifact"] == 1


def test_build_agent_runtime_artifact_dependency_audit_script(tmp_path):
    out = tmp_path / "dependency_audit.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--artifact-dir",
            str(ROOT),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=passed" in result.stdout
    assert payload["schema_version"] == ARTIFACT_DEPENDENCY_AUDIT_SCHEMA_VERSION
    assert payload["audit_status"] == "passed"
