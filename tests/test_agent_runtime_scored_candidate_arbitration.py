from spatial_explorer.agent_runtime.scored_candidate_arbitration import (
    arbitrate_scored_candidates,
)


def test_scored_candidate_arbitration_is_exported_from_agent_runtime_package():
    from spatial_explorer.agent_runtime import (
        arbitrate_scored_candidates as exported_arbitrate,
    )

    assert exported_arbitrate is arbitrate_scored_candidates


def test_scored_candidate_arbitration_uses_metric_priority_and_direction():
    payload = arbitrate_scored_candidates(
        leaderboard_id="sdd_toy",
        function="spatial_domain_detection",
        metric_priority_order=["ARI", "PAS"],
        direction_by_metric={"ARI": "higher", "PAS": "lower"},
        candidates=[
            {
                "tool_id": "smooth",
                "runtime_tool_id": "smooth",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"ARI": 0.7, "PAS": 0.01},
            },
            {
                "tool_id": "accurate",
                "runtime_tool_id": "accurate",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"ARI": 0.8, "PAS": 0.20},
            },
        ],
    )

    assert payload["schema_version"] == "agent_runtime_scored_candidate_arbitration.v1"
    assert payload["leaderboard_id"] == "sdd_toy"
    assert payload["selected_candidate"]["tool_id"] == "accurate"
    assert payload["selected_candidate"]["arbitration_status"] == "selected"
    assert payload["selected_candidate"]["metric_sort_values"] == [0.8, -0.2]
    assert [item["tool_id"] for item in payload["ranked_candidates"]] == [
        "accurate",
        "smooth",
    ]
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False


def test_scored_candidate_arbitration_reports_a_priori_selection_regret():
    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall"],
        direction_by_metric={"Kendall": "higher"},
        candidates=[
            {
                "tool_id": "selector_rank1",
                "runtime_tool_id": "selector_rank1",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"Kendall": 0.5},
            },
            {
                "tool_id": "oracle_best",
                "runtime_tool_id": "oracle_best",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"Kendall": 0.8},
                "benchmark_claim_ready": True,
                "metric_claim_gate": {"passed": True},
            },
        ],
    )

    quality = payload["decision_quality"]
    assert payload["selected_candidate"]["tool_id"] == "oracle_best"
    assert quality["selection_used_ground_truth"] is False
    assert quality["a_priori_selection"]["tool_id"] == "selector_rank1"
    assert quality["a_priori_selection"]["selector_rank"] == 1
    assert quality["oracle_best"]["tool_id"] == "oracle_best"
    assert quality["oracle_best"]["arbitration_rank"] == 1
    assert quality["routed_metric"] == 0.5
    assert quality["oracle_best_metric"] == 0.8
    assert quality["selection_regret"] == 0.3
    assert quality["selection_hit_oracle"] is False
    assert quality["primary_metric"] == "Kendall"
    assert quality["primary_metric_direction"] == "higher"


def test_scored_candidate_arbitration_reports_blocked_a_priori_selection():
    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall"],
        direction_by_metric={"Kendall": "higher"},
        candidates=[
            {
                "tool_id": "selector_rank1",
                "runtime_tool_id": "selector_rank1",
                "rank": 1,
                "validated": False,
                "artifact_validation_status": "passed",
                "metrics": {"Kendall": 0.9},
            },
            {
                "tool_id": "oracle_best",
                "runtime_tool_id": "oracle_best",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"Kendall": 0.8},
                "benchmark_claim_ready": True,
                "metric_claim_gate": {"passed": True},
            },
        ],
    )

    quality = payload["decision_quality"]
    assert quality["a_priori_selection"]["tool_id"] == "selector_rank1"
    assert quality["a_priori_selection"]["arbitration_status"] == "blocked"
    assert quality["oracle_best"]["tool_id"] == "oracle_best"
    assert quality["routed_metric"] is None
    assert quality["oracle_best_metric"] == 0.8
    assert quality["selection_regret"] is None
    assert quality["selection_hit_oracle"] is False
    assert quality["blocked_reasons"] == ["candidate_not_validated"]


