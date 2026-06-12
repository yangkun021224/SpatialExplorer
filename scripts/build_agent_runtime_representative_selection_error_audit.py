#!/usr/bin/env python
"""Build a no-execution Representative5 selection-error audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.representative_selection_error_audit import (
    write_representative_selection_error_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = (
    ROOT
    / "outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/"
    "postrun_gatefix_20260612_svg_truth_kendall_rearbitrated"
)
DEFAULT_FEEDBACK = DEFAULT_BASE / "representative_top4_llm_selection_feedback_report.v1.json"
DEFAULT_GAP = DEFAULT_BASE / "representative_top4_paper_target_gap_report.v1.json"
DEFAULT_CLAIM_GATE = DEFAULT_BASE / "agent_runtime_postrun_claim_gate.v1.json"
DEFAULT_OUT_JSON = ROOT / "docs/representative5_selection_error_audit.v1.json"
DEFAULT_OUT_MD = ROOT / "docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md"


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llm-selection-feedback", type=Path, default=DEFAULT_FEEDBACK)
    parser.add_argument("--paper-target-gap", type=Path, default=DEFAULT_GAP)
    parser.add_argument("--claim-gate", type=Path, default=DEFAULT_CLAIM_GATE)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    feedback_path = _resolve(args.llm_selection_feedback)
    gap_path = _resolve(args.paper_target_gap)
    claim_gate_path = _resolve(args.claim_gate)
    out_json = _resolve(args.out_json)
    out_md = _resolve(args.out_md)
    payload = write_representative_selection_error_audit(
        llm_selection_feedback=_load_json(feedback_path),
        paper_target_gap_report=_load_json(gap_path),
        claim_gate=_load_json(claim_gate_path),
        out_json=out_json,
        out_md=out_md,
    )
    print(f"wrote {out_json}")
    print(f"wrote {out_md}")
    print(
        "top1_metric_best={hit}/{tasks} topn_metric_best={coverage}/{tasks} "
        "paper_targets={beaten}/{targets}".format(
            hit=payload["top1_metric_best_hit_count"],
            coverage=payload["topn_metric_best_coverage_count"],
            tasks=payload["task_count"],
            beaten=payload["paper_targets_beaten_count"],
            targets=payload["paper_target_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
