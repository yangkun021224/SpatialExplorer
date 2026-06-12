from __future__ import annotations

import json
from pathlib import Path

from spatial_explorer.agent_runtime.postrun_rearbitration import (
    POSTRUN_REARBITRATION_SCHEMA_VERSION,
    re_arbitrate_postrun_execution,
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _candidate_dir(
    root: Path,
    name: str,
    *,
    kendall: float,
    claim_ready: bool = True,
    extra_metrics: dict | None = None,
) -> Path:
    out = root / name
    _write_json(out / "agent_function_result_contract.v1.json", {"status": "passed"})
    _write_json(
        out / "metrics.json",
        {
            "Kendall": kendall,
            "auPRC": 0.25,
            "benchmark_claim_ready": claim_ready,
            "metric_claim_gate": {"passed": claim_ready},
            **dict(extra_metrics or {}),
        },
    )
    _write_json(out / "artifact_validation.v1.json", {"status": "passed"})
    return out


def _old_postrun(tmp_path: Path) -> dict:
    rank1 = _candidate_dir(tmp_path, "rank01_sparkx", kendall=0.4)
    rank2 = _candidate_dir(tmp_path, "rank02_nnsvg", kendall=0.9)
    return {
        "schema_version": "agent_runtime_postrun_execution.v1",
        "executed": True,
        "reason": "confirmed_subprocess_execution_record",
        "task_count": 1,
        "planned_command_count": 2,
        "executed_command_count": 2,
        "skipped_completed_count": 0,
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "executed": True,
                "commands": [
                    {
                        "command_id": "svg_toy::01::sparkx",
                        "tool_id": "sparkx",
                        "runtime_tool_id": "sparkx",
                        "rank": 1,
                        "out_dir": rank1.as_posix(),
                        "status": "executed",
                    },
                    {
                        "command_id": "svg_toy::02::nnsvg",
                        "tool_id": "nnsvg",
                        "runtime_tool_id": "nnsvg",
                        "rank": 2,
                        "out_dir": rank2.as_posix(),
                        "status": "executed",
                    },
                ],
                "arbitration": {
                    "selected_candidate": {
                        "tool_id": "sparkx",
                        "metrics": {"Kendall": 0.4},
                    },
                    "claim_ready": False,
                },
            }
        ],
        "executes_tools": True,
        "would_execute": False,
        "would_score": False,
    }


def _scoring_gate() -> dict:
    return {
        "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "scorer": {
                    "metric_priority_order": ["toy_kendall", "toy_auprc"],
                    "metric_name_by_target_id": {
                        "toy_kendall": "Kendall",
                        "toy_auprc": "auPRC",
                    },
                    "direction_by_metric": {
                        "Kendall": "higher",
                        "auPRC": "higher",
                    },
                },
            }
        ],
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def test_rearbitrates_existing_postrun_without_executing_tools(tmp_path: Path):
    output_dir = tmp_path / "rearbitrated"

    payload = re_arbitrate_postrun_execution(
        postrun_execution=_old_postrun(tmp_path),
        scoring_gate=_scoring_gate(),
        output_dir=output_dir,
    )

    assert payload["schema_version"] == "agent_runtime_postrun_execution.v1"
    assert payload["rearbitration_schema_version"] == POSTRUN_REARBITRATION_SCHEMA_VERSION
    assert payload["executed"] is True
    assert payload["reason"] == "postrun_rearbitrated_existing_outputs"
    assert payload["executed_command_count"] == 0
    assert payload["skipped_completed_count"] == 2
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["execution_semantics"] == "confirmed_postprocess_only_rearbitration_record"

    task = payload["tasks"][0]
    assert task["commands"][0]["status"] == "existing_output_reused"
    assert task["arbitration"]["selected_candidate"]["tool_id"] == "nnsvg"
    assert task["arbitration"]["claim_ready"] is True
    assert (output_dir / "svg_toy" / "arbitration.v1.json").exists()
    claim_gate = json.loads(
        (output_dir / "agent_runtime_postrun_claim_gate.v1.json").read_text(
            encoding="utf-8"
        )
    )
    assert claim_gate["claim_ready_count"] == 1


def test_rearbitration_requires_scoring_task_for_each_executed_task(tmp_path: Path):
    scoring_gate = _scoring_gate()
    scoring_gate["tasks"] = []

    try:
        re_arbitrate_postrun_execution(
            postrun_execution=_old_postrun(tmp_path),
            scoring_gate=scoring_gate,
            output_dir=tmp_path / "rearbitrated",
        )
    except ValueError as exc:
        assert "missing scoring task for svg_toy" in str(exc)
    else:
        raise AssertionError("expected missing scoring task to raise")


