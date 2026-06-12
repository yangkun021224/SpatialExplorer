import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.partial_run_command_audit import (
    PARTIAL_RUN_COMMAND_AUDIT_SCHEMA_VERSION,
    build_partial_run_command_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
PREFLIGHT = ROOT / "agent_runtime_real_run_preflight_gate.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_partial_run_command_audit.py")


def _execution_manifest() -> dict:
    return json.loads(EXECUTION.read_text(encoding="utf-8"))


def _preflight_gate(*, user_confirmed: bool = False) -> dict:
    payload = json.loads(PREFLIGHT.read_text(encoding="utf-8"))
    if not user_confirmed:
        return payload
    payload["user_confirmed"] = True
    payload["global_blockers"] = []
    payload["blocker_counts"] = {
        "task_blocked": 1,
    }
    payload["any_task_runnable"] = True
    for task in payload["tasks"]:
        if task["manifest_status"] == "planned":
            task["real_run_allowed"] = True
    return payload


def test_partial_run_command_audit_retained_preflight_has_no_runnable_commands():
    payload = build_partial_run_command_audit(
        execution_manifest=_execution_manifest(),
        preflight_gate=_preflight_gate(user_confirmed=False),
    ).to_dict()

    assert payload["schema_version"] == PARTIAL_RUN_COMMAND_AUDIT_SCHEMA_VERSION
    assert payload["audit_status"] == "blocked_no_runnable_commands"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["runnable_task_count"] == 0
    assert payload["audited_command_count"] == 0
    assert payload["error_counts"] == {}


def test_partial_run_command_audit_confirmed_preflight_audits_36_commands():
    payload = build_partial_run_command_audit(
        execution_manifest=_execution_manifest(),
        preflight_gate=_preflight_gate(user_confirmed=True),
    ).to_dict()

    assert payload["audit_status"] in {"passed", "warning"}
    assert payload["runnable_task_count"] == 9
    assert payload["audited_command_count"] == 36
    assert payload["error_counts"] == {}
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    assert by_id["deconv_merfish_figure3b"]["audit_action"] == "skip_preflight_blocked"
    assert by_id["cci_mosta_s37b_detail"]["audit_action"] == "audit_commands"
    first_command = next(
        command
        for task in payload["tasks"]
        for command in task["commands"]
        if task["leaderboard_id"] == "svg_01_10x_visium_mouse_brain"
    )
    assert first_command["runner_script_exists"] is True
    assert first_command["out_dir_is_safe"] is True
    assert first_command["expected_artifact_count"] >= 2


def test_partial_run_command_audit_detects_unsafe_runner_script():
    manifest = _execution_manifest()
    manifest["tasks"][0]["planned_commands"][0]["runner_script"] = "scripts/not_registered.py"
    manifest["tasks"][0]["planned_commands"][0]["command_argv"][1] = "scripts/not_registered.py"

    payload = build_partial_run_command_audit(
        execution_manifest=manifest,
        preflight_gate=_preflight_gate(user_confirmed=True),
    ).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["error_counts"]["unregistered_runner_script"] == 1


def test_build_agent_runtime_partial_run_command_audit_script(tmp_path):
    out = tmp_path / "partial_run_command_audit.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(EXECUTION),
            "--preflight",
            str(PREFLIGHT),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "audit_status=blocked_no_runnable_commands" in result.stdout
    assert payload["schema_version"] == PARTIAL_RUN_COMMAND_AUDIT_SCHEMA_VERSION
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
