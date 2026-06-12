#!/usr/bin/env python3
"""Run SVG single-function contract trials."""

from __future__ import annotations

import argparse
from pathlib import Path
import json

from spatial_explorer.core5.svg_adapters import run_svg_adapter
from spatial_explorer.core5.svg_trial import (
    run_svg_adapter_batch,
    score_svg_adapter_against_truth,
    score_svg_replay_files,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["replay", "execute", "execute-batch"], required=True)
    parser.add_argument("--input-root", type=Path)
    parser.add_argument("--asset-root", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--datasets", nargs="+")
    parser.add_argument("--methods", nargs="+")
    parser.add_argument("--tools", nargs="+")
    parser.add_argument("--truth-methods", nargs="+")
    parser.add_argument("--h5ad-path", type=Path)
    parser.add_argument("--tool")
    parser.add_argument("--truth-csv", type=Path)
    parser.add_argument("--max-genes", type=int, default=2000)
    parser.add_argument("--n-perms", type=int, default=100)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--per-run-timeout-seconds", type=int)
    args = parser.parse_args()

    if args.mode == "replay":
        if args.input_root is None or args.datasets is None or args.methods is None:
            parser.error("--mode replay requires --input-root, --datasets, and --methods")
        result_path = score_svg_replay_files(
            input_root=args.input_root,
            out_dir=args.out_dir,
            datasets=args.datasets,
            methods=args.methods,
        )
        print(f"Wrote {result_path}")
    elif args.mode == "execute":
        if args.h5ad_path is None or args.tool is None:
            parser.error("--mode execute requires --h5ad-path and --tool")
        result_path = run_svg_adapter(
            tool_id=args.tool,
            h5ad_path=args.h5ad_path,
            out_dir=args.out_dir,
            max_genes=args.max_genes,
            n_perms=args.n_perms,
            seed=args.seed,
        )
        print(f"Wrote {result_path}")
        if args.truth_csv is not None:
            payload = json.loads(result_path.read_text(encoding="utf-8"))
            metrics = score_svg_adapter_against_truth(
                adapter_csv=Path(payload["output_csv"]),
                truth_csv=args.truth_csv,
            )
            metrics_payload = {
                "schema_version": "svg_adapter_metrics.v1",
                "tool": args.tool,
                "result_json": result_path.as_posix(),
                "adapter_csv": payload["output_csv"],
                "truth_csv": args.truth_csv.as_posix(),
                **metrics,
            }
            metrics_path = args.out_dir / f"{args.tool}_adapter_metrics.v1.json"
            metrics_path.write_text(json.dumps(metrics_payload, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Wrote {metrics_path}")
    elif args.mode == "execute-batch":
        if args.asset_root is None or args.datasets is None or args.tools is None:
            parser.error("--mode execute-batch requires --asset-root, --datasets, and --tools")
        result_path = run_svg_adapter_batch(
            asset_root=args.asset_root,
            out_dir=args.out_dir,
            datasets=args.datasets,
            tools=args.tools,
            truth_methods=args.truth_methods,
            max_genes=args.max_genes,
            n_perms=args.n_perms,
            seed=args.seed,
            per_run_timeout_seconds=args.per_run_timeout_seconds,
        )
        print(f"Wrote {result_path}")


if __name__ == "__main__":
    main()
