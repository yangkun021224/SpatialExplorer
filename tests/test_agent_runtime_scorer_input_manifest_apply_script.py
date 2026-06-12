import json
import subprocess
from pathlib import Path


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
MAPPING_PREVIEW = ROOT / "agent_runtime_scorer_input_manifest_mapping_preview.v1.json"
MAPPING_GATE = ROOT / "agent_runtime_scorer_input_mapping_gate.v1.json"
SCRIPT = Path("scripts/apply_agent_runtime_scorer_input_manifest_mapping.py")


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _clear_non_svg_scorer_inputs(manifest: dict) -> dict:
    for task in manifest["tasks"]:
        for command in task.get("planned_commands") or []:
            if command.get("function") != "spatial_variable_genes":
                command["scorer_inputs"] = {}
    return manifest


def test_apply_scorer_input_mapping_script_updates_manifest_when_gate_allows(tmp_path):
    execution = tmp_path / "execution_manifest.json"
    out = tmp_path / "patched_manifest.json"
    _write_json(
        execution,
        _clear_non_svg_scorer_inputs(json.loads(EXECUTION.read_text(encoding="utf-8"))),
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(execution),
            "--mapping-preview",
            str(MAPPING_PREVIEW),
            "--mapping-gate",
            str(MAPPING_GATE),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    commands = [
        command
        for task in payload["tasks"]
        for command in task.get("planned_commands") or []
    ]
    assert "applied_scorer_inputs=36" in result.stdout
    assert payload["schema_version"] == "agent_runtime_execution_manifest.v1"
    assert all(command.get("scorer_inputs") for command in commands)
    assert sum(1 for command in commands if "truth_json" in command["scorer_inputs"]) == 8
    assert sum(1 for command in commands if "truth_csv" in command["scorer_inputs"]) == 28
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False


def test_apply_scorer_input_mapping_script_refuses_blocked_gate(tmp_path):
    gate = json.loads(MAPPING_GATE.read_text(encoding="utf-8"))
    gate["apply_allowed"] = False
    gate["gate_status"] = "blocked"
    gate_path = tmp_path / "blocked_gate.json"
    out = tmp_path / "patched_manifest.json"
    _write_json(gate_path, gate)

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(EXECUTION),
            "--mapping-preview",
            str(MAPPING_PREVIEW),
            "--mapping-gate",
            str(gate_path),
            "--out",
            str(out),
        ],
        check=False,
        text=True,
        capture_output=True,
    )

    assert result.returncode != 0
    assert "mapping gate does not allow apply" in result.stderr
    assert not out.exists()
