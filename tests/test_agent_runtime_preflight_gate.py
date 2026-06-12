import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.preflight_gate import build_real_run_preflight_gate


ROOT = Path("docs/leaderboard10_20260609")
EXECUTION = ROOT / "agent_runtime_execution_manifest.v1.json"
SCORING = ROOT / "agent_runtime_scoring_arbitration_gate.v1.json"
CONSISTENCY = ROOT / "agent_runtime_consistency_audit.v1.json"
DEPENDENCY_AUDIT = ROOT / "agent_runtime_artifact_dependency_audit.v1.json"


def _payload(*, user_confirmed: bool = False):
    return build_real_run_preflight_gate(
        execution_manifest=json.loads(EXECUTION.read_text(encoding="utf-8")),
        scoring_gate=json.loads(SCORING.read_text(encoding="utf-8")),
        consistency_audit=json.loads(CONSISTENCY.read_text(encoding="utf-8")),
        artifact_dependency_audit=json.loads(
            DEPENDENCY_AUDIT.read_text(encoding="utf-8")
        ),
        user_confirmed=user_confirmed,
    ).to_dict()


def test_preflight_gate_blocks_real_run_without_user_confirmation():
    payload = _payload(user_confirmed=False)

    assert payload["schema_version"] == "agent_runtime_real_run_preflight_gate.v1"
    assert payload["real_run_allowed"] is False
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["status_counts"] == {
        "blocked": 1,
        "planned": 9,
    }
    assert payload["blocker_counts"]["missing_user_confirmation"] == 1
    blocker = next(
        item
        for item in payload["global_blockers"]
        if item["blocker_type"] == "missing_user_confirmation"
    )
    assert "real 9 active leaderboard experiments" in blocker["detail"]
    assert "real 10 leaderboard" not in blocker["detail"]


def test_preflight_gate_has_no_unresolved_inputs_after_adapter_planning():
    payload = _payload(user_confirmed=True)

    assert payload["real_run_allowed"] is False
    assert payload["formal_full_set_allowed"] is False
    assert payload["any_task_runnable"] is True
    assert "needs_runner_adapter" not in payload["blocker_counts"]
    assert "unresolved_required_input" not in payload["blocker_counts"]
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    sdd = by_id["sdd_dlpfc_12_slices_crossbenchmark"]
    assert sdd["manifest_status"] == "planned"
    assert sdd["unresolved_required_inputs"] == []
    assert all(blocker["blocker_type"] != "needs_runner_adapter" for blocker in sdd["blockers"])
    assert all(
        task["real_run_allowed"] is True
        for task in payload["tasks"]
        if task["manifest_status"] == "planned"
    )


def test_preflight_gate_keeps_blocked_tasks_closed_and_mosta_runnable():
    payload = _payload(user_confirmed=True)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    blocked = by_id["deconv_merfish_figure3b"]
    assert blocked["manifest_status"] == "blocked"
    assert blocked["real_run_allowed"] is False
    assert any("ground truth" in item["detail"].lower() for item in blocked["blockers"])

    mosta = by_id["cci_mosta_s37b_detail"]
    assert mosta["manifest_status"] == "planned"
    assert mosta["real_run_allowed"] is True
    assert mosta["blockers"] == []


def test_preflight_gate_preserves_consistency_audit_status():
    payload = _payload(user_confirmed=True)

    assert payload["consistency_audit_status"] == "passed"
    assert payload["artifact_dependency_audit_status"] == "passed"
    assert "consistency_audit_failed" not in payload["blocker_counts"]
    assert "artifact_dependency_audit_failed" not in payload["blocker_counts"]


def test_preflight_gate_blocks_failed_artifact_dependency_audit():
    dependency_audit = json.loads(DEPENDENCY_AUDIT.read_text(encoding="utf-8"))
    dependency_audit["audit_status"] = "failed"

    payload = build_real_run_preflight_gate(
        execution_manifest=json.loads(EXECUTION.read_text(encoding="utf-8")),
        scoring_gate=json.loads(SCORING.read_text(encoding="utf-8")),
        consistency_audit=json.loads(CONSISTENCY.read_text(encoding="utf-8")),
        artifact_dependency_audit=dependency_audit,
        user_confirmed=True,
    ).to_dict()

    assert payload["real_run_allowed"] is False
    assert payload["any_task_runnable"] is False
    assert payload["artifact_dependency_audit_status"] == "failed"
    assert payload["blocker_counts"]["artifact_dependency_audit_failed"] == 1


