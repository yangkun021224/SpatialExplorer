#!/usr/bin/env python
"""Build a no-execution audit of scorer input resource resolution candidates."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.scorer_input_resolution_audit import (
    build_scorer_input_resolution_audit,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_SCORER_INPUT_AUDIT = DEFAULT_DIR / "agent_runtime_scorer_input_audit.v1.json"
DEFAULT_SDD_TRUTH_EXPORT = DEFAULT_DIR / "agent_runtime_sdd_truth_export.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_scorer_input_resolution_audit.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--scorer-input-audit", type=Path, default=DEFAULT_SCORER_INPUT_AUDIT)
    parser.add_argument("--sdd-truth-export", type=Path, default=DEFAULT_SDD_TRUTH_EXPORT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    sdd_truth_export = None
    if args.sdd_truth_export.is_file():
        sdd_truth_export = json.loads(args.sdd_truth_export.read_text(encoding="utf-8"))
    audit = build_scorer_input_resolution_audit(
        execution_manifest=json.loads(args.execution_manifest.read_text(encoding="utf-8")),
        scorer_input_audit=json.loads(args.scorer_input_audit.read_text(encoding="utf-8")),
        sdd_truth_export=sdd_truth_export,
        repo_root=ROOT,
    )
    payload = audit.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "resolution_status={status} commands={commands} directly_mappable={direct} "
        "requires_export={export} missing={missing} executes_tools={executes} "
        "would_score={would_score}".format(
            status=payload["resolution_status"],
            commands=payload["command_count"],
            direct=payload["directly_mappable_missing_command_count"],
            export=payload["requires_export_command_count"],
            missing=payload["missing_candidate_command_count"],
            executes=payload["executes_tools"],
            would_score=payload["would_score"],
        )
    )
    print("status_counts=" + json.dumps(payload["status_counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
