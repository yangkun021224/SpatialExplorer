#!/usr/bin/env python
"""Build a no-execution scorer preflight report for Agent runtime metrics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)
from spatial_explorer.agent_runtime.scorer_preflight import (
    build_scorer_preflight_report,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_MANIFEST = DEFAULT_DIR / "leaderboard10_manifest.v1.json"
DEFAULT_SCORING_GATE = DEFAULT_DIR / "agent_runtime_scoring_arbitration_gate.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_scorer_preflight.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--scoring-gate", type=Path, default=DEFAULT_SCORING_GATE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--top-n", type=int, default=4)
    args = parser.parse_args()

    dry_run = build_leaderboard10_dry_run_plan(args.manifest, top_n=args.top_n)
    scoring_gate = json.loads(args.scoring_gate.read_text(encoding="utf-8"))
    report = build_scorer_preflight_report(dry_run, scoring_gate=scoring_gate)
    payload = report.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "tasks={tasks} unsupported={unsupported} status_counts={status_counts} "
        "executes_tools={executes} would_score={would_score}".format(
            tasks=payload["task_count"],
            unsupported=payload["unsupported_metric_count"],
            status_counts=json.dumps(payload["status_counts"], sort_keys=True),
            executes=payload["executes_tools"],
            would_score=payload["would_score"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
