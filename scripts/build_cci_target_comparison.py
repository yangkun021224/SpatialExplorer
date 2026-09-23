#!/usr/bin/env python3
"""Build a target-gap summary for retained claim-ready CCI artifacts."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.cci_target_comparison import write_cci_target_comparison


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("data/derived/_audits/cell_communication_trials/cci_target_comparison.v1.json"),
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=Path("docs/CCI_TARGET_COMPARISON.md"),
    )
    args = parser.parse_args()

    payload = write_cci_target_comparison(args.root, out_json=args.out_json, out_md=args.out_md)
    print(args.out_json)
    print(args.out_md)
    print(
        "status={status} tools={tools} beating={beating}".format(
            status=payload["status"],
            tools=payload["summary"]["claim_ready_tool_count"],
            beating=payload["summary"]["tools_beating_dataset_target_count"],
        )
    )


if __name__ == "__main__":
    main()
