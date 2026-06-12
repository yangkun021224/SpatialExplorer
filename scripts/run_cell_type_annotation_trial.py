#!/usr/bin/env python3
"""Run Cell Type Annotation single-function contract trials."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.core5.cell_type_adapters import run_cell_type_adapter
from spatial_explorer.core5.cell_type_metrics import score_cell_type_predictions
from spatial_explorer.core5.cell_type_trial import run_cell_type_annotation_batch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool")
    parser.add_argument("--reference-h5ad", type=Path)
    parser.add_argument("--spatial-h5ad", type=Path)
    parser.add_argument("--truth-csv", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--label-column", default="celltype")
    parser.add_argument("--max-genes", type=int, default=500)
    parser.add_argument("--max-reference-cells", type=int, default=5000)
    parser.add_argument("--mode", choices=["single", "batch"], default="single")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--tools", nargs="+")
    parser.add_argument("--trial-ids", nargs="+")
    parser.add_argument("--per-run-timeout-seconds", type=int)
    parser.add_argument("--budget-preset", choices=["manual", "bounded_core6", "recommended_v1"], default="manual")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.mode == "batch":
        if args.manifest is None or not args.tools:
            parser.error("--mode batch requires --manifest and --tools")
        summary_path = run_cell_type_annotation_batch(
            manifest_path=args.manifest,
            out_dir=args.out_dir,
            tools=args.tools,
            trial_ids=args.trial_ids,
            max_genes=args.max_genes,
            max_reference_cells=args.max_reference_cells,
            per_run_timeout_seconds=args.per_run_timeout_seconds,
            budget_preset=args.budget_preset,
            dry_run=args.dry_run,
        )
        print(f"Wrote {summary_path}")
        return

    if args.tool is None or args.reference_h5ad is None or args.spatial_h5ad is None:
        parser.error("--mode single requires --tool, --reference-h5ad, and --spatial-h5ad")
    result_path = run_cell_type_adapter(
        tool_id=args.tool,
        reference_h5ad=args.reference_h5ad,
        spatial_h5ad=args.spatial_h5ad,
        out_dir=args.out_dir,
        label_column=args.label_column,
        max_genes=args.max_genes,
        max_reference_cells=args.max_reference_cells,
    )
    print(f"Wrote {result_path}")
    if args.truth_csv is not None:
        payload = json.loads(result_path.read_text(encoding="utf-8"))
        metrics = score_cell_type_predictions(
            prediction_csv=Path(payload["output_csv"]),
            truth_csv=args.truth_csv,
            truth_column=args.label_column,
        )
        metrics_payload = {
            "schema_version": "cell_type_annotation_metrics.v1",
            "tool": args.tool,
            "result_json": result_path.as_posix(),
            "prediction_csv": payload["output_csv"],
            "truth_csv": args.truth_csv.as_posix(),
            **metrics,
        }
        metrics_path = args.out_dir / f"{args.tool}_cell_type_metrics.v1.json"
        metrics_path.write_text(json.dumps(metrics_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {metrics_path}")


if __name__ == "__main__":
    main()
