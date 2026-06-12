from __future__ import annotations

from spatial_explorer.agent_runtime.postrun_claim_gate import (
    POSTRUN_CLAIM_GATE_SCHEMA_VERSION,
    build_postrun_claim_gate,
)


def test_postrun_claim_gate_summarizes_selected_and_blocked_tasks():
    payload = build_postrun_claim_gate(
        {
            "schema_version": "agent_runtime_postrun_execution.v1",
            "executed": True,
            "tasks": [
                {
                    "leaderboard_id": "svg_toy",
                    "function": "spatial_variable_genes",
                    "commands": [{"command_id": "svg::01", "status": "executed"}],
                    "arbitration_json": "outputs/svg/arbitration.v1.json",
                    "arbitration": {
                        "claim_ready": True,
                        "decision_quality": {
                            "selection_used_ground_truth": False,
                            "primary_metric": "Kendall",
                            "primary_metric_direction": "higher",
                            "a_priori_selection": {
                                "tool_id": "sparkx",
                                "runtime_tool_id": "sparkx",
                                "selector_rank": 1,
                                "arbitration_rank": 2,
                                "arbitration_status": "secondary",
                            },
                            "oracle_best": {
                                "tool_id": "moran_i",
                                "runtime_tool_id": "moran_i",
                                "selector_rank": 2,
                                "arbitration_rank": 1,
                                "arbitration_status": "selected",
                            },
                            "routed_metric": 0.6,
                            "oracle_best_metric": 0.8,
                            "selection_regret": 0.2,
                            "selection_hit_oracle": False,
                            "blocked_reasons": [],
                        },
                        "selected_candidate": {
                            "tool_id": "moran_i",
                            "runtime_tool_id": "moran_i",
                            "metrics": {"Kendall": 0.8, "auPRC": 0.9},
                            "benchmark_claim_ready": True,
                            "metric_claim_gate": {"passed": True},
                            "metric_json": "outputs/svg/metrics.json",
                            "artifact_validation_json": "outputs/svg/artifact_validation.v1.json",
                        },
                        "ranked_count": 1,
                        "blocked_count": 0,
                        "blocked_candidates": [],
                    },
                },
                {
                    "leaderboard_id": "deconv_toy",
                    "function": "deconvolution",
                    "commands": [{"command_id": "deconv::01", "status": "postprocess_failed"}],
                    "arbitration_json": "outputs/deconv/arbitration.v1.json",
                    "arbitration": {
                        "claim_ready": False,
                        "selected_candidate": None,
                        "ranked_count": 0,
                        "blocked_count": 1,
                        "blocked_candidates": [
                            {
                                "tool_id": "rctd",
                                "blocked_reasons": ["missing_metric:RMSE"],
                            }
                        ],
                    },
                },
            ],
        }
    )

    assert payload["schema_version"] == POSTRUN_CLAIM_GATE_SCHEMA_VERSION
    assert payload["executed"] is True
    assert payload["task_count"] == 2
    assert payload["claim_ready_count"] == 1
    assert payload["blocked_or_not_claim_ready_count"] == 1
    assert payload["decision_quality_summary"] == {
        "evaluated_task_count": 1,
        "selection_hit_count": 0,
        "selection_accuracy": 0.0,
        "mean_selection_regret": 0.2,
        "selection_used_ground_truth_count": 0,
    }
    assert payload["overall_claim_ready"] is False
    svg = payload["tasks"][0]
    assert svg["claim_ready"] is True
    assert svg["selected_tool_id"] == "moran_i"
    assert svg["selected_metrics"] == {"Kendall": 0.8, "auPRC": 0.9}
    assert svg["decision_quality"]["a_priori_selection"]["tool_id"] == "sparkx"
    assert svg["decision_quality"]["selection_regret"] == 0.2
    deconv = payload["tasks"][1]
    assert deconv["claim_ready"] is False
    assert deconv["blocked_candidates"][0]["blocked_reasons"] == ["missing_metric:RMSE"]
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False


def test_postrun_claim_gate_is_exported_from_agent_runtime_package():
    from spatial_explorer.agent_runtime import (
        POSTRUN_CLAIM_GATE_SCHEMA_VERSION as exported_schema,
    )
    from spatial_explorer.agent_runtime import (
        build_postrun_claim_gate as exported_builder,
    )

    assert exported_schema == POSTRUN_CLAIM_GATE_SCHEMA_VERSION
    assert exported_builder is build_postrun_claim_gate


def test_postrun_claim_gate_blocks_selected_candidate_with_metric_claim_gate_false():
    payload = build_postrun_claim_gate(
        {
            "schema_version": "agent_runtime_postrun_execution.v1",
            "executed": True,
            "tasks": [
                {
                    "leaderboard_id": "cci_toy",
                    "function": "cell_communication",
                    "commands": [{"command_id": "cci::01", "status": "executed"}],
                    "arbitration": {
                        "claim_ready": True,
                        "selected_candidate": {
                            "tool_id": "spacci",
                            "runtime_tool_id": "spacci",
                            "metrics": {"F1": 0.0, "Precision": 0.0, "Recall": 0.0},
                            "benchmark_claim_ready": False,
                            "metric_claim_gate": {"passed": False},
                        },
                        "ranked_count": 1,
                        "blocked_count": 0,
                        "blocked_candidates": [],
                    },
                }
            ],
        }
    )

    assert payload["claim_ready_count"] == 0
    assert payload["overall_claim_ready"] is False
    task = payload["tasks"][0]
    assert task["claim_ready"] is False
    assert task["claim_status"] == "not_claim_ready"
    assert task["selected_tool_id"] == "spacci"
    assert "selected_metric_claim_gate_not_passed" in task["claim_blockers"]


def test_postrun_claim_gate_blocks_selected_candidate_with_missing_claim_gate():
    payload = build_postrun_claim_gate(
        {
            "schema_version": "agent_runtime_postrun_execution.v1",
            "executed": True,
            "tasks": [
                {
                    "leaderboard_id": "sdd_toy",
                    "function": "spatial_domain_detection",
                    "commands": [{"command_id": "sdd::01", "status": "executed"}],
                    "arbitration": {
                        "claim_ready": True,
                        "selected_candidate": {
                            "tool_id": "graphst",
                            "runtime_tool_id": "graphst",
                            "metrics": {"ARI": 0.7},
                        },
                        "ranked_count": 1,
                        "blocked_count": 0,
                        "blocked_candidates": [],
                    },
                }
            ],
        }
    )

    assert payload["claim_ready_count"] == 0
    assert payload["overall_claim_ready"] is False
    task = payload["tasks"][0]
    assert task["claim_ready"] is False
    assert task["claim_blockers"] == [
        "selected_benchmark_claim_ready_unknown",
        "selected_metric_claim_gate_missing",
    ]
