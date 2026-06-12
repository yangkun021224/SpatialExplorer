#!/usr/bin/env python
"""Export SDD scorer truth CSVs from the retained multi-slice input contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.sdd_truth_export import build_sdd_truth_export_report


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_INPUT_CONTRACT = DEFAULT_DIR / "agent_runtime_sdd_multislice_input_contract.v1.json"
DEFAULT_TRUTH_DIR = DEFAULT_DIR / "truth/sdd"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_sdd_truth_export.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-contract", type=Path, default=DEFAULT_INPUT_CONTRACT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_TRUTH_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--leaderboard-id", action="append", default=[])
    args = parser.parse_args()

    report = build_sdd_truth_export_report(
        input_contract_path=args.input_contract,
        out_dir=args.out_dir,
        repo_root=ROOT,
        leaderboard_ids=list(args.leaderboard_id),
    )
    payload = report.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "report_status={status} tasks={tasks} status_counts={counts} "
        "executes_tools={executes} would_score={would_score}".format(
            status=payload["report_status"],
            tasks=payload["task_count"],
            counts=json.dumps(payload["status_counts"], sort_keys=True),
            executes=payload["executes_tools"],
            would_score=payload["would_score"],
        )
    )
    return 0 if payload["report_status"] != "failed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
