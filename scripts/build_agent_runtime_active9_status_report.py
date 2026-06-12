#!/usr/bin/env python
"""Build the current active-9 and representative real-run status report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.active9_status_report import (
    build_active9_status_report,
    render_active9_status_report_markdown,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_REPRESENTATIVE_CLAIM_GATE = (
    ROOT
    / "outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/agent_runtime_postrun_claim_gate.v1.json"
)
DEFAULT_REPRESENTATIVE_PAPER_TARGET_GAP = (
    ROOT
    / "outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/representative_top4_paper_target_gap_report.v1.json"
)
DEFAULT_OUT_JSON = DEFAULT_DIR / "agent_runtime_active9_status_report.v1.json"
DEFAULT_OUT_MD = DEFAULT_DIR / "AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument(
        "--representative-claim-gate",
        type=Path,
        default=DEFAULT_REPRESENTATIVE_CLAIM_GATE,
    )
    parser.add_argument(
        "--representative-paper-target-gap",
        type=Path,
        default=DEFAULT_REPRESENTATIVE_PAPER_TARGET_GAP,
    )
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    payload = build_active9_status_report(
        manifest=_load_json(args.root_dir / "leaderboard10_manifest.v1.json"),
        readiness_handoff=_load_json(
            args.root_dir / "agent_runtime_real_run_readiness_handoff.v1.json"
        ),
        scorer_preflight=_load_json(args.root_dir / "agent_runtime_scorer_preflight.v1.json"),
        representative_claim_gate=_load_json(args.representative_claim_gate),
        representative_paper_target_gap_report=_load_json(
            args.representative_paper_target_gap
        ),
    )
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(
        render_active9_status_report_markdown(payload),
        encoding="utf-8",
    )
    print(f"wrote {args.out_json}")
    print(f"wrote {args.out_md}")
    print(
        "active={active} excluded={excluded} representatives={ready}/{total} "
        "unsupported_metrics={unsupported}".format(
            active=payload["active_leaderboard_count"],
            excluded=payload["excluded_leaderboard_count"],
            ready=payload["representative_claim_ready_count"],
            total=payload["representative_task_count"],
            unsupported=payload["unsupported_metric_warning_count"],
        )
    )
    return 0 if payload["manifest_scope_status"] == "aligned" else 1


if __name__ == "__main__":
    raise SystemExit(main())
