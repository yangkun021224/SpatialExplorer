#!/usr/bin/env python3
"""Build proxy pathway-level CCI predictions from LR coexpression rows."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.cci_metrics import build_proxy_pathway_predictions_from_lr


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cci-csv", type=Path, required=True)
    parser.add_argument("--truth-json", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=20)
    args = parser.parse_args()

    if not args.cci_csv.exists():
        parser.error(f"CCI CSV does not exist: {args.cci_csv}")
    if not args.truth_json.exists():
        parser.error(f"truth JSON does not exist: {args.truth_json}")

    payload = build_proxy_pathway_predictions_from_lr(
        cci_csv=args.cci_csv,
        pathway_truth_json=args.truth_json,
        out_csv=args.out_csv,
        out_json=args.out_json,
        top_k=args.top_k,
    )
    print(
        "wrote {csv} positives={positives}/{total} interactions={interactions}".format(
            csv=args.out_csv,
            positives=payload["n_predicted_positive"],
            total=payload["n_pathway_predictions"],
            interactions=payload["n_interactions_used"],
        )
    )


if __name__ == "__main__":
    main()
