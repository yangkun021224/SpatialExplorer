#!/usr/bin/env python3
"""Extract CCI benchmark baselines and pathway truth resources."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.cci_metrics import extract_cci_benchmark_baselines, extract_pathway_truth


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics-xlsx", type=Path, required=True)
    parser.add_argument("--moesm-xlsx", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    baseline = extract_cci_benchmark_baselines(
        metrics_xlsx=args.metrics_xlsx,
        out_json=args.out_dir / "cell_communication_baselines.v1.json",
    )
    print(f"Wrote {baseline}")
    for sheet_name in ["Table S1", "Table S2", "Table S3", "Table S4"]:
        truth = extract_pathway_truth(
            moesm_xlsx=args.moesm_xlsx,
            sheet_name=sheet_name,
            out_json=args.out_dir / f"{sheet_name.replace(' ', '_').lower()}_pathway_truth.v1.json",
        )
        print(f"Wrote {truth}")


if __name__ == "__main__":
    main()
