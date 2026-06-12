#!/usr/bin/env python
"""Build a prioritized fix plan from representative real-run gap reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.representative_gap_fix_plan import (
    write_representative_gap_fix_plan,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = ROOT / "outputs/agent_runtime_representative_top4_20260611/postrun_reprocessed_20260611_alignment_scope"
DEFAULT_STATUS = DEFAULT_BASE / "representative_topn_status_report.v1.json"
DEFAULT_GAP = DEFAULT_BASE / "representative_top4_paper_target_gap_report.v1.json"
DEFAULT_OUT_JSON = DEFAULT_BASE / "representative_gap_fix_plan.v1.json"
DEFAULT_OUT_MD = DEFAULT_BASE / "REPRESENTATIVE_GAP_FIX_PLAN.md"


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status-report", type=Path, default=DEFAULT_STATUS)
    parser.add_argument("--paper-gap-report", type=Path, default=DEFAULT_GAP)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = parser.parse_args()

    status_path = _resolve(args.status_report)
    gap_path = _resolve(args.paper_gap_report)
    out_json = _resolve(args.out_json)
    out_md = _resolve(args.out_md)
    payload = write_representative_gap_fix_plan(
        status_report=_load_json(status_path),
        paper_gap_report=_load_json(gap_path),
        out_json=out_json,
        out_md=out_md,
    )
    print(f"wrote {out_json}")
    print(f"wrote {out_md}")
    print(f"tasks={payload['task_count']} priority_counts={payload['priority_counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
