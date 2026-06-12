#!/usr/bin/env python
"""Build a no-execution CCI CSV input preparation report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.cci_input_preparation import (
    build_cci_input_preparation_report,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = (
    ROOT / "docs/leaderboard10_20260609/agent_runtime_cci_input_preparation_report.v1.json"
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
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--sample-rows", type=int, default=3)
    args = parser.parse_args()

    csvs = args.csvs or DEFAULT_CSVS
    report = build_cci_input_preparation_report(
        [_relative(path) for path in csvs],
        sample_rows=args.sample_rows,
    )
    payload = report.to_dict()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.out}")
    print(
        "csvs={csvs} convertible={convertible} executes_tools={executes} "
        "would_execute={would_execute} would_convert={would_convert}".format(
            csvs=payload["csv_count"],
            convertible=payload["convertible_count"],
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
            would_convert=payload["would_convert"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
