#!/usr/bin/env python
"""Build the strict dry-run Agent runtime plan for selected leaderboards."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs/leaderboard10_20260609/leaderboard10_manifest.v1.json"
DEFAULT_OUT = ROOT / "docs/leaderboard10_20260609/agent_runtime_dry_run_plan.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--top-n", type=int, default=4)
    args = parser.parse_args()

    plan = build_leaderboard10_dry_run_plan(args.manifest, top_n=args.top_n)
    payload = plan.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"wrote {args.out}")
    print(f"tasks={payload['task_count']} executes_tools={payload['executes_tools']}")
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
