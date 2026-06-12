from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.llm_selection_feedback_report import (
    LLM_SELECTION_FEEDBACK_REPORT_SCHEMA_VERSION,
    build_llm_selection_feedback_report,
)


SCRIPT = Path("scripts/build_agent_runtime_llm_selection_feedback_report.py")


def _llm_payload() -> dict:
    return {
        "schema_version": "agent_runtime_llm_selection_evidence.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "llm_selected_tools": ["sparkx", "moran_i"],
            },
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "llm_selected_tools": ["graphst", "banksy"],
            },
        ],
    }


def _postrun_payload() -> dict:
    return {
        "schema_version": "agent_runtime_postrun_execution.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "commands": [
                    {"rank": 1, "tool_id": "moran_i", "runtime_tool_id": "moran_i"},
                    {"rank": 2, "tool_id": "sparkx", "runtime_tool_id": "sparkx"},
                ],
                "arbitration": {
                    "selected_candidate": {
                        "tool_id": "moran_i",
                        "metrics": {"Kendall": 0.8},
                        "benchmark_claim_ready": True,
                        "metric_claim_gate": {"passed": True},
                    },
                    "decision_quality": {
                        "primary_metric": "Kendall",
                        "primary_metric_direction": "higher",
                    },
                    "ranked_candidates": [
                        {"tool_id": "moran_i", "metrics": {"Kendall": 0.8}},
                        {"tool_id": "sparkx", "metrics": {"Kendall": 0.6}},
                    ],
                    "blocked_candidates": [],
                },
            },
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "commands": [
                    {"rank": 1, "tool_id": "graphst", "runtime_tool_id": "graphst"},
                    {"rank": 2, "tool_id": "banksy", "runtime_tool_id": "banksy"},
                ],
                "arbitration": {
                    "selected_candidate": {
                        "tool_id": "graphst",
                        "metrics": {"ARI": 0.5},
                        "benchmark_claim_ready": True,
                        "metric_claim_gate": {"passed": True},
                    },
                    "decision_quality": {
                        "primary_metric": "ARI",
                        "primary_metric_direction": "higher",
                    },
                    "ranked_candidates": [
                        {"tool_id": "graphst", "metrics": {"ARI": 0.5}},
                        {"tool_id": "banksy", "metrics": {"ARI": 0.3}},
                    ],
                    "blocked_candidates": [],
                },
            },
        ],
    }


def test_llm_selection_feedback_report_compares_llm_with_metric_best():
    payload = build_llm_selection_feedback_report(
        llm_selection_evidence=_llm_payload(),
        postrun_execution=_postrun_payload(),
    )

    assert payload["schema_version"] == LLM_SELECTION_FEEDBACK_REPORT_SCHEMA_VERSION
    assert payload["task_count"] == 2
    assert payload["top1_hit_count"] == 1
    assert payload["topn_coverage_count"] == 2
    assert payload["claim_ready_task_count"] == 2
    assert payload["claim_ready_top1_hit_count"] == 1
    assert payload["claim_ready_topn_coverage_count"] == 2
    svg = payload["tasks"][0]
    assert svg["leaderboard_id"] == "svg_toy"
    assert svg["llm_top1_tool_id"] == "sparkx"
    assert svg["manifest_top1_tool_id"] == "moran_i"
    assert svg["llm_top1_matches_manifest_top1"] is False
    assert svg["metric_best_tool_id"] == "moran_i"
    assert svg["top1_hit"] is False
    assert svg["metric_best_claim_ready"] is True
    assert svg["claim_ready_top1_hit"] is False
    assert svg["claim_ready_topn_contains_metric_best"] is True
    assert svg["topn_contains_metric_best"] is True
    assert svg["top1_primary_metric_value"] == 0.6
    assert svg["manifest_top1_primary_metric_value"] == 0.8
    assert svg["metric_best_primary_metric_value"] == 0.8
    assert svg["selection_regret"] == 0.2
    assert svg["manifest_selection_regret"] == 0.0


def test_build_agent_runtime_llm_selection_feedback_report_script(tmp_path):
    llm_path = tmp_path / "llm.json"
    postrun_path = tmp_path / "postrun.json"
    out = tmp_path / "feedback.json"
    llm_path.write_text(json.dumps(_llm_payload()), encoding="utf-8")
    postrun_path.write_text(json.dumps(_postrun_payload()), encoding="utf-8")

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--llm-selection-evidence",
            str(llm_path),
            "--postrun-execution",
            str(postrun_path),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["top1_hit_count"] == 1
    assert "top1_hit=1/2" in result.stdout


def test_llm_selection_feedback_report_excludes_not_claim_ready_metric_best_from_claim_success():
    postrun = _postrun_payload()
    postrun["tasks"].append(
        {
            "leaderboard_id": "cci_toy",
            "function": "cell_communication",
            "commands": [
                {"rank": 1, "tool_id": "spacci", "runtime_tool_id": "spacci"},
            ],
            "arbitration": {
                "selected_candidate": {
                    "tool_id": "spacci",
                    "metrics": {"F1": 0.0, "Precision": 0.0, "Recall": 0.0},
                    "benchmark_claim_ready": False,
                    "metric_claim_gate": {"passed": False},
                },
                "decision_quality": {
                    "primary_metric": "F1",
                    "primary_metric_direction": "higher",
                },
                "ranked_candidates": [
                    {"tool_id": "spacci", "metrics": {"F1": 0.0}},
                ],
                "blocked_candidates": [],
            },
        }
    )
    llm = _llm_payload()
    llm["tasks"].append(
        {
            "leaderboard_id": "cci_toy",
            "function": "cell_communication",
            "llm_selected_tools": ["spacci"],
        }
    )

    payload = build_llm_selection_feedback_report(
        llm_selection_evidence=llm,
        postrun_execution=postrun,
    )

    assert payload["top1_hit_count"] == 2
    assert payload["topn_coverage_count"] == 3
    assert payload["claim_ready_task_count"] == 2
    assert payload["claim_ready_top1_hit_count"] == 1
    assert payload["claim_ready_topn_coverage_count"] == 2
    cci = payload["tasks"][2]
    assert cci["top1_hit"] is True
    assert cci["metric_best_claim_ready"] is False
    assert cci["claim_ready_top1_hit"] is False
    assert cci["claim_ready_topn_contains_metric_best"] is False
