#!/usr/bin/env python
"""Build a no-execution CCI DLPFC S36B multi-slice input contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.cci_multislice_inputs import (
    build_cci_multislice_input_contract,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "docs/leaderboard10_20260609"
DEFAULT_MANIFEST = DEFAULT_DIR / "leaderboard10_manifest.v1.json"
DEFAULT_PREPARED = DEFAULT_DIR / "agent_runtime_cci_prepared_h5ad_manifest.v1.json"
DEFAULT_OUT = DEFAULT_DIR / "agent_runtime_cci_multislice_input_contract.v1.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--prepared-h5ad-manifest", type=Path, default=DEFAULT_PREPARED)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    prepared = json.loads(args.prepared_h5ad_manifest.read_text(encoding="utf-8"))
    contract = build_cci_multislice_input_contract(
        manifest.get("leaderboards") or [],
        prepared_h5ad_manifest=prepared,
        root=ROOT,
    )
    payload = contract.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "tasks={tasks} status_counts={status_counts} executes_tools={executes} "
        "would_execute={would}".format(
            tasks=payload["task_count"],
            status_counts=json.dumps(payload["status_counts"], sort_keys=True),
            executes=payload["executes_tools"],
            would=payload["would_execute"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
