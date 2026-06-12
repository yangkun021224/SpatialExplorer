#!/usr/bin/env python
"""Run the Agent runtime execution manifest.

Default mode is dry-run. Real subprocess execution requires --confirm and a
preflight gate whose global and task-level gates allow execution.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.executor import run_agent_runtime_executor


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_SCORING = DEFAULT_DIR / "agent_runtime_scoring_arbitration_gate.v1.json"
DEFAULT_PREFLIGHT = DEFAULT_DIR / "agent_runtime_real_run_preflight_gate.v1.json"
DEFAULT_OUT = ROOT / "outputs/agent_runtime_postrun"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--scoring-gate", type=Path, default=DEFAULT_SCORING)
    parser.add_argument("--preflight-gate", type=Path, default=DEFAULT_PREFLIGHT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Actually run planned commands when the preflight gate allows it.",
    )
    parser.add_argument(
        "--max-workers",
        type=int,
        default=1,
        help="Maximum planned commands to execute concurrently within each task.",
    )
    parser.add_argument(
        "--force-postprocess",
        action="store_true",
        help=(
            "Refresh metrics and artifact validation for completed candidate "
            "directories without rerunning completed subprocesses."
        ),
    )
    parser.add_argument(
        "--postprocess-only",
        action="store_true",
        help=(
            "Only refresh post-run metrics/validation for existing candidate "
            "directories. Never start planned tool subprocesses."
        ),
    )
    args = parser.parse_args()

    payload = run_agent_runtime_executor(
        execution_manifest=_load_json(args.execution_manifest),
        scoring_gate=_load_json(args.scoring_gate),
        preflight_gate=_load_json(args.preflight_gate),
        confirm=args.confirm,
        output_dir=args.out_dir,
        max_workers=args.max_workers,
        force_postprocess=args.force_postprocess,
        postprocess_only=args.postprocess_only,
    )
    print(
        "executed={executed} reason={reason} planned_commands={planned} "
        "executed_commands={executed_commands} skipped_completed={skipped}".format(
            executed=payload.get("executed"),
            reason=payload.get("reason", ""),
            planned=payload.get("planned_command_count", 0),
            executed_commands=payload.get("executed_command_count", 0),
            skipped=payload.get("skipped_completed_count", 0),
        )
    )
    if payload.get("executed"):
        print(args.out_dir / "agent_runtime_postrun_execution.v1.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
