#!/usr/bin/env python
"""Build a no-execution dependency audit for retained Agent runtime artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.artifact_dependency_audit import (
    build_artifact_dependency_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_artifact_dependency_audit.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    audit = build_artifact_dependency_audit(args.artifact_dir, project_root=ROOT)
    payload = audit.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"wrote {args.out}")
    print(
        "status={status} artifact_count={artifact_count} executes_tools={executes} "
        "would_execute={would_execute} would_score={would_score} "
        "would_update_selection={would_update_selection}".format(
            status=payload["audit_status"],
            artifact_count=payload["artifact_count"],
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
            would_score=payload["would_score"],
            would_update_selection=payload["would_update_selection"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    print("error_counts=" + json.dumps(payload["error_counts"], sort_keys=True))
    print("warning_counts=" + json.dumps(payload["warning_counts"], sort_keys=True))
    return 0 if payload["audit_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
