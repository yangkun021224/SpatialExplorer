from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.representative_selection_error_audit import (
    REPRESENTATIVE_SELECTION_ERROR_AUDIT_SCHEMA_VERSION,
    build_representative_selection_error_audit,
    render_representative_selection_error_audit_markdown,
)


SCRIPT = Path("scripts/build_agent_runtime_representative_selection_error_audit.py")


def _llm_feedback() -> dict:
    return {
        "schema_version": "agent_runtime_llm_selection_feedback_report.v1",
        "task_count": 3,
        "top1_hit_count": 1,
        "topn_coverage_count": 3,
        "tasks": [
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "llm_selected_tools": ["graphst", "banksy"],
                "llm_top1_tool_id": "graphst",
                "metric_best_tool_id": "graphst",
                "primary_metric": "ARI",
                "primary_metric_direction": "higher",
                "top1_hit": True,
                "topn_contains_metric_best": True,
                "selection_regret": 0.0,
                "ranked_order": [
                    {"tool_id": "graphst", "metrics": {"ARI": 0.53}},
                    {"tool_id": "banksy", "metrics": {"ARI": 0.41}},
                ],
                "blocked_candidates": [],
            },
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "llm_selected_tools": ["sparkx", "nnsvg", "moran_i"],
                "llm_top1_tool_id": "sparkx",
                "metric_best_tool_id": "nnsvg",
                "primary_metric": "Kendall",
                "primary_metric_direction": "higher",
                "top1_hit": False,
                "topn_contains_metric_best": True,
                "selection_regret": 0.23,
                "ranked_order": [
                    {"tool_id": "nnsvg", "metrics": {"Kendall": 0.78, "auPRC": 0.990}},
                    {"tool_id": "moran_i", "metrics": {"Kendall": 0.63, "auPRC": 0.998}},
                    {"tool_id": "sparkx", "metrics": {"Kendall": 0.55, "auPRC": 0.950}},
                ],
                "blocked_candidates": [],
            },
            {
                "leaderboard_id": "cci_toy",
                "function": "cell_communication",
                "llm_selected_tools": ["commot", "spacci", "spatialdm", "cellphonedb"],
                "llm_top1_tool_id": "commot",
                "metric_best_tool_id": "spacci",
                "primary_metric": "F1",
                "primary_metric_direction": "higher",
                "top1_hit": False,
                "topn_contains_metric_best": True,
                "selection_regret": None,
                "ranked_order": [
                    {"tool_id": "spacci", "metrics": {"F1": 0.43, "Precision": 0.37, "Recall": 0.61}},
                    {"tool_id": "spatialdm", "metrics": {"F1": 0.25, "Precision": 0.50, "Recall": 0.17}},
                ],
                "blocked_candidates": [
                    {"tool_id": "commot", "blocked_reasons": ["runtime_failed"]},
                    {"tool_id": "cellphonedb", "blocked_reasons": ["missing_resource"]},
                ],
            },
        ],
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def _paper_gap() -> dict:
    return {
        "schema_version": "agent_runtime_paper_target_gap_report.v1",
        "task_count": 3,
        "target_count": 7,
        "beaten_target_count": 2,
        "not_beaten_target_count": 5,
        "missing_agent_metric_target_count": 0,
        "tasks": [
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "claim_ready": True,
                "selected_tool_id": "graphst",
                "best_claim_ready_tool_id": "graphst",
                "target_summary": {"beaten": 1, "not_beaten": 1, "missing_agent_metric": 0},
                "target_comparisons": [
                    {
                        "target_id": "sdd_ari",
                        "metric": "ARI",
                        "direction": "higher",
                        "paper_best_method": "GraphST",
                        "paper_best_value": 0.54,
                        "selected_value": 0.53,
                        "selected_beats_paper_best": False,
                        "best_candidate_tool_id": "graphst",
                        "best_candidate_value": 0.53,
                        "beat_paper_best": False,
                        "best_claim_ready_candidate_tool_id": "graphst",
                        "best_claim_ready_candidate_value": 0.53,
                    },
                    {
                        "target_id": "sdd_nmi",
                        "metric": "NMI",
                        "direction": "higher",
                        "paper_best_method": "DeepST",
                        "paper_best_value": 0.61,
                        "selected_value": 0.66,
                        "selected_beats_paper_best": True,
                        "best_candidate_tool_id": "graphst",
                        "best_candidate_value": 0.66,
                        "beat_paper_best": True,
                        "best_claim_ready_candidate_tool_id": "graphst",
                        "best_claim_ready_candidate_value": 0.66,
                    },
                ],
            },
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "claim_ready": True,
                "selected_tool_id": "nnsvg",
                "best_claim_ready_tool_id": "nnsvg",
                "target_summary": {"beaten": 0, "not_beaten": 2, "missing_agent_metric": 0},
                "target_comparisons": [
                    {
                        "target_id": "svg_kendall",
                        "metric": "Kendall",
                        "direction": "higher",
                        "paper_best_method": "GPcounts",
                        "paper_best_value": 0.95,
                        "selected_value": 0.78,
                        "selected_beats_paper_best": False,
                        "best_candidate_tool_id": "nnsvg",
                        "best_candidate_value": 0.78,
                        "beat_paper_best": False,
                        "best_claim_ready_candidate_tool_id": "nnsvg",
                        "best_claim_ready_candidate_value": 0.78,
                    },
                    {
                        "target_id": "svg_auprc",
                        "metric": "auPRC",
                        "direction": "higher",
                        "paper_best_method": "SpatialDE2",
                        "paper_best_value": 0.999,
                        "selected_value": 0.990,
                        "selected_beats_paper_best": False,
                        "best_candidate_tool_id": "moran_i",
                        "best_candidate_value": 0.998,
                        "beat_paper_best": False,
                        "best_claim_ready_candidate_tool_id": "nnsvg",
                        "best_claim_ready_candidate_value": 0.990,
                    },
                ],
            },
            {
                "leaderboard_id": "cci_toy",
                "function": "cell_communication",
                "claim_ready": True,
                "selected_tool_id": "spacci",
                "best_claim_ready_tool_id": "spacci",
                "target_summary": {"beaten": 1, "not_beaten": 2, "missing_agent_metric": 0},
                "target_comparisons": [
                    {
                        "target_id": "cci_f1",
                        "metric": "F1",
                        "direction": "higher",
                        "paper_best_method": "SpaCCI",
                        "paper_best_value": 0.52,
                        "selected_value": 0.43,
                        "selected_beats_paper_best": False,
                        "best_candidate_tool_id": "spacci",
                        "best_candidate_value": 0.43,
                        "beat_paper_best": False,
                        "best_claim_ready_candidate_tool_id": "spacci",
                        "best_claim_ready_candidate_value": 0.43,
                    },
                    {
                        "target_id": "cci_precision",
                        "metric": "Precision",
                        "direction": "higher",
                        "paper_best_method": "CellPhoneDB_v3",
                        "paper_best_value": 0.41,
                        "selected_value": 0.37,
                        "selected_beats_paper_best": False,
                        "best_candidate_tool_id": "spatialdm",
                        "best_candidate_value": 0.50,
                        "beat_paper_best": True,
                        "best_claim_ready_candidate_tool_id": "spacci",
                        "best_claim_ready_candidate_value": 0.37,
                    },
                    {
                        "target_id": "cci_recall",
                        "metric": "Recall",
                        "direction": "higher",
                        "paper_best_method": "SpaTalk",
                        "paper_best_value": 0.88,
                        "selected_value": 0.61,
                        "selected_beats_paper_best": False,
                        "best_candidate_tool_id": "spacci",
                        "best_candidate_value": 0.61,
                        "beat_paper_best": False,
                        "best_claim_ready_candidate_tool_id": "spacci",
                        "best_claim_ready_candidate_value": 0.61,
                    },
                ],
            },
        ],
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def _claim_gate() -> dict:
    return {
        "schema_version": "agent_runtime_postrun_claim_gate.v1",
        "overall_claim_ready": True,
        "tasks": [
            {
                "leaderboard_id": "sdd_toy",
                "function": "spatial_domain_detection",
                "claim_ready": True,
                "claim_status": "claim_ready",
                "selected_tool_id": "graphst",
                "decision_quality": {
                    "a_priori_selection": {"tool_id": "graphst", "selector_rank": 1},
                    "oracle_best": {"tool_id": "graphst", "selector_rank": 1},
                    "selection_hit_oracle": True,
                    "selection_regret": 0.0,
                },
                "blocked_candidates": [],
            },
            {
                "leaderboard_id": "svg_toy",
                "function": "spatial_variable_genes",
                "claim_ready": True,
                "claim_status": "claim_ready",
                "selected_tool_id": "nnsvg",
                "decision_quality": {
                    "a_priori_selection": {"tool_id": "sparkx", "selector_rank": 1},
                    "oracle_best": {"tool_id": "nnsvg", "selector_rank": 2},
                    "selection_hit_oracle": False,
                    "selection_regret": 0.23,
                },
                "blocked_candidates": [],
            },
            {
                "leaderboard_id": "cci_toy",
                "function": "cell_communication",
                "claim_ready": True,
                "claim_status": "claim_ready",
                "selected_tool_id": "spacci",
                "decision_quality": {
                    "a_priori_selection": {"tool_id": "commot", "selector_rank": 1},
                    "oracle_best": {"tool_id": "spacci", "selector_rank": 2},
                    "selection_hit_oracle": False,
                    "selection_regret": None,
                },
                "blocked_candidates": [
                    {"tool_id": "commot", "blocked_reasons": ["runtime_failed"]},
                    {"tool_id": "cellphonedb", "blocked_reasons": ["missing_resource"]},
                ],
            },
        ],
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }


