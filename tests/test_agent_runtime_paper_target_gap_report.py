from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.paper_target_gap_report import (
    PAPER_TARGET_GAP_REPORT_SCHEMA_VERSION,
    build_paper_target_gap_report,
    render_paper_target_gap_report_markdown,
)


SCRIPT = Path("scripts/build_agent_runtime_paper_target_gap_report.py")


def _execution_manifest() -> dict:
    return {
        "schema_version": "agent_runtime_execution_manifest.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "planned_commands": [
                    {
                        "tool_id": "sparkx",
                        "rank": 1,
                        "metric_targets": [
                            {
                                "target_id": "svg_kendall_best",
                                "name": "Kendall",
                                "direction": "higher",
                                "paper_best_method": "GPcounts",
                                "paper_best_value": 0.95,
                            },
                            {
                                "target_id": "svg_auprc_best",
                                "name": "auPRC",
                                "direction": "higher",
                                "paper_best_method": "SpatialDE2",
                                "paper_best_value": 0.99,
                            },
                        ],
                    }
                ],
            },
            {
                "leaderboard_id": "cci_toy",
                "function": "cell_communication",
                "planned_commands": [
                    {
                        "tool_id": "spacci",
                        "rank": 1,
                        "metric_targets": [
                            {
                                "target_id": "cci_f1",
                                "name": "F1",
                                "direction": "higher",
                                "paper_best_method": "SpaCCI",
                                "paper_best_value": 0.5,
                            }
                        ],
                    }
                ],
            },
        ],
    }


def _postrun_execution() -> dict:
    return {
        "schema_version": "agent_runtime_postrun_execution.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "arbitration": {
                    "claim_ready": True,
                    "selected_candidate": {
                        "tool_id": "nnsvg",
                        "metrics": {"Kendall": 0.85, "auPRC": 0.995},
                        "benchmark_claim_ready": True,
                        "metric_claim_gate": {"passed": True},
                    },
                    "ranked_candidates": [
                        {"tool_id": "nnsvg", "rank": 2, "metrics": {"Kendall": 0.85, "auPRC": 0.995}},
                        {"tool_id": "sparkx", "rank": 1, "metrics": {"Kendall": 0.65, "auPRC": 0.98}},
                    ],
                    "blocked_candidates": [],
                },
            },
            {
                "leaderboard_id": "cci_toy",
                "function": "cell_communication",
                "arbitration": {
                    "claim_ready": False,
                    "claim_blockers": ["selected_metric_claim_gate_not_passed"],
                    "selected_candidate": {
                        "tool_id": "spacci",
                        "metrics": {"F1": 0.0},
                        "benchmark_claim_ready": False,
                        "metric_claim_gate": {"passed": False},
                    },
                    "ranked_candidates": [
                        {"tool_id": "spacci", "rank": 1, "metrics": {"F1": 0.0}},
                    ],
                    "blocked_candidates": [],
                },
            },
        ],
    }


def test_paper_target_gap_report_compares_selected_and_oracle_candidates():
    payload = build_paper_target_gap_report(
        execution_manifest=_execution_manifest(),
        postrun_execution=_postrun_execution(),
    )

    assert payload["schema_version"] == PAPER_TARGET_GAP_REPORT_SCHEMA_VERSION
    assert payload["task_count"] == 2
    assert payload["target_count"] == 3
    assert payload["beaten_target_count"] == 1
    assert payload["not_beaten_target_count"] == 2
    svg = payload["tasks"][0]
    assert svg["selected_tool_id"] == "nnsvg"
    assert svg["claim_ready"] is True
    assert svg["candidate_count"] == 2
    assert svg["target_summary"] == {
        "beaten": 1,
        "not_beaten": 1,
        "missing_agent_metric": 0,
    }
    kendall = svg["target_comparisons"][0]
    assert kendall["paper_best_method"] == "GPcounts"
    assert kendall["selected_value"] == 0.85
    assert kendall["best_candidate_tool_id"] == "nnsvg"
    assert kendall["gap_to_paper_best"] == -0.1
    assert kendall["beat_paper_best"] is False
    auprc = svg["target_comparisons"][1]
    assert auprc["beat_paper_best"] is True
    assert auprc["gap_to_paper_best"] == 0.005
    cci = payload["tasks"][1]
    assert cci["claim_ready"] is False
    assert cci["claim_blockers"] == [
        "selected_metric_claim_gate_not_passed",
        "selected_benchmark_claim_ready_false",
    ]


