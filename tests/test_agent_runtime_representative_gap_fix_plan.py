from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.representative_gap_fix_plan import (
    REPRESENTATIVE_GAP_FIX_PLAN_SCHEMA_VERSION,
    build_representative_gap_fix_plan,
    render_representative_gap_fix_plan_markdown,
)


SCRIPT = Path("scripts/build_agent_runtime_representative_gap_fix_plan.py")


def _status_report() -> dict:
    return {
        "schema_version": "agent_runtime_representative_topn_status_report.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_01_10x_visium_mouse_brain",
                "function": "spatial_variable_genes",
                "claim_ready": False,
                "claim_blockers": ["selected_benchmark_claim_ready_false"],
                "selected_tool_id": "nnsvg",
                "selected_metric_claim_gate": {
                    "passed": False,
                    "blockers": ["svg_truth_scope_incomplete"],
                },
            },
            {
                "leaderboard_id": "deconv_seqfish_figure3a",
                "function": "deconvolution",
                "claim_ready": False,
                "claim_blockers": ["selected_benchmark_claim_ready_false"],
                "selected_tool_id": "cell2location",
                "selected_metric_claim_gate": {
                    "passed": False,
                    "blockers": ["deconvolution_ordinal_row_alignment_fallback"],
                },
            },
            {
                "leaderboard_id": "celltype_merfish_hypothalamic",
                "function": "cell_type_annotation",
                "claim_ready": True,
                "claim_blockers": [],
                "selected_tool_id": "singler",
                "selected_metric_claim_gate": {},
            },
        ],
    }


def _gap_report() -> dict:
    return {
        "schema_version": "agent_runtime_paper_target_gap_report.v1",
        "tasks": [
            {
                "leaderboard_id": "svg_01_10x_visium_mouse_brain",
                "function": "spatial_variable_genes",
                "selected_tool_id": "nnsvg",
                "target_summary": {"beaten": 0, "not_beaten": 2, "missing_agent_metric": 0},
                "target_comparisons": [
                    {
                        "metric": "Kendall",
                        "paper_best_method": "GPcounts",
                        "paper_best_value": 0.95,
                        "best_candidate_value": 0.85,
                        "gap_to_paper_best": -0.1,
                    }
                ],
            },
            {
                "leaderboard_id": "deconv_seqfish_figure3a",
                "function": "deconvolution",
                "selected_tool_id": "cell2location",
                "target_summary": {"beaten": 0, "not_beaten": 2, "missing_agent_metric": 0},
                "target_comparisons": [
                    {
                        "metric": "JSD",
                        "paper_best_method": "RCTD",
                        "paper_best_value": 0.01,
                        "best_candidate_value": 0.44,
                        "gap_to_paper_best": -0.43,
                    }
                ],
            },
            {
                "leaderboard_id": "celltype_merfish_hypothalamic",
                "function": "cell_type_annotation",
                "selected_tool_id": "singler",
                "target_summary": {"beaten": 0, "not_beaten": 1, "missing_agent_metric": 0},
                "target_comparisons": [
                    {
                        "metric": "Accuracy",
                        "paper_best_method": "STAMapper",
                        "paper_best_value": 0.863,
                        "best_candidate_value": 0.843,
                        "gap_to_paper_best": -0.02,
                    }
                ],
            },
        ],
    }


def test_representative_gap_fix_plan_classifies_root_causes():
    payload = build_representative_gap_fix_plan(
        status_report=_status_report(),
        paper_gap_report=_gap_report(),
    )

    assert payload["schema_version"] == REPRESENTATIVE_GAP_FIX_PLAN_SCHEMA_VERSION
    assert payload["task_count"] == 3
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}
    assert by_id["svg_01_10x_visium_mouse_brain"]["root_cause_class"] == "scope_and_missing_paper_best_adapter"
    assert by_id["deconv_seqfish_figure3a"]["root_cause_class"] == "non_paper_exact_alignment"
    assert by_id["celltype_merfish_hypothalamic"]["root_cause_class"] == "metric_gap_after_claim_ready_run"
    assert by_id["svg_01_10x_visium_mouse_brain"]["priority"] == "P0"
    assert "GPcounts" in by_id["svg_01_10x_visium_mouse_brain"]["next_actions"][1]


def test_representative_gap_fix_plan_markdown_is_reviewable():
    payload = build_representative_gap_fix_plan(
        status_report=_status_report(),
        paper_gap_report=_gap_report(),
    )

    markdown = render_representative_gap_fix_plan_markdown(payload)

    assert "Representative Gap Fix Plan" in markdown
    assert "svg_truth_scope_incomplete" in markdown
    assert "deconvolution_ordinal_row_alignment_fallback" in markdown


def test_build_agent_runtime_representative_gap_fix_plan_script(tmp_path):
    status = tmp_path / "status.json"
    gap = tmp_path / "gap.json"
    out_json = tmp_path / "plan.json"
    out_md = tmp_path / "plan.md"
    status.write_text(json.dumps(_status_report()), encoding="utf-8")
    gap.write_text(json.dumps(_gap_report()), encoding="utf-8")

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--status-report",
            str(status),
            "--paper-gap-report",
            str(gap),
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
    assert payload["task_count"] == 3
    assert "tasks=3" in result.stdout
