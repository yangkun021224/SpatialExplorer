#!/usr/bin/env python3
"""Run bounded QC contract trials."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from spatial_explorer.core5.qc_adapters import (
    DEFAULT_DLPFC_H5AD,
    run_cellbender_qc_trial,
    run_dropletutils_qc_trial,
    run_scrublet_downstream_stability_trial,
    run_scrublet_qc_trial,
    run_scdblfinder_qc_trial,
    run_singlecelltk_qc_trial,
    run_soupx_qc_trial,
)


def _normalize_tool_name(value: str) -> str:
    key = value.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "soup_x": "soupx",
        "soup": "soupx",
        "scrublet_doublet": "scrublet",
        "cell_bender": "cellbender",
        "sc_dbl_finder": "scdblfinder",
        "scdbl_finder": "scdblfinder",
        "single_cell_tk": "singlecelltk",
        "singlecell_toolkit": "singlecelltk",
    }
    return aliases.get(key, key)


def _tool_choices() -> list[str]:
    return ["scrublet", "soupx", "cellbender", "dropletutils", "scdblfinder", "singlecelltk"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", default="scrublet")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DLPFC_H5AD)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("outputs") / f"qc_contract_trial_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
    )
    parser.add_argument("--max-cells", type=int, default=2500)
    parser.add_argument("--max-genes", type=int, default=4000)
    parser.add_argument("--downstream-stability", action="store_true")
    parser.add_argument("--ground-truth-column")
    parser.add_argument("--n-clusters", type=int)
    parser.add_argument("--contamination-fraction", type=float, default=0.05)
    parser.add_argument("--raw-h5", type=Path, help="Raw 10x h5 input required for --tool cellbender")
    parser.add_argument("--expected-cells", type=int, default=1200)
    parser.add_argument("--total-droplets-included", type=int, default=1800)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--cpu-threads", type=int, default=8)
    parser.add_argument("--emptydrops-fdr", type=float, default=0.01)
    parser.add_argument("--emptydrops-lower-umi", type=int, default=100)
    args = parser.parse_args()

    tool = _normalize_tool_name(args.tool)
    if tool not in _tool_choices():
        parser.error(f"unsupported --tool {args.tool!r}; expected one of {_tool_choices()}")
    if args.downstream_stability and tool != "scrublet":
        parser.error("--downstream-stability is currently only defined for --tool scrublet")
    if tool == "cellbender" and args.raw_h5 is None:
        parser.error("--raw-h5 is required for --tool cellbender")

    if args.downstream_stability:
        result = run_scrublet_downstream_stability_trial(
            out_dir=args.out_dir,
            h5ad_path=args.dataset,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
            ground_truth_column=args.ground_truth_column,
            n_clusters=args.n_clusters,
        )
        print(f"scrublet downstream stability passed: {result.metrics}")
    elif tool == "scrublet":
        result = run_scrublet_qc_trial(
            out_dir=args.out_dir,
            h5ad_path=args.dataset,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
        )
        print(f"scrublet passed: {result.metrics}")
    elif tool == "soupx":
        result = run_soupx_qc_trial(
            out_dir=args.out_dir,
            h5ad_path=args.dataset,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
            contamination_fraction=args.contamination_fraction,
        )
        print(f"soupx passed: {result.metrics}")
    elif tool == "dropletutils":
        result = run_dropletutils_qc_trial(
            out_dir=args.out_dir,
            h5ad_path=args.dataset,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
            fdr_threshold=args.emptydrops_fdr,
            lower_umi=args.emptydrops_lower_umi,
        )
        print(f"dropletutils passed: {result.metrics}")
    elif tool == "scdblfinder":
        result = run_scdblfinder_qc_trial(
            out_dir=args.out_dir,
            h5ad_path=args.dataset,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
        )
        print(f"scdblfinder passed: {result.metrics}")
    elif tool == "singlecelltk":
        result = run_singlecelltk_qc_trial(
            out_dir=args.out_dir,
            h5ad_path=args.dataset,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
        )
        print(f"singlecelltk passed: {result.metrics}")
    else:
        result = run_cellbender_qc_trial(
            out_dir=args.out_dir,
            raw_h5_path=args.raw_h5,
            expected_cells=args.expected_cells,
            total_droplets_included=args.total_droplets_included,
            epochs=args.epochs,
            cpu_threads=args.cpu_threads,
        )
        print(f"cellbender passed: {result.metrics}")


if __name__ == "__main__":
    main()
