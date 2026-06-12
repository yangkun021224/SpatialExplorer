#!/usr/bin/env python
"""Re-arbitrate an Agent runtime post-run from existing candidate outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.postrun_rearbitration import (
    re_arbitrate_postrun_execution,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = ROOT / "outputs/representative_tuning_20260611/fresh_llm_overlay_20260612"
DEFAULT_POSTRUN = DEFAULT_BASE / "postrun/agent_runtime_postrun_execution.v1.json"
DEFAULT_SCORING = (
    DEFAULT_BASE / "inputs/representative_top4_llm_overlay_scoring_arbitration_gate.v1.json"
)
DEFAULT_OUT = DEFAULT_BASE / "postrun_gatefix_20260612_svg_truth_kendall_rearbitrated"


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postrun-execution", type=Path, default=DEFAULT_POSTRUN)
    parser.add_argument("--scoring-gate", type=Path, default=DEFAULT_SCORING)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    postrun_path = _resolve(args.postrun_execution)
    scoring_path = _resolve(args.scoring_gate)
    out_dir = _resolve(args.out_dir)
    payload = re_arbitrate_postrun_execution(
        postrun_execution=_load_json(postrun_path),
        scoring_gate=_load_json(scoring_path),
        output_dir=out_dir,
    )
    print(out_dir / "agent_runtime_postrun_execution.v1.json")
    print(
        "tasks={tasks} commands_reused={commands} executed_commands={executed}".format(
            tasks=payload["task_count"],
            commands=payload["skipped_completed_count"],
            executed=payload["executed_command_count"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
