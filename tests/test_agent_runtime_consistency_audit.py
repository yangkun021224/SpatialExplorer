import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.consistency_audit import (
    build_runtime_consistency_audit,
)


ROOT = Path("docs/leaderboard10_20260609")
ARTIFACTS = {
    "selection": ROOT / "agent_runtime_selection_report.v1.json",
    "dry_run": ROOT / "agent_runtime_dry_run_plan.v1.json",
    "readiness": ROOT / "agent_runtime_readiness_report.v1.json",
    "execution": ROOT / "agent_runtime_execution_manifest.v1.json",
    "scoring_gate": ROOT / "agent_runtime_scoring_arbitration_gate.v1.json",
    "scorer_preflight": ROOT / "agent_runtime_scorer_preflight.v1.json",
}
HYBRID_POLICY_SPEC = ROOT / "agent_runtime_selection_hybrid_policy_spec.v1.json"


def _load_artifacts():
    return {
        name: json.loads(path.read_text(encoding="utf-8"))
        for name, path in ARTIFACTS.items()
    }


def _load_artifacts_with_policy_spec():
    artifacts = _load_artifacts()
    artifacts["hybrid_policy_spec"] = json.loads(
        HYBRID_POLICY_SPEC.read_text(encoding="utf-8")
    )
    return artifacts


def test_runtime_consistency_audit_passes_current_no_execution_artifacts():
    payload = build_runtime_consistency_audit(
        _load_artifacts_with_policy_spec(),
        source_paths={
            **{name: path.as_posix() for name, path in ARTIFACTS.items()},
            "hybrid_policy_spec": HYBRID_POLICY_SPEC.as_posix(),
        },
    ).to_dict()

    assert payload["schema_version"] == "agent_runtime_consistency_audit.v1"
    assert payload["audit_status"] == "passed"
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["status_counts"] == {
        "blocked": 1,
        "planned": 9,
    }
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    # The scorer-preflight fixture restored in 68e0a7f marks
    # sdd_dlpfc_12_slices_crossbenchmark supported (0 unsupported metrics), so two
    # tasks still carry unsupported targets: sdd_istbench_dlpfc_block_f and cci_dlpfc_s36b.
    assert payload["issue_counts"] == {"unsupported_metric": 2}


def test_runtime_consistency_audit_checks_selection_rebuild_guard_against_policy_spec():
    artifacts = _load_artifacts_with_policy_spec()

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "passed"
    assert "selection_rebuild_guard_mismatch" not in payload["issue_counts"]


def test_runtime_consistency_audit_detects_selection_rebuild_guard_mismatch():
    artifacts = _load_artifacts_with_policy_spec()
    artifacts["selection"] = json.loads(json.dumps(artifacts["selection"]))
    artifacts["selection"]["selection_rebuild_guard"]["hybrid_policy_spec_status"] = (
        "active_policy_ready"
    )

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["selection_rebuild_guard_mismatch"] == 1
    assert any(
        issue["issue_type"] == "selection_rebuild_guard_mismatch"
        and issue["layer"] == "selection"
        for issue in payload["global_issues"]
    )


def test_runtime_consistency_audit_detects_hybrid_policy_spec_execution_flag():
    artifacts = _load_artifacts_with_policy_spec()
    artifacts["hybrid_policy_spec"] = json.loads(json.dumps(artifacts["hybrid_policy_spec"]))
    artifacts["hybrid_policy_spec"]["would_update_selection"] = True

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["execution_flag_violation"] >= 1


def test_runtime_consistency_audit_checks_task_identity_across_layers():
    payload = build_runtime_consistency_audit(_load_artifacts()).to_dict()

    for task in payload["tasks"]:
        assert task["layer_presence"] == {
            "selection": True,
            "dry_run": True,
            "readiness": True,
            "execution": True,
            "scoring_gate": True,
            "scorer_preflight": True,
        }
        assert task["status"] in {
            "planned",
            "blocked",
            "needs_resource_review",
        }
        if task["issues"]:
            assert [
                issue["issue_type"]
                for issue in task["issues"]
            ] == ["unsupported_metric"]
            assert task["issues"][0]["severity"] == "warning"
        else:
            assert task["issues"] == []


def test_runtime_consistency_audit_detects_status_mismatch():
    artifacts = _load_artifacts()
    artifacts["execution"] = json.loads(json.dumps(artifacts["execution"]))
    artifacts["execution"]["tasks"][0]["manifest_status"] = "blocked"

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["status_mismatch"] >= 1
    assert any(
        issue["issue_type"] == "status_mismatch"
        for task in payload["tasks"]
        for issue in task["issues"]
    )


def test_runtime_consistency_audit_detects_execution_flag_violation():
    artifacts = _load_artifacts()
    artifacts["scoring_gate"] = json.loads(json.dumps(artifacts["scoring_gate"]))
    artifacts["scoring_gate"]["would_score"] = True

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["execution_flag_violation"] >= 1