def test_paper_target_gap_report_blocks_missing_claim_gate():
    postrun = _postrun_execution()
    postrun["tasks"][0]["arbitration"]["claim_ready"] = True
    postrun["tasks"][0]["arbitration"]["selected_candidate"] = {
        "tool_id": "nnsvg",
        "metrics": {"Kendall": 0.85, "auPRC": 0.995},
    }

    payload = build_paper_target_gap_report(
        execution_manifest=_execution_manifest(),
        postrun_execution=postrun,
    )

    svg = payload["tasks"][0]
    assert svg["claim_ready"] is False
    assert svg["claim_blockers"] == [
        "selected_benchmark_claim_ready_unknown",
        "selected_metric_claim_gate_missing",
    ]


def test_paper_target_gap_report_names_best_candidate_tool_per_metric():
    manifest = _execution_manifest()
    postrun = _postrun_execution()
    postrun["tasks"][0]["arbitration"]["ranked_candidates"] = [
        {"tool_id": "selected", "rank": 1, "metrics": {"Kendall": 0.8, "auPRC": 0.91}},
        {"tool_id": "metric_specific_best", "rank": 2, "metrics": {"Kendall": 0.7, "auPRC": 0.99}},
    ]
    postrun["tasks"][0]["arbitration"]["selected_candidate"] = {
        "tool_id": "selected",
        "metrics": {"Kendall": 0.8, "auPRC": 0.91},
    }

    payload = build_paper_target_gap_report(
        execution_manifest=manifest,
        postrun_execution=postrun,
    )
    auprc = payload["tasks"][0]["target_comparisons"][1]

    assert auprc["selected_value"] == 0.91
    assert auprc["best_candidate_tool_id"] == "metric_specific_best"
    markdown = render_paper_target_gap_report_markdown(payload)
    assert "best candidate" in markdown
    assert "`metric_specific_best`" in markdown


def test_paper_target_gap_report_names_best_claim_ready_candidate_per_metric():
    manifest = _execution_manifest()
    postrun = _postrun_execution()
    cci_arbitration = postrun["tasks"][1]["arbitration"]
    cci_arbitration["selected_candidate"] = {
        "tool_id": "spacci",
        "metrics": {"F1": 0.4375},
        "benchmark_claim_ready": False,
        "metric_claim_gate": {"passed": False},
    }
    cci_arbitration["ranked_candidates"] = [
        {"tool_id": "spacci", "rank": 1, "metrics": {"F1": 0.4375}},
        {"tool_id": "spatialdm", "rank": 4, "metrics": {"F1": 0.2978723404255319}},
    ]
    cci_arbitration["best_claim_ready_candidate"] = {
        "tool_id": "spatialdm",
        "rank": 4,
        "arbitration_rank": 2,
        "metrics": {"F1": 0.2978723404255319},
    }

    payload = build_paper_target_gap_report(
        execution_manifest=manifest,
        postrun_execution=postrun,
    )
    cci_f1 = payload["tasks"][1]["target_comparisons"][0]

    assert cci_f1["best_candidate_tool_id"] == "spacci"
    assert cci_f1["best_claim_ready_candidate_tool_id"] == "spatialdm"
    assert cci_f1["best_claim_ready_candidate_value"] == 0.2978723404255319
    assert cci_f1["best_claim_ready_gap_to_paper_best"] == -0.202127659574
    markdown = render_paper_target_gap_report_markdown(payload)
    assert "best claim-ready" in markdown
    assert "`spatialdm`" in markdown


def test_paper_target_gap_report_markdown_names_not_beaten_targets():
    payload = build_paper_target_gap_report(
        execution_manifest=_execution_manifest(),
        postrun_execution=_postrun_execution(),
    )

    markdown = render_paper_target_gap_report_markdown(payload)

    assert "Paper Target Gap Report" in markdown
    assert "svg_toy" in markdown
    assert "GPcounts" in markdown
    assert "false" in markdown


def test_build_agent_runtime_paper_target_gap_report_script(tmp_path):
    manifest_path = tmp_path / "manifest.json"
    postrun_path = tmp_path / "postrun.json"
    out_json = tmp_path / "gap.json"
    out_md = tmp_path / "gap.md"
    manifest_path.write_text(json.dumps(_execution_manifest()), encoding="utf-8")
    postrun_path.write_text(json.dumps(_postrun_execution()), encoding="utf-8")

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--execution-manifest",
            str(manifest_path),
            "--postrun-execution",
            str(postrun_path),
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
    assert payload["target_count"] == 3
    assert "targets=1/3 beaten" in result.stdout
