#!/usr/bin/env python3
"""Score deconvolution prediction CSVs against a verified composition GT."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.deconvolution_metrics import (
    score_deconvolution_prediction_dir,
    write_json,
)


DEFAULT_RESULT_DIR = Path(
    "data/functions/deconv/tools/STdeconv_benchmark-main/STdeconv_benchmark-main/"
    "methods/seqFISH_10000_result"
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-dir", type=Path, default=DEFAULT_RESULT_DIR)
    parser.add_argument(
        "--truth-csv",
        type=Path,
        required=True,
        help="Verified spot-level GT composition CSV, e.g. Out_cell_ratio_1x.csv.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("data/derived/_audits/deconvolution_trials/deconvolution_metrics_batch.v1.json"),
    )
    parser.add_argument(
        "--no-row-normalize",
        action="store_true",
        help="Use raw rows instead of normalizing prediction and truth rows before scoring.",
    )
    args = parser.parse_args()

    if not args.truth_csv.exists():
        parser.error(f"truth CSV does not exist: {args.truth_csv}")

    payload = score_deconvolution_prediction_dir(
        args.result_dir,
        args.truth_csv,
        normalize_rows=not args.no_row_normalize,
    )
    write_json(args.out_json, payload)
    if payload["n_scored"] == 0:
        raise SystemExit(
            "no deconvolution prediction CSVs were scored successfully; "
            f"failures={payload['n_failed']} written_to={args.out_json}"
        )
    print(
        "wrote {path} scored={scored} failed={failed}".format(
            path=args.out_json,
            scored=payload["n_scored"],
            failed=payload["n_failed"],
        )
    )


if __name__ == "__main__":
    main()