def test_scored_candidate_arbitration_accepts_target_id_priority_with_metric_name_mapping():
    payload = arbitrate_scored_candidates(
        leaderboard_id="sdd_target_ids",
        function="spatial_domain_detection",
        metric_priority_order=["paper_row_ari", "paper_row_pas"],
        direction_by_metric={"ARI": "higher", "PAS": "lower"},
        metric_name_by_target_id={
            "paper_row_ari": "ARI",
            "paper_row_pas": "PAS",
        },
        candidates=[
            {
                "tool_id": "a",
                "runtime_tool_id": "a",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"ARI": 0.6, "PAS": 0.01},
            },
            {
                "tool_id": "b",
                "runtime_tool_id": "b",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"ARI": 0.7, "PAS": 0.04},
            },
        ],
    )

    assert payload["selected_candidate"]["tool_id"] == "b"
    assert payload["selected_candidate"]["metric_sort_values"] == [0.7, -0.04]


def test_scored_candidate_arbitration_blocks_when_supported_metric_target_is_missing():
    payload = arbitrate_scored_candidates(
        leaderboard_id="sdd_multislice",
        function="spatial_domain_detection",
        metric_priority_order=["paper_ari", "paper_pas", "paper_chaos"],
        direction_by_metric={"ARI": "higher", "PAS": "lower", "CHAOS": "lower"},
        metric_name_by_target_id={
            "paper_ari": "ARI",
            "paper_pas": "PAS",
            "paper_chaos": "CHAOS",
        },
        candidates=[
            {
                "tool_id": "graphst",
                "runtime_tool_id": "graphst",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"ARI": 0.6, "NMI": 0.7, "PAS": 0.02},
            },
        ],
    )

    assert payload["selected_candidate"] is None
    assert payload["ranked_candidates"] == []
    assert payload["blocked_candidates"][0]["tool_id"] == "graphst"
    assert "missing_metric:CHAOS" in payload["blocked_candidates"][0]["blocked_reasons"]


def test_scored_candidate_arbitration_maps_paper_metric_names_to_scorer_output_keys():
    payload = arbitrate_scored_candidates(
        leaderboard_id="celltype_merfish_hypothalamic",
        function="cell_type_annotation",
        metric_priority_order=["celltype_merfish_hypothalamic_stamapper_accuracy"],
        direction_by_metric={"Accuracy": "higher"},
        metric_name_by_target_id={
            "celltype_merfish_hypothalamic_stamapper_accuracy": "Accuracy",
        },
        candidates=[
            {
                "tool_id": "stamapper",
                "runtime_tool_id": "stamapper",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"accuracy": 0.4755, "median_accuracy": 0.0},
            },
        ],
    )

    assert payload["selected_candidate"]["tool_id"] == "stamapper"
    assert payload["selected_candidate"]["metric_sort_values"] == [0.4755]
    assert payload["decision_quality"]["primary_metric"] == "accuracy"


def test_scored_candidate_arbitration_maps_cci_paper_metrics_to_core_scorer_keys():
    payload = arbitrate_scored_candidates(
        leaderboard_id="cci_mosta_s37b_detail",
        function="cell_communication",
        metric_priority_order=["paper_f1", "paper_precision", "paper_recall"],
        direction_by_metric={
            "F1": "higher",
            "Precision": "higher",
            "Recall": "higher",
        },
        metric_name_by_target_id={
            "paper_f1": "F1",
            "paper_precision": "Precision",
            "paper_recall": "Recall",
        },
        candidates=[
            {
                "tool_id": "spatialdm",
                "runtime_tool_id": "spatialdm",
                "rank": 4,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {
                    "f1": 0.2978723404255319,
                    "precision": 0.5,
                    "recall": 0.21212121212121213,
                },
                "benchmark_claim_ready": True,
                "metric_claim_gate": {"passed": True},
            },
        ],
    )

    selected = payload["selected_candidate"]
    assert selected["tool_id"] == "spatialdm"
    assert selected["metric_sort_values"] == [
        0.2978723404255319,
        0.5,
        0.21212121212121213,
    ]
    assert payload["claim_ready"] is True
    assert payload["decision_quality"]["primary_metric"] == "f1"


def test_scored_candidate_arbitration_requires_explicit_claim_gate_for_claim_ready():
    payload = arbitrate_scored_candidates(
        leaderboard_id="sdd_toy",
        function="spatial_domain_detection",
        metric_priority_order=["ARI"],
        direction_by_metric={"ARI": "higher"},
        candidates=[
            {
                "tool_id": "graphst",
                "runtime_tool_id": "graphst",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"ARI": 0.7},
            },
        ],
    )

    assert payload["selected_candidate"]["tool_id"] == "graphst"
    assert payload["ranked_count"] == 1
    assert payload["claim_ready"] is False
    assert payload["claim_blockers"] == [
        "selected_benchmark_claim_ready_unknown",
        "selected_metric_claim_gate_missing",
    ]
    assert payload["has_claim_ready_candidate"] is False


