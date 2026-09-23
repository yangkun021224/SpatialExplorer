#!/usr/bin/env python3
"""Regenerate real DataProfile-backed dry-run reports for representative datasets."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.profile_to_tool_selection_dry_run import build_profile_and_selection


DEFAULT_TASKS = [
    "spatial_domain_detection",
    "svg_detection",
    "pathway_enrichment",
]


@dataclass(frozen=True)
class RepresentativeRealProfileSpec:
    dataset_name: str
    input_path: Path
    ground_truth_col: str
    platform_override: str | None = None
    loader_platform: str | None = None
    loader_kwargs: dict[str, Any] | None = None

    @property
    def profile_out(self) -> Path:
        return ROOT / f"docs/tool_strategy/data_profile_real_{self.dataset_name}.json"

    @property
    def report_out(self) -> Path:
        return ROOT / f"docs/tool_strategy/tool_selection_report_dry_run_real_{self.dataset_name}.json"


REPRESENTATIVE_REAL_PROFILE_SPECS = [
    RepresentativeRealProfileSpec(
        dataset_name="sdmbench_09_151673",
        input_path=ROOT
        / "data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad",
        ground_truth_col="Region",
        platform_override="visium",
    ),
    RepresentativeRealProfileSpec(
        dataset_name="benchmarkst_mvc",
        input_path=ROOT
        / "data/derived/unpacked_benchmarks/BenchmarkST/020_BenchmarkST_Mouse_Visual_Cortex_dataset_for_ST_studies_b448d715ae/STARmap_mouse_visual_cortex__extracted_8a70833d6d/STARmap_mouse_visual_cortex/STARmap_20180505_BY3_1k.h5ad",
        ground_truth_col="label",
        platform_override="starmap",
    ),
    RepresentativeRealProfileSpec(
        dataset_name="istbench_starmap",
        input_path=ROOT
        / "data/benchmarks/istbench/data/iSTBench_dataset/Data/STARMap/sample_all_data/Slices_combind_data.h5ad",
        ground_truth_col="original_domain",
        platform_override="starmap",
    ),
    RepresentativeRealProfileSpec(
        dataset_name="benchmarkst_mhypo_0_04",
        input_path=ROOT
        / "data/derived/unpacked_benchmarks/BenchmarkST/018_BenchmarkST_Mouse_Hypothalamus_dataset_for_ST_studies_444ad7e743/mHypothalamus__extracted_b08d938410/mHypothalamus",
        ground_truth_col="original_clusters",
        loader_platform="benchmarkst_mhypo",
        loader_kwargs={"section_id": "-0.04"},
    ),
]


def build_representative_real_profile_reports() -> list[tuple[dict[str, Any], dict[str, Any]]]:
    outputs = []
    for spec in REPRESENTATIVE_REAL_PROFILE_SPECS:
        outputs.append(
            build_profile_and_selection(
                h5ad_path=spec.input_path,
                dataset_name=spec.dataset_name,
                profile_out=spec.profile_out,
                report_out=spec.report_out,
                tasks=DEFAULT_TASKS,
                ground_truth_col=spec.ground_truth_col,
                platform_override=spec.platform_override,
                loader_platform=spec.loader_platform,
                loader_kwargs=spec.loader_kwargs,
            )
        )
    return outputs


def main() -> None:
    outputs = build_representative_real_profile_reports()
    for profile, _report in outputs:
        print(f"wrote representative profile/report for {profile['dataset_name']}")


if __name__ == "__main__":
    main()
