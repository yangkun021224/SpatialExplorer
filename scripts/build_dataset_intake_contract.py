#!/usr/bin/env python3
"""Build a DatasetIntakeContract and Core8 plan-step JSON from an h5ad input."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import anndata as ad

from spatial_explorer.data_scout import DataProfiler
from spatial_explorer.data_scout.dataset_intake import (
    DatasetIntakeResources,
    build_core8_plan_steps,
    build_dataset_intake_contract,
)


def _profile_h5ad(h5ad: Path, dataset_name: str | None, *, skip_moran: bool) -> dict:
    if not skip_moran:
        return DataProfiler().profile(ad.read_h5ad(h5ad), dataset_name=dataset_name).to_dict()

    import spatial_explorer.data_scout.data_profiler as profiler_module

    original = profiler_module._compute_spatial_signal_top20
    profiler_module._compute_spatial_signal_top20 = lambda _adata: (0.0, 0.0, 0.0, {}, "skipped")
    try:
        return DataProfiler().profile(ad.read_h5ad(h5ad), dataset_name=dataset_name).to_dict()
    finally:
        profiler_module._compute_spatial_signal_top20 = original


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--h5ad", type=Path, required=True)
    parser.add_argument("--dataset-name", default=None)
    parser.add_argument("--reference-h5ad", type=Path)
    parser.add_argument("--cci-expression-csv", type=Path)
    parser.add_argument("--pathway-gmt", type=Path)
    parser.add_argument("--tf-list", type=Path)
    parser.add_argument("--he-image", type=Path)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--steps-json", type=Path)
    parser.add_argument("--skip-moran", action="store_true")
    args = parser.parse_args()

    profile = _profile_h5ad(args.h5ad, args.dataset_name, skip_moran=args.skip_moran)
    resources = DatasetIntakeResources(
        reference_h5ad=args.reference_h5ad,
        cci_expression_csv=args.cci_expression_csv,
        pathway_gmt=args.pathway_gmt,
        tf_list=args.tf_list,
        he_image=args.he_image,
    )
    contract = build_dataset_intake_contract(profile, resources)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(contract.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    if args.steps_json is not None:
        steps = [asdict(step) for step in build_core8_plan_steps(contract)]
        args.steps_json.parent.mkdir(parents=True, exist_ok=True)
        args.steps_json.write_text(json.dumps(steps, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"wrote {contract.schema_version} functions={len(contract.functions)} "
        f"ready_or_proxy={len(contract.recommended_order)} blocked={len(contract.blocked_functions)} "
        f"out={args.out_json}"
    )


if __name__ == "__main__":
    main()
