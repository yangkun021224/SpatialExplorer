#!/usr/bin/env python
"""Build a no-execution CCI DLPFC S36B multi-slice runner adapter plan."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.cci_multislice_inputs import (
    build_cci_multislice_input_contract,
)
from spatial_explorer.agent_runtime.cci_multislice_runner_plan import (
    build_cci_multislice_runner_plan,
)
from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_MANIFEST = DEFAULT_DIR / "leaderboard10_manifest.v1.json"
DEFAULT_PREPARED = DEFAULT_DIR / "agent_runtime_cci_prepared_h5ad_manifest.v1.json"
DEFAULT_INPUT_CONTRACT = DEFAULT_DIR / "agent_runtime_cci_multislice_input_contract.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_cci_multislice_runner_plan.v1.json"
DEFAULT_OUTPUT_ROOT = "outputs/agent_runtime_leaderboard10"


def _relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--prepared-h5ad-manifest", type=Path, default=DEFAULT_PREPARED)
    parser.add_argument("--input-contract", type=Path, default=DEFAULT_INPUT_CONTRACT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--top-n", type=int, default=4)
    parser.add_argument("--output-root", default=DEFAULT_OUTPUT_ROOT)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    prepared = json.loads(args.prepared_h5ad_manifest.read_text(encoding="utf-8"))
    dry_run = build_leaderboard10_dry_run_plan(args.manifest, top_n=args.top_n)
    input_contract = build_cci_multislice_input_contract(
        manifest.get("leaderboards") or [],
        prepared_h5ad_manifest=prepared,
        root=ROOT,
    )
    plan = build_cci_multislice_runner_plan(
        input_contract,
        dry_run,
        input_contract_path=_relative(args.input_contract),
        output_root=args.output_root,
    )
    payload = plan.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "tasks={tasks} commands={commands} status_counts={status_counts} "
        "executes_tools={executes} would_execute={would}".format(
            tasks=payload["task_count"],
            commands=payload["command_count"],
            status_counts=json.dumps(payload["status_counts"], sort_keys=True),
            executes=payload["executes_tools"],
            would=payload["would_execute"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
