#!/usr/bin/env python
"""Build a no-execution review artifact for selection handoff decisions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_handoff_review import (
    build_selection_handoff_review,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SELECTION_REPORT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_report.v1.json"
)
DEFAULT_SHADOW_RANKING = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_shadow_ranking.v1.json"
)
DEFAULT_HANDOFF_GATE = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_handoff_gate.v1.json"
)
DEFAULT_OUT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_handoff_review.v1.json"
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
    parser.add_argument("--shadow-ranking", type=Path, default=DEFAULT_SHADOW_RANKING)
    parser.add_argument("--handoff-gate", type=Path, default=DEFAULT_HANDOFF_GATE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    selection_path = _resolve(args.selection_report)
    shadow_path = _resolve(args.shadow_ranking)
    gate_path = _resolve(args.handoff_gate)
    out = _resolve(args.out)
    review = build_selection_handoff_review(
        selection_report=json.loads(selection_path.read_text(encoding="utf-8")),
        shadow_ranking=json.loads(shadow_path.read_text(encoding="utf-8")),
        handoff_gate=json.loads(gate_path.read_text(encoding="utf-8")),
        selection_report_source=_relative_path(selection_path),
        shadow_ranking_source=_relative_path(shadow_path),
        handoff_gate_source=_relative_path(gate_path),
    )
    payload = review.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} recommended_action={action} changed_tasks={changed} "
        "executes_tools={executes} would_update_selection={would_update}".format(
            status=payload["review_status"],
            action=payload["recommended_action"],
            changed=payload["changed_task_count"],
            executes=payload["executes_tools"],
            would_update=payload["would_update_selection"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
