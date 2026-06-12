#!/usr/bin/env python
"""Build a no-execution preflight gate for real Agent leaderboard runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.preflight_gate import (
    build_real_run_preflight_gate,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_SCORING = DEFAULT_DIR / "agent_runtime_scoring_arbitration_gate.v1.json"
DEFAULT_CONSISTENCY = DEFAULT_DIR / "agent_runtime_consistency_audit.v1.json"
DEFAULT_DEPENDENCY_AUDIT = DEFAULT_DIR / "agent_runtime_artifact_dependency_audit.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_real_run_preflight_gate.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--scoring-gate", type=Path, default=DEFAULT_SCORING)
    parser.add_argument("--consistency-audit", type=Path, default=DEFAULT_CONSISTENCY)
    parser.add_argument(
        "--artifact-dependency-audit",
        type=Path,
        default=DEFAULT_DEPENDENCY_AUDIT,
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--user-confirmed",
        action="store_true",
        help="Record explicit user approval for a future real run. This script still executes nothing.",
    )
    args = parser.parse_args()

    gate = build_real_run_preflight_gate(
        execution_manifest=json.loads(args.execution_manifest.read_text(encoding="utf-8")),
        scoring_gate=json.loads(args.scoring_gate.read_text(encoding="utf-8")),
        consistency_audit=json.loads(args.consistency_audit.read_text(encoding="utf-8")),
        artifact_dependency_audit=json.loads(
            args.artifact_dependency_audit.read_text(encoding="utf-8")
        ),
        user_confirmed=args.user_confirmed,
    )
    payload = gate.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "real_run_allowed={allowed} tasks={tasks} "
        "artifact_dependency_audit_status={dependency_status} "
        "executes_tools={executes} would_execute={would_execute} "
        "would_score={would_score}".format(
            allowed=payload["real_run_allowed"],
            tasks=payload["task_count"],
            dependency_status=payload["artifact_dependency_audit_status"],
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
            would_score=payload["would_score"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    print("blocker_counts=" + json.dumps(payload["blocker_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
