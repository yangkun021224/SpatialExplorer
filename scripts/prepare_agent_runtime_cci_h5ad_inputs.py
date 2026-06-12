#!/usr/bin/env python
"""Prepare CCI CSV inputs as AnnData files for future Agent runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.cci_input_preparation import (
    DEFAULT_RECOMMENDED_ROOT,
    prepare_cci_csv_to_h5ad,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_MANIFEST = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_cci_prepared_h5ad_manifest.v1.json"
)
DEFAULT_CSVS = [
    ROOT / "data/datasets/Cell_Communication/data/DLPFC_151507_exprsn_df.csv",
    ROOT / "data/datasets/Cell_Communication/data/DLPFC_151508_exprsn_df.csv",
    ROOT / "data/datasets/Cell_Communication/data/DLPFC_151509_exprsn_df.csv",
    ROOT / "data/datasets/Cell_Communication/data/DLPFC_151510_exprsn_df.csv",
    ROOT / "data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv",
]


def _relative(path: Path) -> Path:
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, action="append", dest="csvs")
    parser.add_argument("--out-root", type=Path, default=ROOT / DEFAULT_RECOMMENDED_ROOT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_OUT_MANIFEST)
    args = parser.parse_args()

    out_root = args.out_root
    csvs = args.csvs or DEFAULT_CSVS
    prepared = []
    for csv_path in csvs:
        csv_path = _relative(csv_path)
        out_h5ad = out_root / f"{Path(csv_path).stem}.h5ad"
        prepared.append(prepare_cci_csv_to_h5ad(csv_path, _relative(out_h5ad)).to_dict())

    payload = {
        "schema_version": "agent_runtime_cci_prepared_h5ad_manifest.v1",
        "prepared_count": len(prepared),
        "executes_tools": False,
        "would_execute": False,
        "runs_cci_tools": False,
        "prepared_inputs": prepared,
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.manifest}")
    print(
        "prepared={prepared} executes_tools={executes} runs_cci_tools={runs}".format(
            prepared=payload["prepared_count"],
            executes=payload["executes_tools"],
            runs=payload["runs_cci_tools"],
        )
    )
    for item in prepared:
        print(f"{item['out_h5ad']} shape=({item['n_obs']}, {item['n_vars']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