def test_runtime_consistency_audit_warns_on_unsupported_scorer_preflight_metric():
    artifacts = _load_artifacts()
    artifacts["scorer_preflight"] = json.loads(json.dumps(artifacts["scorer_preflight"]))
    artifacts["scorer_preflight"]["tasks"][0]["support_status"] = "unsupported"
    artifacts["scorer_preflight"]["tasks"][0]["unsupported_metric_count"] = 1

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "passed"
    assert payload["issue_counts"]["unsupported_metric"] >= 1
    assert any(
        issue["issue_type"] == "unsupported_metric"
        and issue["severity"] == "warning"
        for task in payload["tasks"]
        for issue in task["issues"]
    )


def test_runtime_consistency_audit_detects_missing_runtime_tool_id_in_execution_commands():
    artifacts = _load_artifacts()
    artifacts["execution"] = json.loads(json.dumps(artifacts["execution"]))
    first_task = next(
        task for task in artifacts["execution"]["tasks"]
        if task.get("planned_commands")
    )
    first_task["planned_commands"][0].pop("runtime_tool_id", None)

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["missing_runtime_tool_id"] >= 1
    assert any(
        issue["issue_type"] == "missing_runtime_tool_id"
        and issue["layer"] == "execution"
        for task in payload["tasks"]
        for issue in task["issues"]
    )


def test_runtime_consistency_audit_detects_missing_runtime_tool_id_in_scoring_candidates():
    artifacts = _load_artifacts()
    artifacts["scoring_gate"] = json.loads(json.dumps(artifacts["scoring_gate"]))
    first_task = next(
        task for task in artifacts["scoring_gate"]["tasks"]
        if task.get("scoring_candidates")
    )
    first_task["scoring_candidates"][0].pop("runtime_tool_id", None)

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["missing_runtime_tool_id"] >= 1
    assert any(
        issue["issue_type"] == "missing_runtime_tool_id"
        and issue["layer"] == "scoring_gate"
        for task in payload["tasks"]
        for issue in task["issues"]
    )


def test_runtime_consistency_audit_detects_execution_declared_candidate_count_mismatch():
    artifacts = _load_artifacts()
    artifacts["execution"] = json.loads(json.dumps(artifacts["execution"]))
    first_task = next(
        task for task in artifacts["execution"]["tasks"]
        if len(task.get("planned_commands") or []) > 1
    )
    first_task["planned_commands"].pop()

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["declared_candidate_count_mismatch"] >= 1
    assert any(
        issue["issue_type"] == "declared_candidate_count_mismatch"
        and issue["layer"] == "execution"
        for task in payload["tasks"]
        for issue in task["issues"]
    )


def test_runtime_consistency_audit_detects_scoring_declared_candidate_count_mismatch():
    artifacts = _load_artifacts()
    artifacts["scoring_gate"] = json.loads(json.dumps(artifacts["scoring_gate"]))
    first_task = next(
        task for task in artifacts["scoring_gate"]["tasks"]
        if len(task.get("scoring_candidates") or []) > 1
    )
    first_task["scoring_candidates"].pop()

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["declared_candidate_count_mismatch"] >= 1
    assert any(
        issue["issue_type"] == "declared_candidate_count_mismatch"
        and issue["layer"] == "scoring_gate"
        for task in payload["tasks"]
        for issue in task["issues"]
    )


def test_runtime_consistency_audit_detects_candidate_identity_mismatch_between_layers():
    artifacts = _load_artifacts()
    artifacts["scoring_gate"] = json.loads(json.dumps(artifacts["scoring_gate"]))
    first_task = next(
        task for task in artifacts["scoring_gate"]["tasks"]
        if task.get("gate_status") == "planned"
        and task.get("scoring_candidates")
    )
    first_task["scoring_candidates"][0]["runtime_tool_id"] = "wrong_runtime_adapter"

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["candidate_identity_mismatch"] >= 1
    assert any(
        issue["issue_type"] == "candidate_identity_mismatch"
        and issue["layer"] == "scoring_gate"
        for task in payload["tasks"]
        for issue in task["issues"]
    )


def test_runtime_consistency_audit_detects_selection_candidate_identity_drift():
    artifacts = _load_artifacts()
    artifacts["selection"] = json.loads(json.dumps(artifacts["selection"]))
    first_task = next(
        task for task in artifacts["selection"]["tasks"]
        if task.get("fresh_execution_status") == "planned"
        and task.get("candidate_tools")
    )
    first_task["candidate_tools"][0]["runtime_tool_id"] = "wrong_runtime_adapter"

    payload = build_runtime_consistency_audit(artifacts).to_dict()

    assert payload["audit_status"] == "failed"
    assert payload["issue_counts"]["candidate_identity_mismatch"] >= 1
    assert any(
        issue["issue_type"] == "candidate_identity_mismatch"
        and issue["layer"] == "selection"
        for task in payload["tasks"]
        for issue in task["issues"]
    )
