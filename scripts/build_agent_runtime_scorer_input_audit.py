#!/usr/bin/env python
"""Build a no-execution audit of scorer input mappings for planned commands."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_audit import build_scorer_input_audit


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_SCORER_PREFLIGHT = DEFAULT_DIR / "agent_runtime_scorer_preflight.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_scorer_input_audit.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--scorer-preflight", type=Path, default=DEFAULT_SCORER_PREFLIGHT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    audit = build_scorer_input_audit(
        execution_manifest=json.loads(args.execution_manifest.read_text(encoding="utf-8")),
        scorer_preflight=json.loads(args.scorer_preflight.read_text(encoding="utf-8")),
    )
    payload = audit.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "audit_status={status} commands={commands} executes_tools={executes} "
        "would_score={would_score}".format(
            status=payload["audit_status"],
            commands=payload["command_count"],
            executes=payload["executes_tools"],
            would_score=payload["would_score"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    print("missing_by_function=" + json.dumps(payload["missing_by_function"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
