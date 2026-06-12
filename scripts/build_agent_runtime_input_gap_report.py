#!/usr/bin/env python
"""Build a no-execution report for unresolved Agent runtime inputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.input_gap_report import build_input_gap_report


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PREFLIGHT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_real_run_preflight_gate.v1.json"
)
DEFAULT_OUT = ROOT / "docs/leaderboard10_20260609/agent_runtime_input_gap_report.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", type=Path, default=DEFAULT_PREFLIGHT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    preflight = json.loads(args.preflight.read_text(encoding="utf-8"))
    report = build_input_gap_report(preflight)
    payload = report.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "tasks={tasks} unresolved={unresolved} executes_tools={executes} would_execute={would}".format(
            tasks=payload["task_count"],
            unresolved=payload["unresolved_required_input_count"],
            executes=payload["executes_tools"],
            would=payload["would_execute"],
        )
    )
    print("gap_category_counts=" + json.dumps(payload["gap_category_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
