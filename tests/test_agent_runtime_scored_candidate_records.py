import json
from pathlib import Path

from spatial_explorer.agent_runtime.scored_candidate_arbitration import (
    arbitrate_scored_candidates,
)
from spatial_explorer.agent_runtime.scored_candidate_records import (
    build_scored_candidate_record,
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_scored_candidate_record_reads_completed_artifacts_for_arbitration(tmp_path):
    out_dir = tmp_path / "rank02_moran_i"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {"schema_version": "agent_function_result_contract.v1", "status": "passed"},
    )
    _write_json(
        out_dir / "metrics.json",
        {
            "tool": "moran_i",
            "metrics": {"Kendall": 0.6, "auPRC": 0.9, "runtime_seconds": 12.3},
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="svg::02::moran_i",
        tool_id="moran_i",
        rank=2,
        out_dir=out_dir,
    )

    assert candidate["tool_id"] == "moran_i"
    assert candidate["runtime_tool_id"] == "moran_i"
    assert candidate["validated"] is True
    assert candidate["contract_status"] == "passed"
    assert candidate["artifact_validation_status"] == "passed"
    assert candidate["metrics"] == {"Kendall": 0.6, "auPRC": 0.9}
    assert candidate["blocked_reasons"] == []
    assert candidate["executes_tools"] is False
    assert candidate["would_execute"] is False
    assert candidate["would_score"] is False

    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall", "auPRC"],
        direction_by_metric={"Kendall": "higher", "auPRC": "higher"},
        candidates=[candidate],
    )
    assert payload["selected_candidate"]["tool_id"] == "moran_i"


def test_scored_candidate_record_keeps_missing_files_blocked(tmp_path):
    out_dir = tmp_path / "rank01_missing"

    candidate = build_scored_candidate_record(
        source_command_id="svg::01::missing",
        tool_id="sparkx",
        rank=1,
        out_dir=out_dir,
    )

    assert candidate["validated"] is False
    assert candidate["metrics"] == {}
    assert candidate["artifact_validation_status"] == ""
    assert set(candidate["blocked_reasons"]) == {
        "missing_contract_json",
        "missing_metric_json",
        "missing_artifact_validation_json",
    }

    payload = arbitrate_scored_candidates(
        leaderboard_id="svg_toy",
        function="spatial_variable_genes",
        metric_priority_order=["Kendall"],
        direction_by_metric={"Kendall": "higher"},
        candidates=[candidate],
    )
    assert payload["selected_candidate"] is None
    assert payload["blocked_count"] == 1
    assert "candidate_not_validated" in payload["blocked_candidates"][0]["blocked_reasons"]
    assert "missing_artifact_validation" in payload["blocked_candidates"][0]["blocked_reasons"]


def test_scored_candidate_record_keeps_corrupt_json_blocked(tmp_path):
    out_dir = tmp_path / "rank01_corrupt"
    (out_dir / "agent_function_result_contract.v1.json").parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    (out_dir / "agent_function_result_contract.v1.json").write_text(
        '{"schema_version":"agent_function_result_contract.v1","status":"passed"}',
        encoding="utf-8",
    )
    (out_dir / "metrics.json").write_bytes(b"\0" * 16)
    (out_dir / "artifact_validation.v1.json").write_bytes(b"\0" * 16)

    candidate = build_scored_candidate_record(
        source_command_id="sdd::01::graphst",
        tool_id="graphst",
        rank=1,
        out_dir=out_dir,
    )

    assert candidate["validated"] is True
    assert candidate["metrics"] == {}
    assert "corrupt_metric_json" in candidate["blocked_reasons"]
    assert "corrupt_artifact_validation_json" in candidate["blocked_reasons"]


def test_scored_candidate_record_accepts_top_level_metric_json(tmp_path):
    out_dir = tmp_path / "rank01_spacci"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {"schema_version": "agent_function_result_contract.v1", "status": "passed"},
    )
    _write_json(out_dir / "metrics.json", {"F1": 0.42, "Precision": 0.5, "tool": "spacci"})
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "failed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="cci::01::spacci",
        tool_id="spacci",
        rank=1,
        out_dir=out_dir,
    )

    assert candidate["validated"] is True
    assert candidate["metrics"] == {"f1": 0.42, "precision": 0.5}
    assert candidate["artifact_validation_status"] == "failed"

    payload = arbitrate_scored_candidates(
        leaderboard_id="cci_toy",
        function="cell_communication",
        metric_priority_order=["F1"],
        direction_by_metric={"F1": "higher"},
        candidates=[candidate],
    )
    assert payload["selected_candidate"] is None
    assert payload["blocked_candidates"][0]["blocked_reasons"] == [
        "artifact_validation_not_passed:failed"
    ]


