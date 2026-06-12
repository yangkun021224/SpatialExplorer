#!/usr/bin/env python3
"""Run bounded deconvolution contract trials."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from spatial_explorer.core5.deconvolution_adapters import (
    DEFAULT_BC_SCRNA_H5AD,
    DEFAULT_BC_SPATIAL_H5AD,
    run_berglund_deconvolution_adapter,
    run_card_deconvolution_adapter,
    run_cell2location_deconvolution_adapter,
    run_destvi_deconvolution_adapter,
    run_dstg_deconvolution_adapter,
    run_rctd_deconvolution_adapter,
    run_sd2_deconvolution_adapter,
    run_spatialdecon_deconvolution_adapter,
    run_spatialdwls_deconvolution_adapter,
    run_spicemix_deconvolution_adapter,
    run_spotlight_deconvolution_adapter,
    run_stdeconvolve_deconvolution_adapter,
    run_tangram_deconvolution_adapter,
)


def _row_sum_summary(csv_path: Path) -> dict[str, float | int]:
    matrix = pd.read_csv(csv_path, index_col=0)
    row_sums = matrix.sum(axis=1)
    return {
        "n_spots": int(matrix.shape[0]),
        "n_cell_types": int(matrix.shape[1]),
        "row_sum_min": float(row_sums.min()),
        "row_sum_median": float(row_sums.median()),
        "row_sum_max": float(row_sums.max()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tool",
        choices=["tangram", "rctd", "spotlight", "card", "spatialdwls", "spatialdecon", "destvi", "cell2location", "stdeconvolve", "spicemix", "dstg", "sd2", "berglund"],
        required=True,
    )
    parser.add_argument("--spatial-h5ad", type=Path, default=DEFAULT_BC_SPATIAL_H5AD)
    parser.add_argument("--reference-h5ad", type=Path, default=DEFAULT_BC_SCRNA_H5AD)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-spots", type=int, default=120)
    parser.add_argument("--max-reference-cells", type=int, default=160)
    parser.add_argument("--max-genes", type=int, default=300)
    parser.add_argument("--label-column", default="celltype_subset")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--condscvi-epochs", type=int, default=None)
    parser.add_argument("--destvi-epochs", type=int, default=None)
    parser.add_argument("--cell2location-regression-epochs", type=int, default=None)
    parser.add_argument("--cell2location-epochs", type=int, default=None)
    parser.add_argument("--seed", type=int, default=13)
    args = parser.parse_args()

    if args.tool == "tangram":
        result_path = run_tangram_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            epochs=args.epochs,
            seed=args.seed,
        )
    elif args.tool == "rctd":
        result_path = run_rctd_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    elif args.tool == "spotlight":
        result_path = run_spotlight_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    elif args.tool == "card":
        result_path = run_card_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    elif args.tool == "spatialdwls":
        result_path = run_spatialdwls_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    elif args.tool == "spatialdecon":
        result_path = run_spatialdecon_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    elif args.tool == "destvi":
        result_path = run_destvi_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            condscvi_epochs=args.condscvi_epochs,
            destvi_epochs=args.destvi_epochs,
            seed=args.seed,
        )
    elif args.tool == "cell2location":
        result_path = run_cell2location_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            regression_epochs=args.cell2location_regression_epochs,
            cell2location_epochs=args.cell2location_epochs,
            seed=args.seed,
        )
    elif args.tool == "spicemix":
        result_path = run_spicemix_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    elif args.tool == "dstg":
        result_path = run_dstg_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            epochs=args.epochs,
            seed=args.seed,
        )
    elif args.tool == "sd2":
        result_path = run_sd2_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            epochs=args.epochs,
            seed=args.seed,
        )
    elif args.tool == "berglund":
        result_path = run_berglund_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    else:
        result_path = run_stdeconvolve_deconvolution_adapter(
            spatial_h5ad=args.spatial_h5ad,
            reference_h5ad=args.reference_h5ad,
            out_dir=args.out_dir,
            max_spots=args.max_spots,
            max_reference_cells=args.max_reference_cells,
            max_genes=args.max_genes,
            label_column=args.label_column,
            seed=args.seed,
        )
    payload = json.loads(result_path.read_text(encoding="utf-8"))
    summary = {
        "schema_version": "deconvolution_contract_trial_summary.v1",
        "tool": args.tool,
        "result_json": result_path.as_posix(),
        "result_csv": payload["output_csv"],
        "matrix_orientation": payload.get("matrix_orientation"),
        "mode": payload.get("mode"),
        "label_column": payload.get("label_column"),
        "metrics_claim": "blocked_without_verified_ground_truth_composition",
        "evidence_level": "bounded_adapter_contract",
        **_row_sum_summary(Path(payload["output_csv"])),
        "warnings": [
            "This trial validates adapter execution and output shape only.",
            "JSD/RMSE scoring remains blocked until a verified spot-level GT composition CSV is available.",
        ],
    }
    summary_path = args.out_dir / "deconvolution_contract_trial_summary.v1.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {summary_path}")


if __name__ == "__main__":
    main()
