#!/usr/bin/env python3
"""Build bounded metric evidence for the COMMOT LR-coexpression bridge."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from spatial_explorer.core5.cci_metrics import (
    build_proxy_pathway_predictions_from_lr,
    score_pathway_f1,
)


DEFAULT_CCI_CSV = Path(
    "outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression/csv/"
    "cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.csv"
)
DEFAULT_TRUTH_JSON = Path("data/derived/_audits/cell_communication_trials/table_s1_pathway_truth.v1.json")
DEFAULT_OUT_DIR = Path("data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_20260606")
DEFAULT_OUT_JSON = Path("data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json")
DEFAULT_OUT_MD = Path("docs/COMMOT_LR_COEXPRESSION_METRIC_EVIDENCE_20260606.md")


def build_commot_lr_coexpression_metric_evidence(
    *,
    cci_csv: Path,
    truth_json: Path,
    out_dir: Path,
    agent_evidence: str | None = None,
    top_k: int = 8,
) -> dict[str, Any]:
    """Build a bounded proxy pathway-recovery metric summary for LR coexpression."""
    out_dir.mkdir(parents=True, exist_ok=True)
    prediction_csv = out_dir / "proxy_pathway_predictions.v1.csv"
    prediction_json = out_dir / "proxy_pathway_predictions.v1.json"
    f1_json = out_dir / "proxy_pathway_f1.v1.json"

    prediction_payload = build_proxy_pathway_predictions_from_lr(
        cci_csv=cci_csv,
        pathway_truth_json=truth_json,
        out_csv=prediction_csv,
        out_json=prediction_json,
        top_k=top_k,
    )
    f1_payload = score_pathway_f1(
        prediction_csv=prediction_csv,
        pathway_truth_json=truth_json,
        out_json=f1_json,
    )

    metrics = {
        "f1": f1_payload["f1"],
        "precision": f1_payload["precision"],
        "recall": f1_payload["recall"],
        "tp": f1_payload["tp"],
        "fp": f1_payload["fp"],
        "fn": f1_payload["fn"],
        "tn": f1_payload["tn"],
        "n_truth_pathways": f1_payload["n_truth_pathways"],
        "n_matched_truth_pathways": f1_payload["n_matched_truth_pathways"],
        "n_predicted_positive": prediction_payload["n_predicted_positive"],
        "n_pathway_predictions": prediction_payload["n_pathway_predictions"],
        "n_interactions_used": prediction_payload["n_interactions_used"],
    }
    return {
        "schema_version": "commot_lr_coexpression_metric_evidence.v1",
        "tool": "commot_lr_coexpression",
        "source_tool": "commot_import_plus_lr_coexpression_smoke",
        "evidence_level": "bounded_proxy_pathway_recovery",
        "benchmark_claim_ready": False,
        "paper_aligned": False,
        "not_benchmark_method_output": True,
        "not_full_commot_optimal_transport": True,
        "agent_evidence": agent_evidence,
        "cci_csv": cci_csv.as_posix(),
        "truth_json": truth_json.as_posix(),
        "truth_sheet_name": f1_payload.get("truth_sheet_name"),
        "top_k": int(top_k),
        "metrics": metrics,
        "supporting_files": {
            "proxy_pathway_predictions_csv": prediction_csv.as_posix(),
            "proxy_pathway_predictions_json": prediction_json.as_posix(),
            "proxy_pathway_f1_json": f1_json.as_posix(),
        },
        "claim_boundary": (
            "This is bounded LR-coexpression proxy pathway-recovery evidence for the Agent route. "
            "It is not full COMMOT optimal transport and not Benchmarking-CCI claim-ready evidence."
        ),
        "warnings": [
            "COMMOT import/Agent route is verified, but this metric uses transparent LR coexpression plus keyword-derived pathway predictions.",
            "Use this as bounded metric evidence for the commot_lr_coexpression bridge only; do not report it as paper-aligned CCI leaderboard performance.",
        ],
    }


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def write_commot_lr_coexpression_metric_evidence(
    payload: dict[str, Any],
    *,
    out_json: Path,
    out_md: Path | None = DEFAULT_OUT_MD,
) -> tuple[Path, Path | None]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is None:
        return out_json, None
    metrics = payload["metrics"]
    lines = [
        "# COMMOT LR Coexpression Metric Evidence",
        "",
        "Updated: 2026-06-06",
        "",
        "## Scope",
        "",
        payload.get(
            "claim_boundary",
            "This is bounded LR-coexpression proxy pathway-recovery evidence for the Agent route, not claim-ready CCI leaderboard evidence.",
        ),
        "",
        "## Summary",
        "",
        f"- tool: `{payload['tool']}`",
        f"- source tool: `{payload.get('source_tool', '')}`",
        f"- evidence level: `{payload['evidence_level']}`",
        f"- benchmark claim-ready: `{str(payload['benchmark_claim_ready']).lower()}`",
        f"- paper aligned: `{str(payload.get('paper_aligned', False)).lower()}`",
        f"- not benchmark method output: `{str(payload['not_benchmark_method_output']).lower()}`",
        f"- top-k LR rows: `{payload.get('top_k', '')}`",
        f"- F1: `{_fmt(metrics['f1'])}`",
        f"- precision: `{_fmt(metrics['precision'])}`",
        f"- recall: `{_fmt(metrics['recall'])}`",
        f"- TP/FP/FN/TN: `{metrics.get('tp', '')}/{metrics.get('fp', '')}/{metrics.get('fn', '')}/{metrics.get('tn', '')}`",
        f"- matched truth pathways: `{metrics.get('n_matched_truth_pathways', '')}/{metrics.get('n_truth_pathways', '')}`",
        "",
        "## Files",
        "",
        f"- CCI CSV: `{payload.get('cci_csv', '')}`",
        f"- truth JSON: `{payload.get('truth_json', '')}`",
    ]
    for label, path in payload["supporting_files"].items():
        lines.append(f"- {label}: `{path}`")
    lines.extend(
        [
            "",
            "## Warnings",
            "",
            *[f"- {warning}" for warning in payload["warnings"]],
        ]
    )
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_json, out_md


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cci-csv", type=Path, default=DEFAULT_CCI_CSV)
    parser.add_argument("--truth-json", type=Path, default=DEFAULT_TRUTH_JSON)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    parser.add_argument(
        "--agent-evidence",
        default="outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression",
    )
    parser.add_argument("--top-k", type=int, default=8)
    args = parser.parse_args()

    if not args.cci_csv.exists():
        parser.error(f"CCI CSV does not exist: {args.cci_csv}")
    if not args.truth_json.exists():
        parser.error(f"truth JSON does not exist: {args.truth_json}")
    payload = build_commot_lr_coexpression_metric_evidence(
        cci_csv=args.cci_csv,
        truth_json=args.truth_json,
        out_dir=args.out_dir,
        agent_evidence=args.agent_evidence,
        top_k=args.top_k,
    )
    json_path, md_path = write_commot_lr_coexpression_metric_evidence(
        payload,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    metrics = payload["metrics"]
    print(
        "wrote {json_path} f1={f1:.6f} precision={precision:.6f} recall={recall:.6f} benchmark_claim_ready={claim_ready}".format(
            json_path=json_path,
            f1=metrics["f1"],
            precision=metrics["precision"],
            recall=metrics["recall"],
            claim_ready=payload["benchmark_claim_ready"],
        )
    )
    if md_path is not None:
        print(f"wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
