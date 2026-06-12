#!/usr/bin/env python
"""Build a no-execution audit of Agent runtime selection metadata readiness."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_capability_audit import (
    build_selection_capability_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SELECTION_REPORT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_report.v1.json"
)
DEFAULT_OUT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_capability_audit.v1.json"
)


def _relative_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-report", type=Path, default=DEFAULT_SELECTION_REPORT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    report_path = (
        args.selection_report
        if args.selection_report.is_absolute()
        else ROOT / args.selection_report
    )
    out = args.out if args.out.is_absolute() else ROOT / args.out
    report = json.loads(report_path.read_text(encoding="utf-8"))
    audit = build_selection_capability_audit(
        report,
        source_path=_relative_path(report_path),
    )
    payload = audit.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} candidates={candidates} executes_tools={executes} "
        "would_execute={would_execute} would_score={would_score}".format(
            status=payload["audit_status"],
            candidates=payload["candidate_count"],
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
            would_score=payload["would_score"],
        )
    )
    print("blocker_counts=" + json.dumps(payload["blocker_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
