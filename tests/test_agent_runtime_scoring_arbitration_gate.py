import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.scoring_arbitration_gate import (
    build_scoring_arbitration_gate,
)


EXECUTION_MANIFEST = Path(
    "docs/leaderboard10_20260609/agent_runtime_execution_manifest.v1.json"
)


def _payload():
    manifest = json.loads(EXECUTION_MANIFEST.read_text(encoding="utf-8"))
    return build_scoring_arbitration_gate(manifest).to_dict()


def test_scoring_gate_covers_ten_tasks_without_execution_or_scoring():
    payload = _payload()

    assert payload["schema_version"] == "agent_runtime_scoring_arbitration_gate.v1"
    assert payload["generated_from"] == EXECUTION_MANIFEST.as_posix()
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["status_counts"] == {
        "blocked": 1,
        "planned": 9,
    }
    assert all(task["executes_tools"] is False for task in payload["tasks"])
    assert all(task["would_execute"] is False for task in payload["tasks"])
    assert all(task["would_score"] is False for task in payload["tasks"])


def test_planned_scoring_gate_declares_scorer_metrics_validators_and_claim_gate():
    payload = _payload()

    for task in payload["tasks"]:
        if task["gate_status"] != "planned":
            continue
        assert task["scorer"]["scorer_id"], task["leaderboard_id"]
        assert task["scorer"]["metric_targets"], task["leaderboard_id"]
        assert task["scorer"]["metric_name_priority_order"], task["leaderboard_id"]
        assert all(
            metric["direction"] in {"higher", "lower", "unknown"}
            for metric in task["scorer"]["metric_targets"]
        )
        assert task["required_validators"], task["leaderboard_id"]
        assert task["arbitration_rule"]["strategy"] == "best_validated_top_n_candidate"
        assert task["arbitration_rule"]["candidate_scope"] == "planned_top_n_tools"
        assert task["arbitration_rule"]["tie_breakers"] == [
            "metric_priority_order",
            "selector_rank",
            "tool_id",
        ]
        assert task["claim_gate"]["claim_ready"] is False
        required = {item["requirement_id"] for item in task["claim_gate"]["requirements"]}
        assert {
            "fresh_agent_execution_completed",
            "all_required_artifacts_validated",
            "paper_aligned_metrics_scored",
            "same_dataset_scope_as_paper_target",
            "top_n_arbitration_completed",
        }.issubset(required)
        assert len(task["scoring_candidates"]) == task["candidate_count"]
        for candidate in task["scoring_candidates"]:
            assert candidate["would_execute"] is False
            assert candidate["would_score"] is False
            assert candidate["executes_tools"] is False
            assert candidate["source_command_id"]
            assert candidate["expected_metric_json"].endswith("/metrics.json")
            assert candidate["expected_artifact_validation_json"].endswith(
                "/artifact_validation.v1.json"
            )


def test_blocked_tasks_preserve_reasons_and_mosta_has_scoring_candidates():
    payload = _payload()
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    blocked = by_id["deconv_merfish_figure3b"]
    assert blocked["gate_status"] == "blocked"
    assert blocked["scoring_candidates"] == []
    assert blocked["claim_gate"]["claim_ready"] is False
    assert any("ground truth" in item.lower() for item in blocked["blocked_reasons"])

    mosta = by_id["cci_mosta_s37b_detail"]
    assert mosta["gate_status"] == "planned"
    assert len(mosta["scoring_candidates"]) == 4
    assert mosta["candidate_count"] == 4
    assert mosta["claim_gate"]["claim_ready"] is False
    assert mosta["blocked_reasons"]
    assert any("fresh" in item.lower() for item in mosta["blocked_reasons"])

    sdd = by_id["sdd_dlpfc_12_slices_crossbenchmark"]
    assert sdd["gate_status"] == "planned"
    assert len(sdd["scoring_candidates"]) == 4
    assert sdd["candidate_count"] == 4
    assert sdd["blocked_reasons"]


def test_scorer_ids_are_function_specific():
    payload = _payload()
    scorer_by_function = {
        task["function"]: task["scorer"]["scorer_id"]
        for task in payload["tasks"]
        if task["gate_status"] == "planned"
    }

    assert scorer_by_function == {
        "spatial_domain_detection": "sdd_paper_metric_scorer",
        "spatial_variable_genes": "svg_paper_metric_scorer",
        "cell_type_annotation": "cell_type_accuracy_scorer",
        "deconvolution": "deconvolution_jsd_rmse_scorer",
        "cell_communication": "cci_f1_precision_recall_scorer",
    }


def test_sdd_multislice_adapter_commands_are_scoring_candidates():
    payload = _payload()
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    sdd = by_id["sdd_istbench_dlpfc_block_f"]

    assert sdd["gate_status"] == "planned"
    assert sdd["scorer"]["scorer_id"] == "sdd_paper_metric_scorer"
    assert len(sdd["scoring_candidates"]) == 4
    first = sdd["scoring_candidates"][0]
    assert first["source_command_id"] == "sdd_istbench_dlpfc_block_f::01::graphst"
    assert first["expected_contract_json"].endswith(
        "sdd_istbench_dlpfc_block_f/rank01_graphst/agent_function_result_contract.v1.json"
    )
    assert first["expected_metric_json"].endswith(
        "sdd_istbench_dlpfc_block_f/rank01_graphst/metrics.json"
    )
    assert first["expected_artifact_validation_json"].endswith(
        "sdd_istbench_dlpfc_block_f/rank01_graphst/artifact_validation.v1.json"
    )


def test_scoring_candidates_preserve_runtime_tool_ids_from_execution_manifest():
    manifest = {
        "schema_version": "agent_runtime_execution_manifest.v1",
        "would_execute": False,
        "would_score": False,
        "executes_tools": False,
        "tasks": [
            {
                "leaderboard_id": "pathway_policy_runtime_smoke",
                "function": "spatial_variable_genes",
                "manifest_status": "planned",
                "fresh_execution_status": "pending_future_execution",
                "readiness_status": "ready",
                "candidate_count": 1,
                "would_execute": False,
                "would_score": False,
                "executes_tools": False,
                "blocked_reasons": [],
                "planned_commands": [
                    {
                        "command_id": "pathway_policy_runtime_smoke::01::sparkx_policy",
                        "function": "spatial_variable_genes",
                        "leaderboard_id": "pathway_policy_runtime_smoke",
                        "tool_id": "sparkx_policy",
                        "runtime_tool_id": "sparkx_runtime_adapter",
                        "rank": 1,
                        "out_dir": "outputs/pathway_policy_runtime_smoke/rank01_sparkx_policy",
                        "output_contract": "agent_function_result_contract.v1.json",
                        "validators": [{"name": "metrics_json_exists"}],
                        "metric_targets": [
                            {
                                "target_id": "auprc",
                                "name": "auprc",
                                "direction": "higher",
                            }
                        ],
                        "expected_artifacts": [],
                        "would_execute": False,
                        "would_score": False,
                        "executes_tools": False,
                    }
                ],
            }
        ],
    }

    payload = build_scoring_arbitration_gate(manifest).to_dict()
    candidate = payload["tasks"][0]["scoring_candidates"][0]

    assert candidate["tool_id"] == "sparkx_policy"
    assert candidate["runtime_tool_id"] == "sparkx_runtime_adapter"
