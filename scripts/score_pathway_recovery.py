#!/usr/bin/env python3
"""Score known pathway recovery from a pathway_result.v1.csv file."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.pathway_metrics import write_known_pathway_recovery


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pathway-csv", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=20)
    args = parser.parse_args()

    out = write_known_pathway_recovery(
        pathway_csv=args.pathway_csv,
        out_json=args.out_json,
        top_k=args.top_k,
    )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