def test_selection_error_audit_separates_claim_ready_from_paper_best_wins():
    payload = build_representative_selection_error_audit(
        llm_selection_feedback=_llm_feedback(),
        paper_target_gap_report=_paper_gap(),
        claim_gate=_claim_gate(),
    )

    assert payload["schema_version"] == REPRESENTATIVE_SELECTION_ERROR_AUDIT_SCHEMA_VERSION
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["task_count"] == 3
    assert payload["claim_ready_count"] == 3
    assert payload["top1_metric_best_hit_count"] == 1
    assert payload["topn_metric_best_coverage_count"] == 3
    assert payload["paper_target_count"] == 7
    assert payload["paper_targets_beaten_count"] == 2
    assert payload["all_claim_ready"] is True
    assert payload["all_paper_targets_beaten"] is False
    assert "claim-ready" in payload["claim_boundary_note"]
    assert "paper-best" in payload["claim_boundary_note"]


def test_selection_error_audit_classifies_priority_tradeoff_and_resource_errors():
    payload = build_representative_selection_error_audit(
        llm_selection_feedback=_llm_feedback(),
        paper_target_gap_report=_paper_gap(),
        claim_gate=_claim_gate(),
    )
    tasks = {task["leaderboard_id"]: task for task in payload["tasks"]}

    sdd = tasks["sdd_toy"]
    assert sdd["top1_tool_id"] == "graphst"
    assert sdd["metric_best_tool_ids"] == ["graphst"]
    assert sdd["issue_categories"] == ["tool_capability_limit"]

    svg = tasks["svg_toy"]
    assert svg["top1_tool_id"] == "sparkx"
    assert svg["selected_claim_ready_tool_id"] == "nnsvg"
    assert svg["metric_best_tool_ids"] == ["nnsvg", "moran_i"]
    assert svg["paper_best_methods"] == ["GPcounts", "SpatialDE2"]
    assert svg["top1_hit_metric_best"] is False
    assert svg["topn_contains_metric_best"] is True
    assert "selection_priority_error" in svg["issue_categories"]
    assert "metric_tradeoff_error" in svg["issue_categories"]
    assert "tool_capability_limit" in svg["issue_categories"]

    cci = tasks["cci_toy"]
    assert cci["top1_tool_id"] == "commot"
    assert cci["metric_best_tool_ids"] == ["spacci", "spatialdm"]
    assert cci["blocked_candidate_tool_ids"] == ["commot", "cellphonedb"]
    assert "resource_or_runtime_block" in cci["issue_categories"]
    assert "selection_priority_error" in cci["issue_categories"]
    assert "metric_tradeoff_error" in cci["issue_categories"]
    assert cci["paper_target_summary"] == {"beaten": 1, "not_beaten": 2, "missing_agent_metric": 0}