def test_preflight_gate_blocks_artifact_dependency_audit_errors_even_if_status_is_stale():
    dependency_audit = json.loads(DEPENDENCY_AUDIT.read_text(encoding="utf-8"))
    dependency_audit["audit_status"] = "passed"
    dependency_audit["error_counts"] = {"schema_mismatch": 1}

    payload = build_real_run_preflight_gate(
        execution_manifest=json.loads(EXECUTION.read_text(encoding="utf-8")),
        scoring_gate=json.loads(SCORING.read_text(encoding="utf-8")),
        consistency_audit=json.loads(CONSISTENCY.read_text(encoding="utf-8")),
        artifact_dependency_audit=dependency_audit,
        user_confirmed=True,
    ).to_dict()

    assert payload["real_run_allowed"] is False
    assert payload["any_task_runnable"] is False
    assert payload["artifact_dependency_error_counts"] == {"schema_mismatch": 1}
    assert payload["blocker_counts"]["artifact_dependency_audit_error"] == 1


def test_preflight_gate_can_mark_synthetic_clean_plan_allowed_without_execution():
    payload = build_real_run_preflight_gate(
        execution_manifest={
            "schema_version": "agent_runtime_execution_manifest.v1",
            "executes_tools": False,
            "would_execute": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "function": "spatial_variable_genes",
                    "manifest_status": "planned",
                    "candidate_count": 1,
                    "planned_commands": [
                        {
                            "command_id": "synthetic_clean::01::sparkx",
                            "tool_id": "sparkx",
                            "required_inputs": [
                                {
                                    "name": "h5ad_path",
                                    "status": "resolved",
                                    "required": True,
                                    "value": "data/synthetic.h5ad",
                                }
                            ],
                        }
                    ],
                    "blocked_reasons": [],
                    "executes_tools": False,
                    "would_execute": False,
                }
            ],
        },
        scoring_gate={
            "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "claim_gate": {"claim_ready": False},
                }
            ],
        },
        consistency_audit={
            "schema_version": "agent_runtime_consistency_audit.v1",
            "audit_status": "passed",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "issues": [],
                }
            ],
        },
        user_confirmed=True,
    ).to_dict()

    assert payload["real_run_allowed"] is True
    assert payload["formal_full_set_allowed"] is True
    assert payload["any_task_runnable"] is True
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["blocker_counts"] == {}
    assert payload["tasks"][0]["real_run_allowed"] is True


def test_preflight_gate_ignores_consistency_warnings_for_start_eligibility():
    payload = build_real_run_preflight_gate(
        execution_manifest={
            "schema_version": "agent_runtime_execution_manifest.v1",
            "executes_tools": False,
            "would_execute": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "function": "spatial_variable_genes",
                    "manifest_status": "planned",
                    "candidate_count": 1,
                    "planned_commands": [],
                    "blocked_reasons": [],
                    "executes_tools": False,
                    "would_execute": False,
                }
            ],
        },
        scoring_gate={
            "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "claim_gate": {"claim_ready": False},
                }
            ],
        },
        consistency_audit={
            "schema_version": "agent_runtime_consistency_audit.v1",
            "audit_status": "passed",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "issues": [
                        {
                            "issue_type": "unsupported_metric",
                            "severity": "warning",
                            "detail": "PAS is not scorer-dispatch producible yet",
                        }
                    ],
                }
            ],
        },
        user_confirmed=True,
    ).to_dict()

    assert payload["real_run_allowed"] is True
    assert payload["any_task_runnable"] is True
    assert payload["blocker_counts"] == {}
    assert payload["tasks"][0]["real_run_allowed"] is True


