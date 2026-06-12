#!/usr/bin/env python
"""Build a no-execution activation contract for hybrid selection policy."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_hybrid_policy_contract import (
    build_selection_hybrid_policy_contract,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HYBRID_PREVIEW = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_preview.v1.json"
)
DEFAULT_HANDOFF_REVIEW = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_handoff_review.v1.json"
)
DEFAULT_OUT = (
    ROOT
    / "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_policy_contract.v1.json"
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
    parser.add_argument("--hybrid-preview", type=Path, default=DEFAULT_HYBRID_PREVIEW)
    parser.add_argument("--handoff-review", type=Path, default=DEFAULT_HANDOFF_REVIEW)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    preview_path = _resolve(args.hybrid_preview)
    review_path = _resolve(args.handoff_review)
    out = _resolve(args.out)
    contract = build_selection_hybrid_policy_contract(
        hybrid_preview=json.loads(preview_path.read_text(encoding="utf-8")),
        handoff_review=json.loads(review_path.read_text(encoding="utf-8")),
        hybrid_preview_source=_relative_path(preview_path),
        handoff_review_source=_relative_path(review_path),
    )
    payload = contract.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} activation_allowed={allowed} gate_counts={gate_counts} "
        "executes_tools={executes} would_update_selection={would_update}".format(
            status=payload["contract_status"],
            allowed=payload["activation_allowed"],
            gate_counts=json.dumps(payload["gate_counts"], sort_keys=True),
            executes=payload["executes_tools"],
            would_update=payload["would_update_selection"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
