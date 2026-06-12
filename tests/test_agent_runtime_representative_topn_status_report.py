from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.representative_topn_status_report import (
    REPRESENTATIVE_TOPN_STATUS_REPORT_SCHEMA_VERSION,
    build_representative_topn_status_report,
    render_representative_topn_status_report_markdown,
)


SCRIPT = Path("scripts/build_agent_runtime_representative_topn_status_report.py")


def _execution_payload() -> dict:
    return {
        "schema_version": "agent_runtime_postrun_execution.v1",
        "executed": True,
        "task_count": 2,
        "planned_command_count": 4,
        "executed_command_count": 4,
        "tasks": [
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "commands": [
                    {"command_id": "sdd::01::graphst", "tool_id": "graphst", "status": "executed"},
                    {"command_id": "sdd::02::spagcn", "tool_id": "spagcn", "status": "executed"},
                ],
                "arbitration": {
                    "claim_ready": True,
                    "candidate_count": 2,
                    "ranked_count": 1,
                    "blocked_count": 1,
                    "selected_candidate": {
                        "tool_id": "graphst",
                        "runtime_tool_id": "graphst",
                        "metrics": {"ARI": 0.5},
                        "benchmark_claim_ready": True,
                        "metric_claim_gate": {"passed": True},
                    },
                    "blocked_candidates": [
                        {
                            "tool_id": "spagcn",
                            "runtime_tool_id": "spagcn",
                            "blocked_reasons": ["contract_not_passed:failed"],
                        }
                    ],
                },
            },
            {
                "leaderboard_id": "cci_toy",
                "function": "cell_communication",
                "commands": [
                    {"command_id": "cci::01::spacci", "tool_id": "spacci", "status": "executed"},
                    {"command_id": "cci::02::commot", "tool_id": "commot", "status": "postprocess_failed"},
                ],
                "arbitration": {
                    "claim_ready": True,
                    "candidate_count": 2,
                    "ranked_count": 1,
                    "blocked_count": 1,
                    "selected_candidate": {
                        "tool_id": "spacci",
                        "runtime_tool_id": "spacci",
                        "metrics": {"F1": 0.0},
                        "benchmark_claim_ready": True,
                        "metric_claim_gate": {"passed": True},
                    },
                    "blocked_candidates": [
                        {
                            "tool_id": "commot",
                            "runtime_tool_id": "commot_lr_coexpression",
                            "blocked_reasons": ["missing_metric:F1"],
                        }
                    ],
                },
            },
        ],
    }


def test_representative_topn_status_report_separates_task_and_candidate_status():
    payload = build_representative_topn_status_report(
        postrun_execution=_execution_payload(),
    )

    assert payload["schema_version"] == REPRESENTATIVE_TOPN_STATUS_REPORT_SCHEMA_VERSION
    assert payload["task_count"] == 2
    assert payload["task_claim_ready_count"] == 2
    assert payload["candidate_count"] == 4
    assert payload["candidate_ranked_count"] == 2
    assert payload["candidate_blocked_count"] == 2
    assert payload["command_status_counts"] == {"executed": 3, "postprocess_failed": 1}
    assert payload["all_candidates_claim_ready"] is False
    assert payload["tasks"][0]["selected_tool_id"] == "graphst"
    assert payload["tasks"][1]["blocked_candidates"][0]["tool_id"] == "commot"


def test_representative_topn_status_report_markdown_names_blocked_candidates():
    payload = build_representative_topn_status_report(
        postrun_execution=_execution_payload(),
    )

    markdown = render_representative_topn_status_report_markdown(payload)

    assert "Representative TopN Status Report" in markdown
    assert "task claim-ready: `2/2`" in markdown
    assert "candidate ranked: `2/4`" in markdown
    assert "candidate blocked: `2/4`" in markdown
    assert "spagcn" in markdown
    assert "commot" in markdown


def test_representative_topn_status_report_lists_ranked_non_claim_ready_candidates():
    execution = _execution_payload()
    cci_arbitration = execution["tasks"][1]["arbitration"]
    cci_arbitration["ranked_candidates"] = [
        {
            "tool_id": "spacci",
            "runtime_tool_id": "spacci",
            "arbitration_status": "selected",
            "metrics": {"F1": 0.3},
            "benchmark_claim_ready": True,
            "metric_claim_gate": {"passed": True},
        },
        {
            "tool_id": "commot",
            "runtime_tool_id": "commot_native_spatial_communication",
            "arbitration_status": "secondary",
            "metrics": {"F1": 0.27},
            "benchmark_claim_ready": False,
            "metric_claim_gate": {
                "passed": False,
                "not_benchmark_method_output": True,
            },
        },
    ]

    payload = build_representative_topn_status_report(
        postrun_execution=execution,
    )
    task = payload["tasks"][1]

    assert task["non_claim_ready_ranked_candidates"] == [
        {
            "tool_id": "commot",
            "runtime_tool_id": "commot_native_spatial_communication",
            "arbitration_status": "secondary",
            "metrics": {"F1": 0.27},
            "benchmark_claim_ready": False,
            "metric_claim_gate": {
                "passed": False,
                "not_benchmark_method_output": True,
            },
        }
    ]
    markdown = render_representative_topn_status_report_markdown(payload)
    assert "## Ranked But Not Claim-Ready Candidates" in markdown
    assert "`cci_toy`: commot" in markdown
    assert "not_benchmark_method_output" in markdown


def test_representative_topn_status_report_blocks_selected_metric_claim_gate_false():
    execution = _execution_payload()
    selected = execution["tasks"][1]["arbitration"]["selected_candidate"]
    selected["benchmark_claim_ready"] = False
    selected["metric_claim_gate"] = {"passed": False}
    execution["tasks"][1]["arbitration"]["best_claim_ready_candidate"] = {
        "tool_id": "spatialdm",
        "runtime_tool_id": "spatialdm",
        "metrics": {"F1": 0.29},
        "benchmark_claim_ready": True,
        "metric_claim_gate": {"passed": True},
        "arbitration_status": "claim_ready_best",
        "arbitration_rank": 2,
    }

    payload = build_representative_topn_status_report(
        postrun_execution=execution,
    )

    assert payload["task_claim_ready_count"] == 1
    assert payload["task_not_claim_ready_count"] == 1
    assert payload["all_tasks_claim_ready"] is False
    task = payload["tasks"][1]
    assert task["claim_ready"] is False
    assert task["claim_blockers"] == [
        "selected_benchmark_claim_ready_false",
        "selected_metric_claim_gate_not_passed",
    ]
    assert task["best_claim_ready_tool_id"] == "spatialdm"
    assert task["best_claim_ready_metrics"] == {"F1": 0.29}
    markdown = render_representative_topn_status_report_markdown(payload)
    assert "best claim-ready tool" in markdown
    assert "`spatialdm`" in markdown


def test_build_agent_runtime_representative_topn_status_report_script(tmp_path):
    execution_path = tmp_path / "postrun_execution.json"
    execution_path.write_text(json.dumps(_execution_payload()), encoding="utf-8")
    out_json = tmp_path / "status.json"
    out_md = tmp_path / "status.md"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--postrun-execution",
            str(execution_path),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert "tasks=2/2 candidates_ranked=2/4 blocked=2" in result.stdout
    assert payload["schema_version"] == REPRESENTATIVE_TOPN_STATUS_REPORT_SCHEMA_VERSION
    assert "candidate blocked: `2/4`" in markdown
