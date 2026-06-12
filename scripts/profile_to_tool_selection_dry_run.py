#!/usr/bin/env python3
"""Build DataProfile JSON and dry-run tool_selection_report from real input data."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import anndata as ad

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.generate_tool_selection_report_dry_run import (
    CompactDataProfile,
    generate_tool_selection_report,
)
from spatial_explorer.data_scout.data_profiler import DataProfiler


DEFAULT_PROFILE_OUT = ROOT / "docs/tool_strategy/data_profile_real_starmap_bz5.json"
DEFAULT_REPORT_OUT = ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_starmap_bz5.json"


def _profile_adata(
    adata: ad.AnnData,
    dataset_name: str,
    ground_truth_col: str | None,
    has_he_image: bool,
    has_reference_scrna: bool,
) -> dict[str, Any]:
    profile = DataProfiler().profile(
        adata,
        dataset_name=dataset_name,
        ground_truth_col=ground_truth_col,
        has_he_image=has_he_image,
        has_reference_scrna=has_reference_scrna,
    )
    return profile.to_dict()


def _profile_without_moran(
    adata: ad.AnnData,
    dataset_name: str,
    ground_truth_col: str | None,
    has_he_image: bool,
    has_reference_scrna: bool,
) -> dict[str, Any]:
    import spatial_explorer.data_scout.data_profiler as profiler_module

    original = profiler_module._compute_spatial_signal_top20
    profiler_module._compute_spatial_signal_top20 = (
        lambda _adata: (0.0, 0.0, 0.0, {}, "skipped_dry_run")
    )
    try:
        return _profile_adata(
            adata,
            dataset_name=dataset_name,
            ground_truth_col=ground_truth_col,
            has_he_image=has_he_image,
            has_reference_scrna=has_reference_scrna,
        )
    finally:
        profiler_module._compute_spatial_signal_top20 = original


def _profile_with_moran(
    adata: ad.AnnData,
    dataset_name: str,
    ground_truth_col: str | None,
    has_he_image: bool,
    has_reference_scrna: bool,
) -> dict[str, Any]:
    return _profile_adata(
        adata,
        dataset_name=dataset_name,
        ground_truth_col=ground_truth_col,
        has_he_image=has_he_image,
        has_reference_scrna=has_reference_scrna,
    )


def _load_input_adata(
    input_path: Path,
    loader_platform: str | None,
    loader_kwargs: dict[str, Any] | None,
) -> ad.AnnData:
    if loader_platform:
        from spatial_explorer.data_io.factory import load_dataset

        return load_dataset(input_path, platform=loader_platform, **(loader_kwargs or {}))
    return ad.read_h5ad(input_path)


def build_profile_and_selection(
    h5ad_path: Path | str,
    dataset_name: str,
    profile_out: Path | str,
    report_out: Path | str,
    tasks: list[str],
    ground_truth_col: str | None = None,
    has_he_image: bool = False,
    has_reference_scrna: bool = False,
    skip_moran: bool = True,
    platform_override: str | None = None,
    loader_platform: str | None = None,
    loader_kwargs: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    h5ad_path = Path(h5ad_path)
    profile_out = Path(profile_out)
    report_out = Path(report_out)
    adata = _load_input_adata(h5ad_path, loader_platform, loader_kwargs)

    if skip_moran:
        profile_dict = _profile_without_moran(
            adata,
            dataset_name,
            ground_truth_col,
            has_he_image,
            has_reference_scrna,
        )
    else:
        profile_dict = _profile_with_moran(
            adata,
            dataset_name,
            ground_truth_col,
            has_he_image,
            has_reference_scrna,
        )

    if loader_platform:
        profile_dict["input_loader_platform"] = loader_platform
        profile_dict["input_loader_kwargs"] = loader_kwargs or {}

    if platform_override:
        profile_dict["platform_guess"] = platform_override
        profile_dict["platform_confidence"] = "override"
        profile_dict["platform_override_applied"] = True

    compact = CompactDataProfile.from_data_profile_dict(profile_dict)
    report = generate_tool_selection_report(compact, tasks)

    profile_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.parent.mkdir(parents=True, exist_ok=True)
    profile_out.write_text(
        json.dumps(profile_dict, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    report_out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return profile_dict, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("h5ad_path", type=Path)
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--ground-truth-col", default=None)
    parser.add_argument("--platform-override", default=None)
    parser.add_argument(
        "--loader-platform",
        default=None,
        help="Use spatial_explorer.data_io.load_dataset with this platform instead of direct h5ad read.",
    )
    parser.add_argument(
        "--loader-kwargs-json",
        default=None,
        help='JSON object passed to the project loader, for example {"section_id":"-0.04"}.',
    )
    parser.add_argument("--has-he-image", action="store_true")
    parser.add_argument("--has-reference-scrna", action="store_true")
    parser.add_argument("--run-moran", action="store_true")
    parser.add_argument(
        "--tasks",
        default="spatial_domain_detection,svg_detection,pathway_enrichment",
        help="Comma-separated task requests.",
    )
    parser.add_argument("--profile-out", type=Path, default=DEFAULT_PROFILE_OUT)
    parser.add_argument("--report-out", type=Path, default=DEFAULT_REPORT_OUT)
    args = parser.parse_args()

    tasks = [task.strip() for task in args.tasks.split(",") if task.strip()]
    loader_kwargs = json.loads(args.loader_kwargs_json) if args.loader_kwargs_json else None
    if loader_kwargs is not None and not isinstance(loader_kwargs, dict):
        raise TypeError("--loader-kwargs-json must decode to a JSON object")
    build_profile_and_selection(
        h5ad_path=args.h5ad_path,
        dataset_name=args.dataset_name,
        profile_out=args.profile_out,
        report_out=args.report_out,
        tasks=tasks,
        ground_truth_col=args.ground_truth_col,
        has_he_image=args.has_he_image,
        has_reference_scrna=args.has_reference_scrna,
        skip_moran=not args.run_moran,
        platform_override=args.platform_override,
        loader_platform=args.loader_platform,
        loader_kwargs=loader_kwargs,
    )
    print(f"wrote {args.profile_out}")
    print(f"wrote {args.report_out}")


if __name__ == "__main__":
    main()
