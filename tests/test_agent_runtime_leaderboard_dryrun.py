from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count
import json

from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    CONTRACT_RUNNER_TOOL_CHOICES,
    build_leaderboard10_dry_run_plan,
)
from spatial_explorer.agent_runtime.fresh_execution_status import (
    resolve_fresh_execution_status,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
TOOLS_JSON = Path("src/spatial_explorer/tool_registry/tools.json")


def test_build_leaderboard10_dry_run_plan_uses_real_manifest():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    payload = plan.to_dict()

    assert payload["schema_version"] == "agent_runtime_dry_run_plan.v1"
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["executes_tools"] is False
    assert {task["function"] for task in payload["tasks"]} == {
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "cell_communication",
    }


def test_dry_run_tasks_have_metrics_artifacts_candidates_and_boundaries():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)

    for task in plan.tasks:
        payload = task.to_dict()
        assert payload["metrics"], payload["leaderboard_id"]
        assert payload["required_artifacts"], payload["leaderboard_id"]
        assert payload["claim_boundary"], payload["leaderboard_id"]
        assert payload["fresh_execution_status"] in {
            "planned",
            "needs_resource_review",
            "blocked",
        }
        if payload["fresh_execution_status"] == "planned":
            assert 1 <= len(payload["candidate_tools"]) <= 4


def test_unrun_leaderboards_are_promoted_only_when_paper_aligned_resources_exist():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    by_id = {task.leaderboard_id: task.to_dict() for task in plan.tasks}

    merfish = by_id["deconv_merfish_figure3b"]
    assert merfish["fresh_execution_status"] == "blocked"
    assert any("ground truth" in item.lower() or "gt" in item.lower() for item in merfish["blockers"])
    assert merfish["candidate_tools"] == []

    mosta = by_id["cci_mosta_s37b_detail"]
    assert mosta["fresh_execution_status"] == "planned"
    assert any("fresh" in item.lower() for item in mosta["blockers"])
    assert 1 <= len(mosta["candidate_tools"]) <= 4


def test_fresh_execution_status_does_not_block_from_paper_or_prior_result_text():
    clean = {
        "leaderboard_id": "synthetic_deconv",
        "function": "deconvolution",
        "agent_status": "",
        "claim_boundary": "fresh top-N rerun required",
        "target_filter": {"dataset_scope": "seqFISH+ 10000 genes"},
        "target_summary": {"metrics": {"JSD": 1, "RMSE": 1}},
    }
    poisoned = {
        **clean,
        "paper_best": [
            {
                "metric": "JSD",
                "method": "PaperWinner",
                "target_value": 0.01,
                "note": "mentions missing_gt and gtSpotTopics but is not a gate",
            }
        ],
        "agent_result_summary": {
            "old_blocker": "previous run mentioned gtSpotTopics/missing_gt",
        },
    }

    assert resolve_fresh_execution_status(poisoned) == resolve_fresh_execution_status(clean)


def test_dry_run_plan_does_not_claim_retained_metrics_are_fresh_runs():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)

    for task in plan.tasks:
        payload = task.to_dict()
        assert payload["fresh_execution_status"] != "already_run_partial_metrics"
        assert payload["source_agent_status"]
        assert payload["executes_tools"] is False


def test_candidate_tools_are_resolvable_by_registry_or_contract_runner():
    registry_ids = {
        tool["id"].lower()
        for tool in json.loads(TOOLS_JSON.read_text(encoding="utf-8"))["tools"]
    }
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)

    for task in plan.tasks:
        allowed_runner_ids = CONTRACT_RUNNER_TOOL_CHOICES[task.function]
        for candidate in task.candidate_tools:
            payload = candidate.to_dict()
            assert payload["runtime_tool_id"]
            assert (
                payload["tool_id"] in registry_ids
                or payload["tool_id"] in allowed_runner_ids
            ), payload
            if payload["tool_id"] not in registry_ids:
                assert payload["registry_tool_id"] in {"", None} or payload[
                    "registry_tool_id"
                ] in registry_ids
                assert payload["execution_route"] == "agent_function_contract"


def test_dry_run_candidate_tools_carry_selection_capability_audit():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    by_id = {task.leaderboard_id: task.to_dict() for task in plan.tasks}

    graphst = by_id["sdd_dlpfc_12_slices_crossbenchmark"]["candidate_tools"][0]
    assert graphst["selection_basis"] == "static_prior_with_capability_audit"
    assert graphst["capability_audit"]["registry_tool_found"] is True
    assert graphst["capability_audit"]["has_data_feature_match"] is True
    assert graphst["capability_audit"]["runner_available"] is True