def test_scored_candidate_arbitration_accepts_explicit_positive_claim_gate():
    payload = arbitrate_scored_candidates(
        leaderboard_id="sdd_toy",
        function="spatial_domain_detection",
        metric_priority_order=["ARI"],
        direction_by_metric={"ARI": "higher"},
        candidates=[
            {
                "tool_id": "graphst",
                "runtime_tool_id": "graphst",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"ARI": 0.7},
                "benchmark_claim_ready": True,
                "metric_claim_gate": {"passed": True},
            },
        ],
    )

    assert payload["claim_ready"] is True
    assert payload["best_claim_ready_candidate"]["tool_id"] == "graphst"


def test_scored_candidate_arbitration_uses_lower_metric_when_primary_ties():
    payload = arbitrate_scored_candidates(
        leaderboard_id="deconv_toy",
        function="deconvolution",
        metric_priority_order=["JSD", "RMSE"],
        direction_by_metric={"JSD": "lower", "RMSE": "lower"},
        candidates=[
            {
                "tool_id": "rank1",
                "runtime_tool_id": "rank1",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"JSD": 0.05, "RMSE": 0.20},
            },
            {
                "tool_id": "rank2",
                "runtime_tool_id": "rank2",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"JSD": 0.05, "RMSE": 0.10},
            },
        ],
    )

    assert payload["selected_candidate"]["tool_id"] == "rank2"
    assert payload["selected_candidate"]["metric_sort_values"] == [-0.05, -0.1]


def test_scored_candidate_arbitration_falls_back_to_selector_rank_on_metric_tie():
    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall"],
        direction_by_metric={"Kendall": "higher"},
        candidates=[
            {
                "tool_id": "rank2",
                "runtime_tool_id": "rank2",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"Kendall": 0.9},
            },
            {
                "tool_id": "rank1",
                "runtime_tool_id": "rank1",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"Kendall": 0.9},
            },
        ],
    )

    assert payload["selected_candidate"]["tool_id"] == "rank1"
    assert [item["tool_id"] for item in payload["ranked_candidates"]] == [
        "rank1",
        "rank2",
    ]


def test_scored_candidate_arbitration_blocks_invalid_or_unscored_candidates():
    payload = arbitrate_scored_candidates(
        leaderboard_id="cci_toy",
        function="cell_communication",
        metric_priority_order=["F1"],
        direction_by_metric={"F1": "higher"},
        candidates=[
            {
                "tool_id": "missing_metric",
                "runtime_tool_id": "missing_metric",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {},
            },
            {
                "tool_id": "invalid",
                "runtime_tool_id": "invalid",
                "rank": 2,
                "validated": False,
                "metrics": {"F1": 1.0},
                "blocked_reasons": ["artifact validation failed"],
            },
        ],
    )

    assert payload["selected_candidate"] is None
    assert payload["claim_ready"] is False
    assert payload["blocked_count"] == 2
    assert {item["arbitration_status"] for item in payload["blocked_candidates"]} == {
        "blocked"
    }


def test_scored_candidate_arbitration_claim_ready_with_selected_candidate_and_blocked_candidates():
    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall"],
        direction_by_metric={"Kendall": "higher"},
        candidates=[
            {
                "tool_id": "rank1_valid",
                "runtime_tool_id": "rank1_valid",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"Kendall": 0.8},
                "benchmark_claim_ready": True,
                "metric_claim_gate": {"passed": True},
            },
            {
                "tool_id": "rank2_missing_metric",
                "runtime_tool_id": "rank2_missing_metric",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {},
            },
        ],
    )

    assert payload["selected_candidate"]["tool_id"] == "rank1_valid"
    assert payload["claim_ready"] is True
    assert payload["has_blocked_candidates"] is True
    assert payload["blocked_count"] == 1
    assert payload["blocked_candidates"][0]["tool_id"] == "rank2_missing_metric"