def test_scored_candidate_record_filters_top_level_non_metric_numbers(tmp_path):
    out_dir = tmp_path / "rank01_sdd"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "spatial_domain_detection",
        },
    )
    _write_json(
        out_dir / "metrics.json",
        {
            "function": "spatial_domain_detection",
            "ARI": 0.71,
            "runtime_seconds": 12.3,
            "seed": 42,
            "n_spots": 100,
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="sdd::01::stagate",
        tool_id="stagate",
        rank=1,
        out_dir=out_dir,
    )

    assert candidate["metrics"] == {"ARI": 0.71}


def test_scored_candidate_record_marks_route_only_contract_as_not_paper_claim_ready(
    tmp_path,
):
    out_dir = tmp_path / "rank02_commot"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "commot_lr_coexpression",
            "metrics": {
                "metrics_claim": "route_schema_evidence_only",
                "warnings": ["not a CCI leaderboard or paper-aligned claim"],
            },
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "failed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="cci::02::commot",
        tool_id="commot",
        rank=2,
        out_dir=out_dir,
    )

    assert "paper_scorer_unsupported_prediction_schema" in candidate["blocked_reasons"]
    assert "route_schema_evidence_only_not_paper_claim" in candidate["blocked_reasons"]


def test_scored_candidate_record_blocks_route_contract_even_with_scored_metrics(
    tmp_path,
):
    out_dir = tmp_path / "rank01_spacci"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "spacci",
            "metrics": {
                "metrics_claim": "route_schema_evidence_only",
                "warnings": ["bounded bridge warning"],
            },
        },
    )
    _write_json(
        out_dir / "metrics.json",
        {
            "schema_version": "agent_runtime_cci_metrics.v1",
            "tool": "spacci",
            "F1": 0.0,
            "Precision": 0.0,
            "Recall": 0.0,
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="cci::01::spacci",
        tool_id="spacci",
        rank=1,
        out_dir=out_dir,
    )

    assert candidate["metrics"] == {"f1": 0.0, "precision": 0.0, "recall": 0.0}
    assert "route_schema_evidence_only_not_paper_claim" in candidate["blocked_reasons"]


def test_scored_candidate_record_allows_metric_payload_with_explicit_paper_claim_gate(
    tmp_path,
):
    out_dir = tmp_path / "rank04_spatialdm"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {
            "schema_version": "agent_function_result_contract.v1",
            "status": "passed",
            "function": "cell_communication",
            "tool": "spatialdm",
            "warnings": [
                "single-function route evidence is not a CCI leaderboard or paper-aligned claim"
            ],
        },
    )
    _write_json(
        out_dir / "metrics.json",
        {
            "schema_version": "agent_runtime_cci_metrics.v1",
            "tool": "spatialdm",
            "f1": 0.29,
            "precision": 0.5,
            "recall": 0.21,
            "benchmark_claim_ready": True,
            "metric_claim_gate": {"passed": True},
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="cci::04::spatialdm",
        tool_id="spatialdm",
        rank=4,
        out_dir=out_dir,
    )

    assert candidate["metrics"] == {"f1": 0.29, "precision": 0.5, "recall": 0.21}
    assert candidate["benchmark_claim_ready"] is True
    assert candidate["metric_claim_gate"] == {"passed": True}
    assert "paper_scorer_unsupported_prediction_schema" not in candidate["blocked_reasons"]


def test_scored_candidate_record_exposes_benchmark_claim_ready_false(tmp_path):
    out_dir = tmp_path / "rank01_spacci"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {"schema_version": "agent_function_result_contract.v1", "status": "passed"},
    )
    _write_json(
        out_dir / "metrics.json",
        {
            "schema_version": "agent_runtime_cci_metrics.v1",
            "tool": "spacci",
            "F1": 0.0,
            "Precision": 0.0,
            "Recall": 0.0,
            "benchmark_claim_ready": False,
            "raw_metrics": {"claim_gate": {"passed": False}},
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="cci::01::spacci",
        tool_id="spacci",
        rank=1,
        out_dir=out_dir,
    )

    assert candidate["metrics"] == {"f1": 0.0, "precision": 0.0, "recall": 0.0}
    assert candidate["benchmark_claim_ready"] is False
    assert candidate["metric_claim_gate"] == {"passed": False}


def test_scored_candidate_record_reads_top_level_metric_claim_gate(tmp_path):
    out_dir = tmp_path / "rank04_nnsvg"
    _write_json(
        out_dir / "agent_function_result_contract.v1.json",
        {"schema_version": "agent_function_result_contract.v1", "status": "passed"},
    )
    _write_json(
        out_dir / "metrics.json",
        {
            "schema_version": "agent_runtime_svg_metrics.v1",
            "tool": "nnsvg",
            "Kendall": 0.8,
            "auPRC": 0.9,
            "benchmark_claim_ready": False,
            "metric_claim_gate": {
                "passed": False,
                "blockers": ["svg_truth_scope_incomplete"],
            },
        },
    )
    _write_json(
        out_dir / "artifact_validation.v1.json",
        {"schema_version": "agent_runtime_artifact_validation.v1", "status": "passed"},
    )

    candidate = build_scored_candidate_record(
        source_command_id="svg::04::nnsvg",
        tool_id="nnsvg",
        rank=4,
        out_dir=out_dir,
    )

    assert candidate["benchmark_claim_ready"] is False
    assert candidate["metric_claim_gate"] == {
        "passed": False,
        "blockers": ["svg_truth_scope_incomplete"],
    }
