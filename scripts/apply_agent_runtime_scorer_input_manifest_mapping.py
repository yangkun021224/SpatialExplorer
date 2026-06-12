#!/usr/bin/env python
"""Apply reviewed scorer input mappings to an execution manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_manifest_mapping_preview import (
    apply_scorer_input_manifest_mapping_preview,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_MAPPING_PREVIEW = (
    DEFAULT_DIR / "agent_runtime_scorer_input_manifest_mapping_preview.v1.json"
)
DEFAULT_MAPPING_GATE = DEFAULT_DIR / "agent_runtime_scorer_input_mapping_gate.v1.json"
DEFAULT_OUT = DEFAULT_EXECUTION


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _true_flags(payload: dict, *, keys: tuple[str, ...]) -> list[str]:
    return [key for key in keys if payload.get(key) is True]


def _require_apply_gate(gate: dict) -> None:
    if gate.get("schema_version") != "agent_runtime_scorer_input_mapping_gate.v1":
        raise SystemExit("mapping gate schema mismatch")
    flags = _true_flags(
        gate,
        keys=(
            "executes_tools",
            "would_execute",
            "would_score",
            "would_update_selection",
            "would_apply_manifest_changes",
        ),
    )
    if flags:
        raise SystemExit("mapping gate contains unsafe flags: " + ",".join(flags))
    if gate.get("gate_status") != "apply_ready" or gate.get("apply_allowed") is not True:
        raise SystemExit("mapping gate does not allow apply")


def _mapped_command_count(execution_manifest: dict) -> int:
    return sum(
        1
        for task in execution_manifest.get("tasks") or []
        for command in task.get("planned_commands") or []
        if command.get("scorer_inputs") or {}
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--mapping-preview", type=Path, default=DEFAULT_MAPPING_PREVIEW)
    parser.add_argument("--mapping-gate", type=Path, default=DEFAULT_MAPPING_GATE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    gate = _load_json(args.mapping_gate)
    _require_apply_gate(gate)
    patched = apply_scorer_input_manifest_mapping_preview(
        execution_manifest=_load_json(args.execution_manifest),
        mapping_preview=_load_json(args.mapping_preview),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(patched, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "applied_scorer_inputs={count} executes_tools={executes} would_execute={would}".format(
            count=_mapped_command_count(patched),
            executes=patched.get("executes_tools"),
            would=patched.get("would_execute"),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
