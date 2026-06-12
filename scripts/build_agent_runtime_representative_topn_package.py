#!/usr/bin/env python
"""Build an isolated representative top-N Agent runtime input package."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.representative_topn_package import (
    DEFAULT_REPRESENTATIVE_LEADERBOARD_IDS,
    DEFAULT_REPRESENTATIVE_OUTPUT_ROOT,
    build_representative_topn_package,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_EXECUTION = DEFAULT_DIR / "agent_runtime_execution_manifest.v1.json"
DEFAULT_SCORING = DEFAULT_DIR / "agent_runtime_scoring_arbitration_gate.v1.json"
DEFAULT_CONSISTENCY = DEFAULT_DIR / "agent_runtime_consistency_audit.v1.json"
DEFAULT_OUT_DIR = ROOT / "outputs/agent_runtime_representative_top4_20260611"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-manifest", type=Path, default=DEFAULT_EXECUTION)
    parser.add_argument("--scoring-gate", type=Path, default=DEFAULT_SCORING)
    parser.add_argument("--consistency-audit", type=Path, default=DEFAULT_CONSISTENCY)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-n", type=int, default=4)
    parser.add_argument(
        "--leaderboard-id",
        action="append",
        dest="leaderboard_ids",
        help="Representative leaderboard id. May be passed multiple times.",
    )
    args = parser.parse_args()

    ids = args.leaderboard_ids or list(DEFAULT_REPRESENTATIVE_LEADERBOARD_IDS)
    output_root = args.out_dir / "candidate_outputs"
    package = build_representative_topn_package(
        execution_manifest=_load_json(args.execution_manifest),
        scoring_gate=_load_json(args.scoring_gate),
        consistency_audit=_load_json(args.consistency_audit),
        representative_ids=ids,
        output_root=output_root,
        top_n=args.top_n,
        source_execution_path=args.execution_manifest,
        source_scoring_path=args.scoring_gate,
        source_consistency_path=args.consistency_audit,
        repo_root=ROOT,
    )
    payload = package.to_dict()

    inputs_dir = args.out_dir / "inputs"
    prefix = f"representative_top{args.top_n}"
    _write_json(args.out_dir / "representative_topn_package.v1.json", payload)
    _write_json(inputs_dir / f"{prefix}_execution_manifest.v1.json", payload["execution_manifest"])
    _write_json(inputs_dir / f"{prefix}_scoring_arbitration_gate.v1.json", payload["scoring_gate"])
    _write_json(inputs_dir / f"{prefix}_confirmed_preflight_gate.v1.json", payload["confirmed_preflight_gate"])
    _write_json(inputs_dir / f"{prefix}_partial_run_readiness.v1.json", payload["partial_run_readiness"])
    _write_json(inputs_dir / f"{prefix}_partial_run_command_audit.v1.json", payload["partial_run_command_audit"])
    _write_json(inputs_dir / f"{prefix}_consistency_audit.v1.json", payload["consistency_audit"])

    print(f"wrote {args.out_dir / 'representative_topn_package.v1.json'}")
    print(
        "package_id={package_id} tasks={tasks} commands={commands} "
        "preflight_allowed={allowed} audit_status={audit}".format(
            package_id=payload["package_id"],
            tasks=payload["task_count"],
            commands=payload["command_count"],
            allowed=payload["confirmed_preflight_gate"]["real_run_allowed"],
            audit=payload["partial_run_command_audit"]["audit_status"],
        )
    )
    if payload["partial_run_command_audit"]["audit_status"] == "failed":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