def test_scored_candidate_arbitration_preserves_metric_claim_gate_on_selected_candidate():
    payload = arbitrate_scored_candidates(
        leaderboard_id="cci_toy",
        function="cell_communication",
        metric_priority_order=["F1"],
        direction_by_metric={"F1": "higher"},
        candidates=[
            {
                "tool_id": "spacci",
                "runtime_tool_id": "spacci",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"f1": 0.0, "precision": 0.0, "recall": 0.0},
                "benchmark_claim_ready": False,
                "metric_claim_gate": {"passed": False},
            },
        ],
    )

    selected = payload["selected_candidate"]
    assert selected["tool_id"] == "spacci"
    assert selected["benchmark_claim_ready"] is False
    assert selected["metric_claim_gate"] == {"passed": False}
    assert payload["claim_ready"] is False
    assert payload["claim_blockers"] == [
        "selected_benchmark_claim_ready_false",
        "selected_metric_claim_gate_not_passed",
    ]


def test_scored_candidate_arbitration_reports_best_claim_ready_candidate_separately():
    payload = arbitrate_scored_candidates(
        leaderboard_id="cci_mosta_s37b_detail",
        function="cell_communication",
        metric_priority_order=["F1", "Precision", "Recall"],
        direction_by_metric={
            "F1": "higher",
            "Precision": "higher",
            "Recall": "higher",
        },
        candidates=[
            {
                "tool_id": "spacci",
                "runtime_tool_id": "spacci",
                "rank": 1,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {"f1": 0.4375, "precision": 0.4516, "recall": 0.4242},
                "benchmark_claim_ready": False,
                "metric_claim_gate": {
                    "passed": False,
                    "not_benchmark_method_output": True,
                },
            },
            {
                "tool_id": "spatialdm",
                "runtime_tool_id": "spatialdm",
                "rank": 4,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {
                    "f1": 0.2978723404255319,
                    "precision": 0.5,
                    "recall": 0.21212121212121213,
                },
                "benchmark_claim_ready": True,
                "metric_claim_gate": {"passed": True},
            },
            {
                "tool_id": "commot",
                "runtime_tool_id": "commot",
                "rank": 2,
                "validated": True,
                "artifact_validation_status": "passed",
                "metrics": {
                    "f1": 0.2692307692307693,
                    "precision": 0.3684210526315789,
                    "recall": 0.21212121212121213,
                },
                "benchmark_claim_ready": False,
                "metric_claim_gate": {"passed": False},
            },
        ],
    )

    assert payload["selected_candidate"]["tool_id"] == "spacci"
    assert payload["metric_best_candidate"]["tool_id"] == "spacci"
    assert payload["best_claim_ready_candidate"]["tool_id"] == "spatialdm"
    assert payload["best_claim_ready_candidate"]["arbitration_status"] == "claim_ready_best"
    assert payload["best_claim_ready_rank"] == 2
    assert payload["has_claim_ready_candidate"] is True
    assert payload["claim_ready"] is False


def test_scored_candidate_arbitration_blocks_candidates_without_artifact_validation():
    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall"],
        direction_by_metric={"Kendall": "higher"},
        candidates=[
            {
                "tool_id": "moran_i",
                "runtime_tool_id": "moran_i",
                "rank": 1,
                "validated": True,
                "metrics": {"Kendall": 0.9},
            },
        ],
    )

    assert payload["selected_candidate"] is None
    assert payload["ranked_candidates"] == []
    assert payload["blocked_count"] == 1
    assert payload["blocked_candidates"][0]["blocked_reasons"] == [
        "missing_artifact_validation"
    ]


def test_scored_candidate_arbitration_blocks_failed_artifact_validation():
    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall"],
        direction_by_metric={"Kendall": "higher"},
        candidates=[
            {
                "tool_id": "moran_i",
                "runtime_tool_id": "moran_i",
                "rank": 1,
                "validated": True,
                "artifact_validation": {"status": "failed"},
                "artifact_validation_json": "outputs/run/artifact_validation.v1.json",
                "metrics": {"Kendall": 0.9},
            },
        ],
    )

    assert payload["selected_candidate"] is None
    assert payload["blocked_candidates"][0]["artifact_validation_status"] == "failed"
    assert payload["blocked_candidates"][0]["artifact_validation_json"].endswith(
        "/artifact_validation.v1.json"
    )
    assert payload["blocked_candidates"][0]["blocked_reasons"] == [
        "artifact_validation_not_passed:failed"
    ]
