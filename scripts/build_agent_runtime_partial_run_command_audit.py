#!/usr/bin/env python
"""Build a no-execution audit of future confirmed partial-run commands."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.partial_run_command_audit import (
    build_partial_run_command_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_PREFLIGHT = DEFAULT_DIR / "agent_runtime_real_run_preflight_gate.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_partial_run_command_audit.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--preflight", type=Path, default=DEFAULT_PREFLIGHT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    audit = build_partial_run_command_audit(
        execution_manifest=json.loads(args.execution_manifest.read_text(encoding="utf-8")),
        preflight_gate=json.loads(args.preflight.read_text(encoding="utf-8")),
        repo_root=ROOT,
    )
    payload = audit.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "audit_status={status} runnable_tasks={tasks} audited_commands={commands} "
        "executes_tools={executes} would_execute={would}".format(
            status=payload["audit_status"],
            tasks=payload["runnable_task_count"],
            commands=payload["audited_command_count"],
            executes=payload["executes_tools"],
            would=payload["would_execute"],
        )
    )
    print("error_counts=" + json.dumps(payload["error_counts"], sort_keys=True))
    print("warning_counts=" + json.dumps(payload["warning_counts"], sort_keys=True))
    return 0 if payload["audit_status"] != "failed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
