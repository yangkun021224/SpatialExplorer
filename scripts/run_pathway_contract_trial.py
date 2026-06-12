#!/usr/bin/env python3
"""Run bounded pathway contract trials."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from spatial_explorer.core5.pathway_adapters import (
    DEFAULT_GMT,
    run_aucell_pathway_trial,
    run_clusterprofiler_gsea_pathway_trial,
    run_decoupler_activity_pathway_trial,
    run_decoupler_ora_pathway_trial,
    run_fgsea_pathway_trial,
    run_gsva_pathway_trial,
    run_gseapy_dual_pathway_trial,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--svg-csv",
        type=Path,
        default=Path("outputs/core5_smoke_20260603_docker_representative/svg/svg_result.v1.csv"),
    )
    parser.add_argument("--gmt", type=Path, default=DEFAULT_GMT)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("outputs") / f"pathway_contract_trial_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
    )
    parser.add_argument("--top-n", type=int, default=100)
    parser.add_argument("--permutations", type=int, default=20)
    parser.add_argument(
        "--tool",
        choices=["gseapy_dual", "fgsea", "clusterprofiler_gsea", "decoupler_ora", "decoupler_activity", "aucell", "gsva"],
        default="gseapy_dual",
    )
    parser.add_argument("--activity-method", default="ulm", choices=["ulm", "mlm", "zscore", "waggr"])
    parser.add_argument("--auc-max-rank", type=int, default=None)
    parser.add_argument("--gsva-method", default="ssgsea", choices=["ssgsea"])
    args = parser.parse_args()

    if args.tool == "fgsea":
        result = run_fgsea_pathway_trial(
            svg_csv=args.svg_csv,
            out_dir=args.out_dir,
            gmt_path=args.gmt,
            permutations=args.permutations,
        )
    elif args.tool == "clusterprofiler_gsea":
        result = run_clusterprofiler_gsea_pathway_trial(
            svg_csv=args.svg_csv,
            out_dir=args.out_dir,
            gmt_path=args.gmt,
            permutations=args.permutations,
        )
    elif args.tool == "decoupler_ora":
        result = run_decoupler_ora_pathway_trial(
            svg_csv=args.svg_csv,
            out_dir=args.out_dir,
            gmt_path=args.gmt,
            top_n=args.top_n,
        )
    elif args.tool == "decoupler_activity":
        result = run_decoupler_activity_pathway_trial(
            svg_csv=args.svg_csv,
            out_dir=args.out_dir,
            gmt_path=args.gmt,
            method=args.activity_method,
        )
    elif args.tool == "aucell":
        result = run_aucell_pathway_trial(
            svg_csv=args.svg_csv,
            out_dir=args.out_dir,
            gmt_path=args.gmt,
            auc_max_rank=args.auc_max_rank,
        )
    elif args.tool == "gsva":
        result = run_gsva_pathway_trial(
            svg_csv=args.svg_csv,
            out_dir=args.out_dir,
            gmt_path=args.gmt,
            method=args.gsva_method,
        )
    else:
        result = run_gseapy_dual_pathway_trial(
            svg_csv=args.svg_csv,
            out_dir=args.out_dir,
            gmt_path=args.gmt,
            top_n=args.top_n,
            permutations=args.permutations,
        )
    print(f"wrote {result}")


if __name__ == "__main__":
    main()
