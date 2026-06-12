#!/usr/bin/env python
"""Build a no-execution Core8/runtime coverage audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.core8_runtime_coverage import (
    build_core8_runtime_coverage_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BLUEPRINT = ROOT / "docs/agent_runtime_core8_pipeline_blueprint.v1.json"
DEFAULT_EXECUTION = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_execution_manifest.v1.json"
)
DEFAULT_SCORING = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_scoring_arbitration_gate.v1.json"
)
DEFAULT_OUT = ROOT / "docs/agent_runtime_core8_runtime_coverage.v1.json"


def _relative_path(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blueprint", type=Path, default=DEFAULT_BLUEPRINT)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--scoring-gate", type=Path, default=DEFAULT_SCORING)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    blueprint_path = _resolve(args.blueprint)
    execution_path = _resolve(args.execution_manifest)
    scoring_path = _resolve(args.scoring_gate)
    out = _resolve(args.out)
    audit = build_core8_runtime_coverage_audit(
        core8_blueprint=json.loads(blueprint_path.read_text(encoding="utf-8")),
        execution_manifest=json.loads(execution_path.read_text(encoding="utf-8")),
        scoring_gate=json.loads(scoring_path.read_text(encoding="utf-8")),
        source_paths={
            "core8_blueprint": _relative_path(blueprint_path),
            "execution_manifest": _relative_path(execution_path),
            "scoring_gate": _relative_path(scoring_path),
        },
        project_root=ROOT,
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
