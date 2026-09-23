#!/usr/bin/env python3
"""Extract STdeconv paper baseline metrics from supplementary workbook."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.deconvolution_paper_metrics import write_deconvolution_paper_metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--xlsx",
        type=Path,
        default=Path("data/functions/deconv/baseline/41467_2023_37168_MOESM6_ESM.xlsx"),
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("data/derived/_audits/deconvolution_trials/deconvolution_paper_metrics.v1.json"),
    )
    args = parser.parse_args()

    payload = write_deconvolution_paper_metrics(args.xlsx, args.out_json)
    print(args.out_json)
    print(
        "figure_3a_methods={a} figure_3b_methods={b}".format(
            a=len(payload["figure_3a_seqfish"]),
            b=len(payload["figure_3b_merfish"]),
        )
    )


if __name__ == "__main__":
    main()
