#!/usr/bin/env python
"""Build a no-execution hybrid selection policy specification artifact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.selection_hybrid_policy_spec import (
    build_selection_hybrid_policy_spec,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HYBRID_POLICY_CONTRACT = (
    ROOT
    / "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_policy_contract.v1.json"
)
DEFAULT_HYBRID_PREVIEW = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_preview.v1.json"
)
DEFAULT_OUT = (
    ROOT
    / "docs/leaderboard10_20260609/agent_runtime_selection_hybrid_policy_spec.v1.json"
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
        "--hybrid-policy-contract",
        type=Path,
        default=DEFAULT_HYBRID_POLICY_CONTRACT,
    )
    parser.add_argument("--hybrid-preview", type=Path, default=DEFAULT_HYBRID_PREVIEW)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--policy-update-explicit",
        action="store_true",
        help="Mark the hybrid policy update as explicit and allow report rebuild only when the contract is activation-ready.",
    )
    args = parser.parse_args()

    contract_path = _resolve(args.hybrid_policy_contract)
    preview_path = _resolve(args.hybrid_preview)
    out = _resolve(args.out)
    spec = build_selection_hybrid_policy_spec(
        hybrid_policy_contract=json.loads(contract_path.read_text(encoding="utf-8")),
        hybrid_preview=json.loads(preview_path.read_text(encoding="utf-8")),
        contract_source=_relative_path(contract_path),
        preview_source=_relative_path(preview_path),
        policy_update_explicit=args.policy_update_explicit,
    )
    payload = spec.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} activation_allowed={allowed} blocked_counts={blocked} "
        "review_required_counts={review} executes_tools={executes} "
        "would_update_selection={would_update}".format(
            status=payload["spec_status"],
            allowed=payload["activation_allowed"],
            blocked=json.dumps(payload["blocked_counts"], sort_keys=True),
            review=json.dumps(payload["review_required_counts"], sort_keys=True),
            executes=payload["executes_tools"],
            would_update=payload["would_update_selection"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
