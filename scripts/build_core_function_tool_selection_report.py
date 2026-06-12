#!/usr/bin/env python3
"""Build ToolSelectionContract-compatible reports from Core function evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from spatial_explorer.runtime_tool_ids import runtime_tool_id


def _candidate(tool_id: str, rank: int, score: float, contract: str, rationale: list[str]) -> dict[str, Any]:
    return {
        "tool_id": tool_id,
        "runtime_tool_id": runtime_tool_id(tool_id),
        "rank": rank,
        "selector_score": float(score),
        "confidence": "evidence_backed_contract_trial",
        "selection_role": "primary_candidate",
        "expected_output_contract": contract,
        "rationale": rationale,
        "risks": [],
    }


def _svg_report(evidence_path: Path) -> dict[str, Any]:
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    rows = []
    for method, summary in evidence["methods"].items():
        score = float(summary.get("mean_aupr") or 0.0) * 10 + float(summary.get("mean_kendall") or 0.0)
        if int(summary.get("n_failed") or 0):
            score -= int(summary["n_failed"])
        rows.append((score, method, summary))
    rows.sort(key=lambda item: (-item[0], item[1]))
    return {
        "function": "svg_detection",
        "status": "ready",
        "auto_eligible_count": len(rows),
        "manual_review_count": 0,
        "blocked_count": 0,
        "candidate_tools": [
            _candidate(
                method,
                idx,
                score,
                "svg_result.v1",
                [
                    f"completed={summary.get('n_completed')}/{summary.get('n_results')}",
                    f"mean_aupr={summary.get('mean_aupr')}",
                    f"mean_kendall={summary.get('mean_kendall')}",
                    f"evidence={evidence_path.as_posix()}",
                ],
            )
            for idx, (score, method, summary) in enumerate(rows, start=1)
        ],
    }


def _cell_type_report(evidence_path: Path) -> dict[str, Any]:
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    rows = []
    for tool, summary in evidence["tool_summary"].items():
        score = float(summary.get("mean_accuracy") or 0.0) * 10 + float(summary.get("mean_macro_f1") or 0.0)
        rows.append((score, tool, summary))
    rows.sort(key=lambda item: (-item[0], item[1]))
    return {
        "function": "cell_type_annotation",
        "status": "ready",
        "auto_eligible_count": len(rows),
        "manual_review_count": 0,
        "blocked_count": 0,
        "candidate_tools": [
            _candidate(
                tool,
                idx,
                score,
                "cell_type_annotation_result.v1",
                [
                    f"completed={summary.get('n_completed')}",
                    f"mean_accuracy={summary.get('mean_accuracy')}",
                    f"mean_macro_f1={summary.get('mean_macro_f1')}",
                    f"total_joined_cells={summary.get('total_joined_cells')}",
                    f"evidence={evidence_path.as_posix()}",
                ],
            )
            for idx, (score, tool, summary) in enumerate(rows, start=1)
        ],
    }


def _single_candidate_report(
    *,
    function: str,
    tool_id: str,
    score: float,
    contract: str,
    evidence_path: Path,
    rationale: list[str],
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    candidate = _candidate(
        tool_id,
        1,
        score,
        contract,
        [*rationale, f"evidence={evidence_path.as_posix()}"],
    )
    candidate["risks"] = warnings or []
    return {
        "function": function,
        "status": "ready",
        "auto_eligible_count": 1,
        "manual_review_count": 0,
        "blocked_count": 0,
        "candidate_tools": [candidate],
        "warnings": warnings or [],
    }


def _qc_report(evidence_path: Path) -> dict[str, Any]:
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    metrics = evidence.get("metrics", {})
    rate = float(metrics.get("predicted_doublet_rate") or 0.0)
    score = max(0.0, 10.0 - rate * 10.0)
    return _single_candidate_report(
        function="quality_control",
        tool_id=str(evidence.get("tool") or "scrublet"),
        score=score,
        contract="qc_doublet_result.v1",
        evidence_path=evidence_path,
        rationale=[
            f"n_scored_cells={metrics.get('n_scored_cells')}",
            f"predicted_doublet_rate={metrics.get('predicted_doublet_rate')}",
            f"median_doublet_score={metrics.get('median_doublet_score')}",
        ],
        warnings=evidence.get("warnings", []),
    )


def _pathway_report(evidence_path: Path) -> dict[str, Any]:
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    overlap = evidence.get("top20_overlap", [])
    score = float(len(overlap)) + float(evidence.get("n_prerank_pathways") or 0) / 100.0
    return _single_candidate_report(
        function="pathway_enrichment",
        tool_id="gseapy",
        score=score,
        contract="pathway_dual_result.v1",
        evidence_path=evidence_path,
        rationale=[
            f"n_prerank_pathways={evidence.get('n_prerank_pathways')}",
            f"n_ora_pathways={evidence.get('n_ora_pathways')}",
            f"top20_overlap={len(overlap)}",
        ],
        warnings=evidence.get("warnings", []),
    )


def _cell_communication_report(evidence_path: Path) -> dict[str, Any]:
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    score = float(evidence.get("f1") or 0.0) * 10.0 + float(evidence.get("precision") or 0.0)
    return _single_candidate_report(
        function="cell_communication",
        tool_id="commot_lr_coexpression",
        score=score,
        contract="cell_communication_lr_pathway_recovery.v1",
        evidence_path=evidence_path,
        rationale=[
            f"f1={evidence.get('f1')}",
            f"precision={evidence.get('precision')}",
            f"recall={evidence.get('recall')}",
            f"tp_fp_fn={evidence.get('tp')}/{evidence.get('fp')}/{evidence.get('fn')}",
        ],
        warnings=evidence.get("warnings", []),
    )


def _grn_report(evidence_path: Path) -> dict[str, Any]:
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    score = min(10.0, float(evidence.get("n_edges") or 0.0) / 1000.0)
    return _single_candidate_report(
        function="gene_regulatory_network",
        tool_id=str(evidence.get("tool") or "arboreto_grnboost2"),
        score=score,
        contract="grn_result.v1",
        evidence_path=evidence_path,
        rationale=[
            f"n_edges={evidence.get('n_edges')}",
            f"n_regulators={evidence.get('n_regulators')}",
            f"n_targets={evidence.get('n_targets')}",
        ],
        warnings=evidence.get("warnings", []),
    )


def _deconvolution_report(evidence_path: Path) -> dict[str, Any]:
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    tools = evidence.get("tools", [])
    candidate_tools = []
    for idx, row in enumerate(tools, start=1):
        candidate = _candidate(
            str(row.get("tool")),
            idx,
            1.0,
            "deconvolution_result.v1",
            [
                "format_evidence_only=true",
                f"n_spots={row.get('n_spots')}",
                f"n_cell_types={row.get('n_cell_types')}",
                f"row_sum_median={row.get('row_sum_median')}",
                f"evidence={evidence_path.as_posix()}",
            ],
        )
        candidate["risks"] = evidence.get("warnings", [])
        candidate_tools.append(candidate)
    candidate_tools.sort(key=lambda item: item["tool_id"])
    for rank, candidate in enumerate(candidate_tools, start=1):
        candidate["rank"] = rank
    return {
        "function": "deconvolution",
        "status": "ready" if candidate_tools else "blocked",
        "auto_eligible_count": len(candidate_tools),
        "manual_review_count": 0,
        "blocked_count": 0 if candidate_tools else 1,
        "candidate_tools": candidate_tools,
        "warnings": evidence.get("warnings", []),
    }


def build_report(
    *,
    dataset_id: str,
    out_json: Path,
    svg_evidence: Path | None = None,
    cell_type_evidence: Path | None = None,
    qc_evidence: Path | None = None,
    pathway_evidence: Path | None = None,
    cell_communication_evidence: Path | None = None,
    grn_evidence: Path | None = None,
    deconvolution_evidence: Path | None = None,
) -> Path:
    function_reports = []
    task_requests = []
    if svg_evidence is not None:
        function_reports.append(_svg_report(svg_evidence))
        task_requests.append("svg_detection")
    if cell_type_evidence is not None:
        function_reports.append(_cell_type_report(cell_type_evidence))
        task_requests.append("cell_type_annotation")
    if qc_evidence is not None:
        function_reports.append(_qc_report(qc_evidence))
        task_requests.append("quality_control")
    if pathway_evidence is not None:
        function_reports.append(_pathway_report(pathway_evidence))
        task_requests.append("pathway_enrichment")
    if cell_communication_evidence is not None:
        function_reports.append(_cell_communication_report(cell_communication_evidence))
        task_requests.append("cell_communication")
    if grn_evidence is not None:
        function_reports.append(_grn_report(grn_evidence))
        task_requests.append("gene_regulatory_network")
    if deconvolution_evidence is not None:
        function_reports.append(_deconvolution_report(deconvolution_evidence))
        task_requests.append("deconvolution")
    payload = {
        "schema_version": "tool_selection_report.dry_run.v1",
        "dataset_id": dataset_id,
        "data_profile": {"dataset_id": dataset_id},
        "capability_matrix_rows": None,
        "task_requests": task_requests,
        "function_reports": function_reports,
        "global_warnings": [
            "Generated from completed single-function contract evidence; execution bridge remains separate."
        ],
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--svg-evidence", type=Path)
    parser.add_argument("--cell-type-evidence", type=Path)
    parser.add_argument("--qc-evidence", type=Path)
    parser.add_argument("--pathway-evidence", type=Path)
    parser.add_argument("--cell-communication-evidence", type=Path)
    parser.add_argument("--grn-evidence", type=Path)
    parser.add_argument("--deconvolution-evidence", type=Path)
    parser.add_argument("--out-json", type=Path, required=True)
    args = parser.parse_args()
    out = build_report(
        dataset_id=args.dataset_id,
        svg_evidence=args.svg_evidence,
        cell_type_evidence=args.cell_type_evidence,
        qc_evidence=args.qc_evidence,
        pathway_evidence=args.pathway_evidence,
        cell_communication_evidence=args.cell_communication_evidence,
        grn_evidence=args.grn_evidence,
        deconvolution_evidence=args.deconvolution_evidence,
        out_json=args.out_json,
    )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
