#!/usr/bin/env python
"""Build a no-execution Agent runtime execution manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.execution_manifest import (
    build_execution_manifest,
)
from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)
from spatial_explorer.agent_runtime.resource_readiness import build_readiness_report

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs/leaderboard10_20260609/leaderboard10_manifest.v1.json"
DEFAULT_OUT = ROOT / "docs/leaderboard10_20260609/agent_runtime_execution_manifest.v1.json"
DEFAULT_OUTPUT_ROOT = "outputs/agent_runtime_leaderboard10"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--top-n", type=int, default=4)
    parser.add_argument("--output-root", default=DEFAULT_OUTPUT_ROOT)
    args = parser.parse_args()

    plan = build_leaderboard10_dry_run_plan(args.manifest, top_n=args.top_n)
    readiness = build_readiness_report(plan, manifest_path=args.manifest, root=ROOT)
    manifest = build_execution_manifest(
        plan,
        readiness,
        root=ROOT,
        output_root=args.output_root,
    )
    payload = manifest.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "tasks={tasks} commands={commands} executes_tools={executes} would_execute={would}".format(
            tasks=payload["task_count"],
            commands=payload["command_count"],
            executes=payload["executes_tools"],
            would=payload["would_execute"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
