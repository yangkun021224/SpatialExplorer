#!/usr/bin/env python
"""Build a no-execution consistency audit for the Core8 pipeline blueprint."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.core8_pipeline_consistency import (
    build_core8_pipeline_consistency_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BLUEPRINT = ROOT / "docs/agent_runtime_core8_pipeline_blueprint.v1.json"
DEFAULT_OUT = ROOT / "docs/agent_runtime_core8_pipeline_consistency.v1.json"


def _relative_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blueprint", type=Path, default=DEFAULT_BLUEPRINT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    blueprint_path = (
        args.blueprint if args.blueprint.is_absolute() else ROOT / args.blueprint
    )
    out = args.out if args.out.is_absolute() else ROOT / args.out
    blueprint = json.loads(blueprint_path.read_text(encoding="utf-8"))
    audit = build_core8_pipeline_consistency_audit(
        blueprint,
        source_path=_relative_path(blueprint_path),
    )
    payload = audit.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "status={status} functions={functions} executes_tools={executes} "
        "would_execute={would_execute} would_score={would_score}".format(
            status=payload["audit_status"],
            functions=payload["function_count"],
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
            would_score=payload["would_score"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    print("issue_counts=" + json.dumps(payload["issue_counts"], sort_keys=True))
    return 0 if payload["audit_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
