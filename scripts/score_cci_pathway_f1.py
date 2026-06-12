#!/usr/bin/env python3
"""Score pathway-level CCI predictions against Benchmarking-CCI truth."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.cci_metrics import score_pathway_f1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prediction-csv", type=Path, required=True)
    parser.add_argument("--truth-json", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument(
        "--score-threshold",
        type=float,
        default=None,
        help="Threshold for score-only prediction CSVs; ignored when a binary prediction column exists.",
    )
    args = parser.parse_args()

    if not args.prediction_csv.exists():
        parser.error(f"prediction CSV does not exist: {args.prediction_csv}")
    if not args.truth_json.exists():
        parser.error(f"truth JSON does not exist: {args.truth_json}")

    payload = score_pathway_f1(
        prediction_csv=args.prediction_csv,
        pathway_truth_json=args.truth_json,
        out_json=args.out_json,
        score_threshold=args.score_threshold,
    )
    print(
        "wrote {path} f1={f1:.6f} precision={precision:.6f} recall={recall:.6f} matched={matched}/{truth}".format(
            path=args.out_json,
            f1=payload["f1"],
            precision=payload["precision"],
            recall=payload["recall"],
            matched=payload["n_matched_truth_pathways"],
            truth=payload["n_truth_pathways"],
        )
    )


if __name__ == "__main__":
    main()
