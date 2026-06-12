import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.partial_run_readiness import (
    PARTIAL_RUN_READINESS_SCHEMA_VERSION,
    build_partial_run_readiness_preview,
)


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
PREFLIGHT = ROOT / "agent_runtime_real_run_preflight_gate.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_partial_run_readiness.py")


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


def test_partial_run_readiness_current_retained_preflight_is_not_runnable():
    payload = build_partial_run_readiness_preview(
        execution_manifest=_execution_manifest(),
        preflight_gate=_preflight_gate(user_confirmed=False),
    ).to_dict()

    assert payload["schema_version"] == PARTIAL_RUN_READINESS_SCHEMA_VERSION
    assert payload["preview_status"] == "blocked_without_user_confirmation"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["runnable_task_count"] == 0
    assert payload["runnable_command_count"] == 0
    assert payload["skipped_task_count"] == all_leaderboard_count()
    assert payload["blocker_counts"]["missing_user_confirmation"] == 1


def test_partial_run_readiness_confirmed_preflight_identifies_9_runnable_scopes():
    payload = build_partial_run_readiness_preview(
        execution_manifest=_execution_manifest(),
        preflight_gate=_preflight_gate(user_confirmed=True),
    ).to_dict()

    assert payload["preview_status"] == "partial_run_ready"
    assert payload["formal_full_set_allowed"] is False
    assert payload["any_task_runnable"] is True
    assert payload["runnable_task_count"] == 9
    assert payload["runnable_command_count"] == 36
    assert payload["skipped_task_count"] == 1
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    assert by_id["deconv_merfish_figure3b"]["preview_action"] == "skip_blocked"
    assert by_id["cci_mosta_s37b_detail"]["preview_action"] == "run_when_confirmed"
    assert all(
        task["preview_action"] == "run_when_confirmed"
        for task in payload["tasks"]
        if task["manifest_status"] == "planned"
    )


def test_partial_run_readiness_blocks_dependency_audit_errors():
    preflight = _preflight_gate(user_confirmed=True)
    preflight["artifact_dependency_error_counts"] = {"schema_mismatch": 1}

    payload = build_partial_run_readiness_preview(
        execution_manifest=_execution_manifest(),
        preflight_gate=preflight,
    ).to_dict()

    assert payload["preview_status"] == "blocked_dependency_audit"
    assert payload["runnable_task_count"] == 0
    assert payload["runnable_command_count"] == 0
    assert payload["blocker_counts"]["artifact_dependency_audit_error"] == 1


def test_build_agent_runtime_partial_run_readiness_script(tmp_path):
    out = tmp_path / "partial_run_readiness.json"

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
    assert "preview_status=blocked_without_user_confirmation" in result.stdout
    assert payload["schema_version"] == PARTIAL_RUN_READINESS_SCHEMA_VERSION
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