def test_rearbitration_blocks_claim_when_scoring_gate_supported_metric_is_missing(tmp_path: Path):
    out = _candidate_dir(
        tmp_path,
        "rank01_graphst",
        kendall=0.0,
        extra_metrics={"ARI": 0.7, "NMI": 0.8, "PAS": 0.1},
    )
    old_postrun = {
        "schema_version": "agent_runtime_postrun_execution.v1",
        "executed": True,
        "tasks": [
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "commands": [
                    {
                        "command_id": "sdd_toy::01::graphst",
                        "tool_id": "graphst",
                        "runtime_tool_id": "graphst",
                        "rank": 1,
                        "out_dir": out.as_posix(),
                        "status": "executed",
                    }
                ],
            }
        ],
    }
    scoring_gate = {
        "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
        "tasks": [
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "scorer": {
                    "metric_priority_order": ["paper_ari", "paper_chaos"],
                    "metric_name_by_target_id": {
                        "paper_ari": "ARI",
                        "paper_chaos": "CHAOS",
                    },
                    "direction_by_metric": {
                        "ARI": "higher",
                        "CHAOS": "lower",
                    },
                    "metric_targets": [
                        {"target_id": "paper_ari", "name": "ARI"},
                        {"target_id": "paper_chaos", "name": "CHAOS"},
                    ],
                },
            }
        ],
    }

    payload = re_arbitrate_postrun_execution(
        postrun_execution=old_postrun,
        scoring_gate=scoring_gate,
        output_dir=tmp_path / "rearbitrated",
    )

    arbitration = payload["tasks"][0]["arbitration"]
    selected = arbitration["selected_candidate"]
    assert selected is None
    assert arbitration["blocked_candidates"][0]["tool_id"] == "graphst"
    assert "missing_metric:CHAOS" in arbitration["blocked_candidates"][0]["blocked_reasons"]
    assert arbitration["claim_ready"] is False


def test_rearbitration_allows_svg_simulated_truth_carrier_method(
    tmp_path: Path,
):
    truth_csv = tmp_path / "benchmark_outputs" / "MoranI" / "truth.csv"
    truth_csv.parent.mkdir(parents=True)
    truth_csv.write_text("gene,spatial_var\nA,1\n", encoding="utf-8")
    out = _candidate_dir(
        tmp_path,
        "rank01_nnsvg",
        kendall=0.9,
        extra_metrics={
            "truth_csv": truth_csv.as_posix(),
            "truth_provenance": {
                "truth_csv": truth_csv.as_posix(),
                "truth_source_type": "simulated_spatial_var",
                "truth_carrier_method": "MoranI",
            },
        },
    )
    old_postrun = {
        "schema_version": "agent_runtime_postrun_execution.v1",
        "executed": True,
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "commands": [
                    {
                        "command_id": "svg_toy::01::nnsvg",
                        "tool_id": "nnsvg",
                        "runtime_tool_id": "nnsvg",
                        "rank": 1,
                        "out_dir": out.as_posix(),
                        "status": "executed",
                    }
                ],
            }
        ],
    }
    scoring_gate = {
        "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "scorer": {
                    "metric_priority_order": ["paper_kendall", "paper_auprc"],
                    "metric_name_by_target_id": {
                        "paper_kendall": "Kendall",
                        "paper_auprc": "auPRC",
                    },
                    "direction_by_metric": {
                        "Kendall": "higher",
                        "auPRC": "higher",
                    },
                    "metric_targets": [
                        {
                            "target_id": "paper_kendall",
                            "name": "Kendall",
                            "paper_best_method": "GPcounts",
                        },
                        {
                            "target_id": "paper_auprc",
                            "name": "auPRC",
                            "paper_best_method": "SpatialDE2",
                        },
                    ],
                },
            }
        ],
    }

    payload = re_arbitrate_postrun_execution(
        postrun_execution=old_postrun,
        scoring_gate=scoring_gate,
        output_dir=tmp_path / "rearbitrated",
    )

    arbitration = payload["tasks"][0]["arbitration"]
    selected = arbitration["selected_candidate"]
    assert selected["benchmark_claim_ready"] is True
    assert selected["metric_claim_gate"]["passed"] is True
    assert selected["metric_claim_gate"].get("blockers", []) == []
    assert arbitration["claim_ready"] is True


def test_rearbitration_does_not_block_supported_paper_metric_aliases(tmp_path: Path):
    out = tmp_path / "rank01_singler"
    _write_json(out / "agent_function_result_contract.v1.json", {"status": "passed"})
    _write_json(
        out / "metrics.json",
        {
            "accuracy": 0.84,
            "median_accuracy": 0.83,
            "benchmark_claim_ready": True,
            "metric_claim_gate": {"passed": True},
        },
    )
    _write_json(out / "artifact_validation.v1.json", {"status": "passed"})
    old_postrun = {
        "schema_version": "agent_runtime_postrun_execution.v1",
        "executed": True,
        "tasks": [
            {
                "leaderboard_id": "celltype_toy",
                "function": "cell_type_annotation",
                "commands": [
                    {
                        "command_id": "celltype_toy::01::singler",
                        "tool_id": "singler",
                        "runtime_tool_id": "singler",
                        "rank": 1,
                        "out_dir": out.as_posix(),
                        "status": "executed",
                    }
                ],
            }
        ],
    }
    scoring_gate = {
        "schema_version": "agent_runtime_scoring_arbitration_gate.v1",
        "tasks": [
            {
                "leaderboard_id": "celltype_toy",
                "function": "cell_type_annotation",
                "scorer": {
                    "metric_priority_order": ["paper_accuracy"],
                    "metric_name_by_target_id": {"paper_accuracy": "Accuracy"},
                    "direction_by_metric": {"Accuracy": "higher"},
                    "metric_targets": [
                        {"target_id": "paper_accuracy", "name": "Accuracy"}
                    ],
                },
            }
        ],
    }

    payload = re_arbitrate_postrun_execution(
        postrun_execution=old_postrun,
        scoring_gate=scoring_gate,
        output_dir=tmp_path / "rearbitrated",
    )

    arbitration = payload["tasks"][0]["arbitration"]
    selected = arbitration["selected_candidate"]
    assert selected["tool_id"] == "singler"
    assert selected["benchmark_claim_ready"] is True
    assert selected["metric_claim_gate"]["passed"] is True
    assert arbitration["claim_ready"] is True
