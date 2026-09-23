#!/usr/bin/env python3
"""Validate deconvolution GT candidate files before enabling JSD/RMSE."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.deconvolution_gt_validator import (
    DEFAULT_SEQFISH_RESULT_DIR,
    write_deconvolution_gt_candidate_validation,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--truth-csv", type=Path, help="Candidate Out_cell_ratio_1x.csv")
    parser.add_argument("--prediction-dir", type=Path, default=DEFAULT_SEQFISH_RESULT_DIR)
    parser.add_argument("--location-csv", type=Path, help="Optional Out_rect_locations_1x.csv")
    parser.add_argument("--merfish-rds", type=Path, help="Optional simMERFISH_20.RDS candidate")
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("data/derived/_audits/deconvolution_trials/deconvolution_gt_candidate_validation.v1.json"),
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=Path("docs/DECONVOLUTION_GT_CANDIDATE_VALIDATION.md"),
    )
    args = parser.parse_args()

    payload = write_deconvolution_gt_candidate_validation(
        args.root,
        truth_csv=args.truth_csv,
        prediction_dir=args.prediction_dir,
        location_csv=args.location_csv,
        merfish_rds=args.merfish_rds,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    print(args.out_json)
    print(args.out_md)
    print(
        "status={status} exact_seqfish_ready={ready}".format(
            status=payload["status"],
            ready=payload["scoring_gate"]["seqfish_jsd_rmse_ready"],
        )
    )


if __name__ == "__main__":
    main()
