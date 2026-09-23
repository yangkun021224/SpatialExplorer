#!/usr/bin/env python3
"""Audit deconvolution benchmark ground-truth resources."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.deconvolution_gt_audit import write_deconvolution_gt_audit


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument(
        "--extra-root",
        type=Path,
        action="append",
        default=[],
        help="Optional external backup/root to scan for missing GT resources without copying them.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("data/derived/_audits/deconvolution_trials/deconvolution_gt_audit.v1.json"),
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=Path("docs/DECONVOLUTION_GT_AUDIT.md"),
    )
    args = parser.parse_args()

    audit = write_deconvolution_gt_audit(
        args.root,
        extra_roots=args.extra_root,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    print(args.out_json)
    print(args.out_md)
    print(
        "status={status} predictions={predictions}".format(
            status=audit["status"],
            predictions=audit["seqfish_10000"]["prediction_tool_count"],
        )
    )


if __name__ == "__main__":
    main()
