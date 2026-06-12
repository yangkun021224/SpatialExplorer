import pytest

from spatial_explorer.agent_runtime.task_contract import (
    AgentRuntimeDryRunPlan,
    CandidateToolPlan,
    FunctionTaskContract,
    MetricTarget,
    RequiredArtifact,
)


def _metric() -> MetricTarget:
    return MetricTarget(
        name="ARI",
        direction="higher",
        paper_best_method="GraphST",
        paper_best_value=0.55,
        target_id="target_ari",
    )


def _artifact() -> RequiredArtifact:
    return RequiredArtifact(
        artifact_type="prediction",
        relative_path="csv/graphst_domains.csv",
        required=True,
        validator="sdd_domain_labels",
    )


def test_function_task_contract_serializes_canonical_fields():
    task = FunctionTaskContract(
        leaderboard_id="sdd_demo",
        function="svg_detection",
        dataset_filter={"dataset_id": "demo"},
        target_file="data/datasets/targets/sdd/sdd_target_to_beat.csv",
        metrics=[_metric()],
        required_artifacts=[_artifact()],
        candidate_tools=[
            CandidateToolPlan(
                tool_id="graphst",
                rank=1,
                selection_reason="candidate from dry-run policy",
                expected_artifacts=["csv/graphst_domains.csv"],
            )
        ],
        fresh_execution_status="planned",
        claim_boundary="dry-run only",
    )

    payload = task.to_dict()

    assert payload["schema_version"] == "function_task_contract.v1"
    assert payload["leaderboard_id"] == "sdd_demo"
    assert payload["function"] == "spatial_variable_genes"
    assert payload["registry_category"] == "svg_detection"
    assert payload["runtime_skill_category"] == "spatial_variable_genes"
    assert payload["metrics"][0]["name"] == "ARI"
    assert payload["candidate_tools"][0]["tool_id"] == "graphst"
    assert payload["candidate_tools"][0]["runtime_tool_id"] == "graphst"
    assert payload["fresh_execution_status"] == "planned"
    assert payload["executes_tools"] is False


def test_function_task_contract_rejects_incomplete_tasks():
    with pytest.raises(ValueError, match="leaderboard_id"):
        FunctionTaskContract(
            leaderboard_id="",
            function="spatial_domain_detection",
            metrics=[_metric()],
            required_artifacts=[_artifact()],
            candidate_tools=[],
        )

    with pytest.raises(ValueError, match="metrics"):
        FunctionTaskContract(
            leaderboard_id="sdd_demo",
            function="spatial_domain_detection",
            metrics=[],
            required_artifacts=[_artifact()],
            candidate_tools=[],
        )


def test_dry_run_plan_summarizes_task_status_counts():
    blocked = FunctionTaskContract(
        leaderboard_id="deconv_merfish",
        function="deconvolution",
        metrics=[MetricTarget(name="JSD", direction="lower")],
        required_artifacts=[
            RequiredArtifact(
                artifact_type="ground_truth",
                relative_path="simMERFISH_20.RDS",
                required=True,
                validator="spot_level_composition_gt",
            )
        ],
        candidate_tools=[],
        fresh_execution_status="blocked",
        blockers=["missing spot-level composition ground truth"],
    )
    plan = AgentRuntimeDryRunPlan(tasks=[blocked])

    payload = plan.to_dict()

    assert payload["schema_version"] == "agent_runtime_dry_run_plan.v1"
    assert payload["task_count"] == 1
    assert payload["status_counts"] == {"blocked": 1}
    assert payload["tasks"][0]["blockers"] == ["missing spot-level composition ground truth"]
