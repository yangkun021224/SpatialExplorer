#!/usr/bin/env python
"""Build a no-execution gate for scorer input manifest mapping."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_mapping_gate import (
    build_scorer_input_mapping_gate,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_MAPPING_PREVIEW = (
    DEFAULT_DIR / "agent_runtime_scorer_input_manifest_mapping_preview.v1.json"
)
DEFAULT_CCI_SCOPE_RESOLUTION_AUDIT = (
    DEFAULT_DIR / "agent_runtime_cci_scope_resolution_audit.v1.json"
)
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_scorer_input_mapping_gate.v1.json"


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def _relative_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapping-preview", type=Path, default=DEFAULT_MAPPING_PREVIEW)
    parser.add_argument(
        "--cci-scope-resolution-audit",
        type=Path,
        default=DEFAULT_CCI_SCOPE_RESOLUTION_AUDIT,
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    mapping_preview_path = _resolve(args.mapping_preview)
    cci_scope_path = _resolve(args.cci_scope_resolution_audit)
    out = _resolve(args.out)
    cci_scope_resolution_audit = None
    if cci_scope_path.is_file():
        cci_scope_resolution_audit = json.loads(cci_scope_path.read_text(encoding="utf-8"))
    gate = build_scorer_input_mapping_gate(
        mapping_preview=json.loads(mapping_preview_path.read_text(encoding="utf-8")),
        cci_scope_resolution_audit=cci_scope_resolution_audit,
        mapping_preview_source=_relative_path(mapping_preview_path),
        cci_scope_resolution_audit_source=(
            _relative_path(cci_scope_path) if cci_scope_path.is_file() else ""
        ),
    )
    payload = gate.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} apply_allowed={allowed} eligible={eligible} "
        "review_required={review_required} blocked={blocked} "
        "cci_scope_status={cci_scope_status} executes_tools={executes} "
        "would_apply_manifest_changes={would_apply}".format(
            status=payload["gate_status"],
            allowed=payload["apply_allowed"],
            eligible=payload["eligible_mapping_count"],
            review_required=payload["review_required_mapping_count"],
            blocked=payload["blocked_mapping_count"],
            cci_scope_status=payload["cci_scope_resolution_status"],
            executes=payload["executes_tools"],
            would_apply=payload["would_apply_manifest_changes"],
        )
    )
    print("gate_counts=" + json.dumps(payload["gate_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
