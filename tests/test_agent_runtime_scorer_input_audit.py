import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_audit import (
    SCORER_INPUT_AUDIT_SCHEMA_VERSION,
    build_scorer_input_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCORER_PREFLIGHT = ROOT / "agent_runtime_scorer_preflight.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_scorer_input_audit.py")


def _execution_manifest() -> dict:
    return json.loads(EXECUTION.read_text(encoding="utf-8"))


def _scorer_preflight() -> dict:
    return json.loads(SCORER_PREFLIGHT.read_text(encoding="utf-8"))


def test_scorer_input_audit_classifies_current_leaderboard10_commands():
    payload = build_scorer_input_audit(
        execution_manifest=_execution_manifest(),
        scorer_preflight=_scorer_preflight(),
    ).to_dict()

    assert payload["schema_version"] == SCORER_INPUT_AUDIT_SCHEMA_VERSION
    assert payload["audit_status"] == "passed"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["command_count"] == 36
    assert payload["status_counts"] == {"explicit_scorer_inputs": 36}
    assert payload["required_key_counts"] == {}
    assert payload["missing_by_function"] == {}


def test_scorer_input_audit_detects_existing_svg_truth_csv_paths():
    payload = build_scorer_input_audit(
        execution_manifest=_execution_manifest(),
        scorer_preflight=_scorer_preflight(),
    ).to_dict()

    svg_commands = [
        command
        for command in payload["commands"]
        if command["function"] == "spatial_variable_genes"
    ]
    assert len(svg_commands) == 8
    assert all(command["status"] == "explicit_scorer_inputs" for command in svg_commands)
    assert all(command["resolved_input_count"] == 1 for command in svg_commands)


def test_scorer_input_audit_marks_sdd_metric_support_as_partial():
    payload = build_scorer_input_audit(
        execution_manifest=_execution_manifest(),
        scorer_preflight=_scorer_preflight(),
    ).to_dict()

    sdd_commands = [
        command
        for command in payload["commands"]
        if command["function"] == "spatial_domain_detection"
    ]
    assert len(sdd_commands) == 8
    # Partial: the scorer-preflight fixture (68e0a7f) supports the DLPFC-12
    # crossbenchmark metrics; the iSTBench block-F targets are a separate axis.
    support = {
        command["leaderboard_id"]: command["scorer_support_status"] for command in sdd_commands
    }
    assert support == {
        "sdd_dlpfc_12_slices_crossbenchmark": "supported",
        "sdd_istbench_dlpfc_block_f": "unsupported",
    }
    assert all(command["status"] == "explicit_scorer_inputs" for command in sdd_commands)
    assert all(command["missing_required_keys"] == [] for command in sdd_commands)


def test_build_agent_runtime_scorer_input_audit_script(tmp_path):
    out = tmp_path / "scorer_input_audit.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(EXECUTION),
            "--scorer-preflight",
            str(SCORER_PREFLIGHT),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "audit_status=passed" in result.stdout
    assert payload["schema_version"] == SCORER_INPUT_AUDIT_SCHEMA_VERSION
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
