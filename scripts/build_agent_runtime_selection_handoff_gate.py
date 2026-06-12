#!/usr/bin/env python
"""Build a no-execution gate for selection-ranking handoff."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_handoff_gate import (
    build_selection_handoff_gate,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAPABILITY_AUDIT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_capability_audit.v1.json"
)
DEFAULT_SHADOW_RANKING = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_shadow_ranking.v1.json"
)
DEFAULT_OUT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_handoff_gate.v1.json"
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
    parser.add_argument(
        "--capability-audit",
        type=Path,
        default=DEFAULT_CAPABILITY_AUDIT,
    )
    parser.add_argument(
        "--shadow-ranking",
        type=Path,
        default=DEFAULT_SHADOW_RANKING,
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    capability_path = _resolve(args.capability_audit)
    shadow_path = _resolve(args.shadow_ranking)
    out = _resolve(args.out)
    gate = build_selection_handoff_gate(
        capability_audit=json.loads(capability_path.read_text(encoding="utf-8")),
        shadow_ranking=json.loads(shadow_path.read_text(encoding="utf-8")),
        capability_audit_source=_relative_path(capability_path),
        shadow_ranking_source=_relative_path(shadow_path),
    )
    payload = gate.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} auto_handoff_allowed={allowed} tasks={tasks} "
        "order_changed={changed} executes_tools={executes} "
        "would_update_selection={would_update}".format(
            status=payload["handoff_status"],
            allowed=payload["auto_handoff_allowed"],
            tasks=payload["task_count"],
            changed=payload["order_changed_count"],
            executes=payload["executes_tools"],
            would_update=payload["would_update_selection"],
        )
    )
    print("blocker_counts=" + json.dumps(payload["blocker_counts"], sort_keys=True))
    print("warning_counts=" + json.dumps(payload["warning_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