def test_preflight_gate_blocks_consistency_errors_for_start_eligibility():
    payload = build_real_run_preflight_gate(
        execution_manifest={
            "schema_version": "agent_runtime_execution_manifest.v1",
            "executes_tools": False,
            "would_execute": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "function": "spatial_variable_genes",
                    "manifest_status": "planned",
                    "candidate_count": 1,
                    "planned_commands": [],
                    "blocked_reasons": [],
                    "executes_tools": False,
                    "would_execute": False,
                }
            ],
        },
        scoring_gate={
            "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "claim_gate": {"claim_ready": False},
                }
            ],
        },
        consistency_audit={
            "schema_version": "agent_runtime_consistency_audit.v1",
            "audit_status": "passed",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "issues": [
                        {
                            "issue_type": "candidate_identity_mismatch",
                            "severity": "error",
                            "detail": "candidate identities disagree",
                        }
                    ],
                }
            ],
        },
        user_confirmed=True,
    ).to_dict()

    assert payload["real_run_allowed"] is False
    assert payload["any_task_runnable"] is False
    assert payload["blocker_counts"] == {"consistency_audit_issue": 1}
    assert payload["tasks"][0]["real_run_allowed"] is False


def test_preflight_gate_still_requires_user_confirmation_for_clean_plan():
    payload = build_real_run_preflight_gate(
        execution_manifest={
            "schema_version": "agent_runtime_execution_manifest.v1",
            "executes_tools": False,
            "would_execute": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "function": "spatial_variable_genes",
                    "manifest_status": "planned",
                    "candidate_count": 1,
                    "planned_commands": [
                        {
                            "command_id": "synthetic_clean::01::sparkx",
                            "tool_id": "sparkx",
                            "required_inputs": [
                                {
                                    "name": "h5ad_path",
                                    "status": "resolved",
                                    "required": True,
                                    "value": "data/synthetic.h5ad",
                                }
                            ],
                        }
                    ],
                    "blocked_reasons": [],
                    "executes_tools": False,
                    "would_execute": False,
                }
            ],
        },
        scoring_gate={
            "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "claim_gate": {"claim_ready": False},
                }
            ],
        },
        consistency_audit={
            "schema_version": "agent_runtime_consistency_audit.v1",
            "audit_status": "passed",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [
                {
                    "leaderboard_id": "synthetic_clean",
                    "issues": [],
                }
            ],
        },
        user_confirmed=False,
    ).to_dict()

    assert payload["real_run_allowed"] is False
    assert payload["formal_full_set_allowed"] is False
    assert payload["any_task_runnable"] is False
    assert payload["blocker_counts"] == {"missing_user_confirmation": 1}
    assert payload["tasks"][0]["real_run_allowed"] is True


def test_preflight_gate_blocks_schema_mismatch_without_execution():
    payload = build_real_run_preflight_gate(
        execution_manifest={
            "schema_version": "wrong",
            "executes_tools": False,
            "would_execute": False,
            "tasks": [],
        },
        scoring_gate={
            "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [],
        },
        consistency_audit={
            "schema_version": "agent_runtime_consistency_audit.v1",
            "audit_status": "passed",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [],
        },
        user_confirmed=True,
    ).to_dict()

    assert payload["real_run_allowed"] is False
    assert payload["formal_full_set_allowed"] is False
    assert payload["any_task_runnable"] is False
    assert payload["blocker_counts"] == {"schema_mismatch": 1}


def test_preflight_gate_blocks_would_update_selection_flag_without_execution():
    payload = build_real_run_preflight_gate(
        execution_manifest={
            "schema_version": "agent_runtime_execution_manifest.v1",
            "executes_tools": False,
            "would_execute": False,
            "would_update_selection": True,
            "tasks": [],
        },
        scoring_gate={
            "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [],
        },
        consistency_audit={
            "schema_version": "agent_runtime_consistency_audit.v1",
            "audit_status": "passed",
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
            "tasks": [],
        },
        user_confirmed=True,
    ).to_dict()

    assert payload["real_run_allowed"] is False
    assert payload["formal_full_set_allowed"] is False
    assert payload["any_task_runnable"] is False
    assert payload["blocker_counts"] == {"execution_flag_violation": 1}