def test_selection_error_audit_markdown_is_review_friendly():
    payload = build_representative_selection_error_audit(
        llm_selection_feedback=_llm_feedback(),
        paper_target_gap_report=_paper_gap(),
        claim_gate=_claim_gate(),
    )

    markdown = render_representative_selection_error_audit_markdown(payload)

    assert "Representative5 Selection Error Audit" in markdown
    assert "top1 metric-best hit: `1/3`" in markdown
    assert "`claim-ready` is not `paper-best win`" in markdown
    assert "svg_toy" in markdown
    assert "selection_priority_error" in markdown
    assert "Do not use paper target values during tool selection" in markdown


def test_build_agent_runtime_representative_selection_error_audit_script(tmp_path):
    feedback_path = tmp_path / "feedback.json"
    gap_path = tmp_path / "gap.json"
    claim_gate_path = tmp_path / "claim_gate.json"
    out_json = tmp_path / "audit.json"
    out_md = tmp_path / "audit.md"
    feedback_path.write_text(json.dumps(_llm_feedback()), encoding="utf-8")
    gap_path.write_text(json.dumps(_paper_gap()), encoding="utf-8")
    claim_gate_path.write_text(json.dumps(_claim_gate()), encoding="utf-8")

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--llm-selection-feedback",
            str(feedback_path),
            "--paper-target-gap",
            str(gap_path),
            "--claim-gate",
            str(claim_gate_path),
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
    assert payload["top1_metric_best_hit_count"] == 1
    assert "top1_metric_best=1/3" in result.stdout
    assert "paper_targets=2/7" in result.stdout
    assert "Representative5 Selection Error Audit" in out_md.read_text(encoding="utf-8")
