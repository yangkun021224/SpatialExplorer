#!/usr/bin/env python
"""Build a no-execution Agent runtime scoring/arbitration gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.scoring_arbitration_gate import (
    build_scoring_arbitration_gate,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_execution_manifest.v1.json"
)
DEFAULT_OUT = (
    ROOT
    / "docs/leaderboard10_20260609/agent_runtime_scoring_arbitration_gate.v1.json"
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    gate = build_scoring_arbitration_gate(
        manifest,
        source_path=args.manifest.relative_to(ROOT).as_posix()
        if args.manifest.is_relative_to(ROOT)
        else args.manifest.as_posix(),
    )
    payload = gate.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "tasks={tasks} scoring_candidates={candidates} executes_tools={executes} "
        "would_execute={would_execute} would_score={would_score}".format(
            tasks=payload["task_count"],
            candidates=payload["scoring_candidate_count"],
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
            would_score=payload["would_score"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
