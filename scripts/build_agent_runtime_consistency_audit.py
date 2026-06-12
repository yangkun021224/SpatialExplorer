#!/usr/bin/env python
"""Build a no-execution consistency audit across Agent runtime artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.consistency_audit import (
    build_runtime_consistency_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_ARTIFACTS = {
    "selection": "agent_runtime_selection_report.v1.json",
    "dry_run": "agent_runtime_dry_run_plan.v1.json",
    "readiness": "agent_runtime_readiness_report.v1.json",
    "execution": "agent_runtime_execution_manifest.v1.json",
    "scoring_gate": "agent_runtime_scoring_arbitration_gate.v1.json",
    "scorer_preflight": "agent_runtime_scorer_preflight.v1.json",
}
DEFAULT_OPTIONAL_ARTIFACTS = {
    "hybrid_policy_spec": "agent_runtime_selection_hybrid_policy_spec.v1.json",
}
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_consistency_audit.v1.json"


def _relative_path(path: Path) -> str:
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    paths = {
        layer: args.artifact_dir / filename
        for layer, filename in DEFAULT_ARTIFACTS.items()
    }
    optional_paths = {
        layer: args.artifact_dir / filename
        for layer, filename in DEFAULT_OPTIONAL_ARTIFACTS.items()
        if (args.artifact_dir / filename).exists()
    }
    artifacts = {
        layer: json.loads(path.read_text(encoding="utf-8"))
        for layer, path in paths.items()
    }
    artifacts.update(
        {
            layer: json.loads(path.read_text(encoding="utf-8"))
            for layer, path in optional_paths.items()
        }
    )
    audit = build_runtime_consistency_audit(
        artifacts,
        source_paths={
            layer: _relative_path(path)
            for layer, path in {**paths, **optional_paths}.items()
        },
    )
    payload = audit.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "status={status} tasks={tasks} executes_tools={executes} "
        "would_execute={would_execute} would_score={would_score}".format(
            status=payload["audit_status"],
            tasks=payload["task_count"],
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
