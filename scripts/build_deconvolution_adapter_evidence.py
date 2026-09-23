#!/usr/bin/env python3
"""Build deconvolution adapter evidence from retained benchmark outputs."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.deconvolution_metrics import summarize_deconvolution_prediction_dir, write_json


DEFAULT_RESULT_DIR = Path(
    "data/functions/deconv/tools/STdeconv_benchmark-main/STdeconv_benchmark-main/"
    "methods/seqFISH_10000_result"
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--result-dir", type=Path, default=DEFAULT_RESULT_DIR)
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("data/derived/_audits/deconvolution_trials/deconvolution_adapter_evidence.v1.json"),
    )
    args = parser.parse_args()

    payload = summarize_deconvolution_prediction_dir(args.result_dir)
    write_json(args.out_json, payload)
    print(f"wrote {args.out_json} with {payload['n_tools']} tools")


if __name__ == "__main__":
    main()
