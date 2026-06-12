import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.real_run_readiness_handoff import (
    REAL_RUN_READINESS_HANDOFF_SCHEMA_VERSION,
    build_real_run_readiness_handoff,
    render_real_run_readiness_handoff_markdown,
)


ROOT = Path("docs/leaderboard10_20260609")
SCRIPT = Path("scripts/build_agent_runtime_real_run_readiness_handoff.py")


def _load(name: str) -> dict:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def _handoff() -> dict:
    return build_real_run_readiness_handoff(
        manifest=_load("leaderboard10_manifest.v1.json"),
        selection_report=_load("agent_runtime_selection_report.v1.json"),
        readiness_report=_load("agent_runtime_readiness_report.v1.json"),
        execution_manifest=_load("agent_runtime_execution_manifest.v1.json"),
        scoring_gate=_load("agent_runtime_scoring_arbitration_gate.v1.json"),
        scorer_preflight=_load("agent_runtime_scorer_preflight.v1.json"),
        scorer_input_audit=_load("agent_runtime_scorer_input_audit.v1.json"),
        scorer_input_resolution_audit=_load(
            "agent_runtime_scorer_input_resolution_audit.v1.json"
        ),
        scorer_input_mapping_gate=_load("agent_runtime_scorer_input_mapping_gate.v1.json"),
        consistency_audit=_load("agent_runtime_consistency_audit.v1.json"),
        artifact_dependency_audit=_load("agent_runtime_artifact_dependency_audit.v1.json"),
        preflight_gate=_load("agent_runtime_real_run_preflight_gate.v1.json"),
        partial_run_readiness=_load("agent_runtime_partial_run_readiness.v1.json"),
        partial_run_command_audit=_load("agent_runtime_partial_run_command_audit.v1.json"),
        cci_scope_resolution_audit=_load("agent_runtime_cci_scope_resolution_audit.v1.json"),
    )


def test_handoff_summarizes_current_machine_readiness_without_execution():
    payload = _handoff()

    assert payload["schema_version"] == REAL_RUN_READINESS_HANDOFF_SCHEMA_VERSION
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["leaderboard_count"] == all_leaderboard_count()
    assert payload["active_leaderboard_count"] == 9
    assert payload["excluded_leaderboard_count"] == 1
    assert payload["planned_task_count"] == 9
    assert payload["blocked_task_count"] == 1
    assert payload["needs_resource_review_task_count"] == 0
    assert payload["planned_command_count"] == 36
    assert payload["explicit_scorer_input_count"] == 36
    assert payload["scorer_input_command_count"] == 36
    assert payload["mapping_gate_status"] == "apply_ready"
    assert payload["cci_scope_status"] == "scope_aligned"
    assert payload["consistency_audit_status"] == "passed"
    assert payload["artifact_dependency_audit_status"] == "passed"
    assert payload["real_run_allowed"] is False
    assert payload["any_task_runnable_without_confirmation"] is False
    assert payload["confirmation_required"] is True
    assert payload["unsupported_metric_warning_count"] == 4

    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    assert by_id["deconv_merfish_figure3b"]["start_status"] == "blocked"
    assert by_id["deconv_merfish_figure3b"]["scope_status"] == "excluded"
    assert by_id["deconv_merfish_figure3b"]["display_start_status"] == "excluded_historical"
    assert "simMERFISH_20.RDS" in by_id["deconv_merfish_figure3b"]["required_external_resources"][0]
    assert by_id["cci_mosta_s37b_detail"]["start_status"] == "planned"
    assert by_id["cci_mosta_s37b_detail"]["command_count"] == 4


def test_handoff_markdown_uses_current_counts_and_warns_not_to_run_full10():
    markdown = render_real_run_readiness_handoff_markdown(_handoff())

    assert "Active scope: 9 planned leaderboards" in markdown
    assert "Startable active scope after explicit confirmation: 9/9" in markdown
    assert "Retained historical blocked/excluded scopes: 1" in markdown
    assert "36 planned commands" in markdown
    assert "36/36 explicit scorer inputs" in markdown
    assert "Do not run the formal active 9 leaderboard validations" in markdown
    assert "deconv_merfish_figure3b" in markdown
    assert "excluded from Active9" in markdown
    assert "simMERFISH_20.RDS" in markdown
    assert "gtSpotTopics" in markdown
    assert "unsupported paper metrics" in markdown
    assert "needs_resource_review=0" in markdown


def test_build_agent_runtime_real_run_readiness_handoff_script(tmp_path):
    out_json = tmp_path / "handoff.json"
    out_md = tmp_path / "handoff.md"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--root-dir",
            str(ROOT),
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
    assert "planned=9 blocked=1 commands=36" in result.stdout
    assert payload["schema_version"] == REAL_RUN_READINESS_HANDOFF_SCHEMA_VERSION
    assert "36/36 explicit scorer inputs" in markdown
    assert "Startable active scope after explicit confirmation: 9/9" in markdown
    assert payload["executes_tools"] is False
