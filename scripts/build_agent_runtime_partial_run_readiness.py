#!/usr/bin/env python
"""Build a no-execution preview for future confirmed partial Agent runtime runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.partial_run_readiness import (
    build_partial_run_readiness_preview,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_PREFLIGHT = DEFAULT_DIR / "agent_runtime_real_run_preflight_gate.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_partial_run_readiness.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--preflight", type=Path, default=DEFAULT_PREFLIGHT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    preview = build_partial_run_readiness_preview(
        execution_manifest=json.loads(args.execution_manifest.read_text(encoding="utf-8")),
        preflight_gate=json.loads(args.preflight.read_text(encoding="utf-8")),
    )
    payload = preview.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "preview_status={status} runnable_tasks={tasks} runnable_commands={commands} "
        "skipped_tasks={skipped} executes_tools={executes} would_execute={would}".format(
            status=payload["preview_status"],
            tasks=payload["runnable_task_count"],
            commands=payload["runnable_command_count"],
            skipped=payload["skipped_task_count"],
            executes=payload["executes_tools"],
            would=payload["would_execute"],
        )
    )
    print("blocker_counts=" + json.dumps(payload["blocker_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
