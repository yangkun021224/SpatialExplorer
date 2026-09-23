#!/usr/bin/env python3
"""Audit CCI pathway-F1 claim readiness from retained artifacts."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.cci_claim_audit import write_cci_claim_readiness_audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument(
        "--outputs-root",
        type=Path,
        default=None,
        help="Root containing retained CCI/native output artifacts.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("data/derived/_audits/cell_communication_trials/cci_claim_readiness_audit.v1.json"),
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=Path("docs/CCI_CLAIM_READINESS_AUDIT.md"),
    )
    args = parser.parse_args()

    audit = write_cci_claim_readiness_audit(
        args.root,
        outputs_root=args.outputs_root,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    print(args.out_json)
    print(args.out_md)
    print(
        "status={status} native_runs={native_runs} claim_ready={claim_ready}".format(
            status=audit["status"],
            native_runs=audit["native_run_count"],
            claim_ready=audit["native_claim_ready_run_count"],
        )
    )


if __name__ == "__main__":
    main()
