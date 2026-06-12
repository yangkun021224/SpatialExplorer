#!/usr/bin/env python
"""Build a no-execution shadow report for data-feature selection ranking."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_shadow_ranking import (
    build_selection_shadow_ranking_report,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SELECTION_REPORT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_report.v1.json"
)
DEFAULT_MANIFEST = ROOT / "docs/leaderboard10_20260609/leaderboard10_manifest.v1.json"
DEFAULT_OUT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_shadow_ranking.v1.json"
)


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _relative_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection-report", type=Path, default=DEFAULT_SELECTION_REPORT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    selection_report_path = _resolve(args.selection_report)
    manifest_path = _resolve(args.manifest)
    out = _resolve(args.out)
    selection_report = json.loads(selection_report_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    report = build_selection_shadow_ranking_report(
        selection_report=selection_report,
        leaderboard_manifest=manifest,
        selection_report_source=_relative_path(selection_report_path),
        manifest_source=_relative_path(manifest_path),
    )
    payload = report.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "tasks={tasks} order_changed={changed} executes_tools={executes} "
        "would_execute={would_execute} would_score={would_score} "
        "would_update_selection={would_update}".format(
            tasks=payload["task_count"],
            changed=payload["order_changed_count"],
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
            would_score=payload["would_score"],
            would_update=payload["would_update_selection"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
