"""Programmatic registry for BenchmarkST datasets ready for code execution.

Only the BenchmarkST rows that are already considered registry-ready are
included here. Rows that still need a GT policy, source replacement, or other
manual decision remain in the audit layer and are intentionally excluded from
the runnable registry.
"""
from __future__ import annotations

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

_HER2_ROOT = (
    PROJECT_ROOT
    / "data"
    / "derived"
    / "unpacked_benchmarks"
    / "BenchmarkST"
    / "013_BenchmarkST_HER2_Positive_Breast_Tumors_46e7309b8d"
    / "Her2_tumor__extracted_12169cfefb"
    / "Her2_tumor"
)

_MHYPO_ROOT = (
    PROJECT_ROOT
    / "data"
    / "derived"
    / "unpacked_benchmarks"
    / "BenchmarkST"
    / "018_BenchmarkST_Mouse_Hypothalamus_dataset_for_ST_studies_444ad7e743"
    / "mHypothalamus__extracted_b08d938410"
    / "mHypothalamus"
)

_MPFC_ROOT = (
    PROJECT_ROOT
    / "data"
    / "derived"
    / "unpacked_benchmarks"
    / "BenchmarkST"
    / "019_BenchmarkST_Mouse_Prefrontal_Cortex_dataset_for_ST_studies_2383bf1471"
    / "STARmap_mouse_PFC__extracted_560794fef8"
    / "STARmap_mouse_PFC"
)

_MVC_H5AD = (
    PROJECT_ROOT
    / "data"
    / "derived"
    / "unpacked_benchmarks"
    / "BenchmarkST"
    / "020_BenchmarkST_Mouse_Visual_Cortex_dataset_for_ST_studies_b448d715ae"
    / "STARmap_mouse_visual_cortex__extracted_8a70833d6d"
    / "STARmap_mouse_visual_cortex"
    / "STARmap_20180505_BY3_1k.h5ad"
)


def _slug(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^0-9a-z]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value


def _base_spec(
    *,
    dataset_raw: str,
    dataset_group: str,
    platform: str,
    data_path: Path,
    ground_truth_col: str,
    tissue_type: str,
    tissue_context: str,
    paper_summary: str,
    native_obs_cols: list[str],
    loader_kind: str,
    adapter_family: str,
    data_format_family: str,
    current_data_path: str,
    source_archive_path: str,
    loader_kwargs: dict[str, object] | None = None,
    note: str = "",
) -> dict[str, object]:
    return {
        "benchmark": "BenchmarkST",
        "dataset_raw": dataset_raw,
        "dataset_group": dataset_group,
        "dataset_key": f"benchmarkst_{_slug(dataset_raw)}",
        "platform": platform,
        "loader_kind": loader_kind,
        "adapter_family": adapter_family,
        "data_format_family": data_format_family,
        "data_path": str(data_path),
        "tissue_type": tissue_type,
        "tissue_context": tissue_context,
        "paper_summary": paper_summary,
        "ground_truth_col": ground_truth_col,
        "native_obs_cols": native_obs_cols,
        "loader_kwargs": loader_kwargs or {},
        "current_data_path": current_data_path,
        "source_archive_path": source_archive_path,
        "formal_use": "main",
        "evidence_tier": "raw_numeric_table" if loader_kind.startswith("benchmarkst_") else "raw_h5ad",
        "note": note,
    }


def build_benchmarkst_datasets() -> dict[str, dict[str, object]]:
    """Return runnable BenchmarkST dataset specs.

    The runnable registry intentionally includes only the 17 registry-ready rows:
    - HER2 positive breast tumors: A1, B1, C1, D1, E1, F1, G2, H1
    - mouse hypothalamus MERFISH: -0.04, -0.09, -0.14, -0.19, -0.24
    - mouse prefrontal cortex STARmap: MPFC1, MPFC2, MPFC3
    - mouse visual cortex STARmap: MVC
    """
    datasets: dict[str, dict[str, object]] = {}

    her2_source = (
        "data/datasets/BenchmarkST/BenchmarkST_dataset/"
        "HER2 Positive Breast Tumors.zip"
    )
    her2_sections = ("A1", "B1", "C1", "D1", "E1", "F1", "G2", "H1")
    for section in her2_sections:
        spec = _base_spec(
            dataset_raw=f"HER2BT{section}",
            dataset_group="HER2BT",
            platform="benchmarkst_her2st",
            data_path=_HER2_ROOT,
            ground_truth_col="original_clusters",
            tissue_type="breast",
            tissue_context=f"BenchmarkST HER2 positive breast tumor section {section}",
            paper_summary=(
                "BenchmarkST HER2 positive breast tumor benchmark. "
                "Section-level HER2ST counts with labeled spot coordinates."
            ),
            native_obs_cols=[
                "original_clusters",
                "label",
                "x",
                "y",
                "pixel_x",
                "pixel_y",
                "spotfile_x",
                "spotfile_y",
                "spotfile_new_x",
                "spotfile_new_y",
                "spotfile_selected",
            ],
            loader_kind="benchmarkst_her2st",
            adapter_family="her2st_tsv_counts_spotfile",
            data_format_family="tsv_counts_plus_spotfile",
            current_data_path=her2_source,
            source_archive_path=her2_source,
            loader_kwargs={"section_id": section},
            note="Registry-ready HER2ST section from the BenchmarkST paper package.",
        )
        datasets[spec["dataset_key"]] = spec

    mhypo_source = (
        "data/datasets/BenchmarkST/BenchmarkST_dataset/"
        "Mouse Hypothalamus dataset for ST studies.zip"
    )
    for section in ("-0.04", "-0.09", "-0.14", "-0.19", "-0.24"):
        key = f"benchmarkst_mhypo_{_slug(section)}"
        spec = _base_spec(
            dataset_raw=f"MHypo_{section}",
            dataset_group="MHypo",
            platform="benchmarkst_mhypo",
            data_path=_MHYPO_ROOT,
            ground_truth_col="original_clusters",
            tissue_type="brain",
            tissue_context=f"BenchmarkST mouse hypothalamus MERFISH section {section}",
            paper_summary=(
                "BenchmarkST mouse hypothalamus MERFISH benchmark. "
                "Negative-sheet section with cell-level MERFISH counts."
            ),
            native_obs_cols=[
                "original_clusters",
                "Neuron_cluster_ID",
                "cell_types",
                "x",
                "y",
            ],
            loader_kind="benchmarkst_mhypo",
            adapter_family="merfish_hypothalamus_tabular",
            data_format_family="xlsx_sheet_pair",
            current_data_path=mhypo_source,
            source_archive_path=mhypo_source,
            loader_kwargs={"section_id": section},
            note="Registry-ready negative-sheet MERFISH hypothalamus section.",
        )
        spec["dataset_key"] = key
        datasets[key] = spec

    mpfc_source = (
        "data/datasets/BenchmarkST/BenchmarkST_dataset/"
        "Mouse Prefrontal Cortex dataset for ST studies.zip"
    )
    mpfc_sections = {
        "MPFC1": "20180417_BZ5_control",
        "MPFC2": "20180419_BZ9_control",
        "MPFC3": "20180424_BZ14_control",
    }
    for dataset_raw, section_id in mpfc_sections.items():
        key = f"benchmarkst_{_slug(dataset_raw)}"
        spec = _base_spec(
            dataset_raw=dataset_raw,
            dataset_group="MPFC",
            platform="benchmarkst_mpfc",
            data_path=_MPFC_ROOT,
            ground_truth_col="original_clusters",
            tissue_type="brain",
            tissue_context=f"BenchmarkST STARmap mouse prefrontal cortex section {dataset_raw}",
            paper_summary=(
                "BenchmarkST STARmap mouse prefrontal cortex benchmark. "
                "Section-level STARmap counts with cell-level labels."
            ),
            native_obs_cols=[
                "original_clusters",
                "gt",
                "x",
                "y",
            ],
            loader_kind="benchmarkst_mpfc",
            adapter_family="starmap_mpfc_xlsx_multi_sample",
            data_format_family="xlsx_multi_sample",
            current_data_path=mpfc_source,
            source_archive_path=mpfc_source,
            loader_kwargs={"section_id": section_id},
            note="Registry-ready STARmap MPFC section from the BenchmarkST paper package.",
        )
        spec["dataset_key"] = key
        datasets[key] = spec

    mvc_source = (
        "data/datasets/BenchmarkST/BenchmarkST_dataset/"
        "Mouse Visual Cortex dataset for ST studies.zip"
    )
    mvc_key = "benchmarkst_mvc"
    datasets[mvc_key] = _base_spec(
        dataset_raw="MVC",
        dataset_group="MVC",
        platform="starmap",
        data_path=_MVC_H5AD,
        ground_truth_col="label",
        tissue_type="brain",
        tissue_context="BenchmarkST STARmap mouse visual cortex",
        paper_summary=(
            "BenchmarkST STARmap mouse visual cortex benchmark. "
            "Direct h5ad package with obs-level label ground truth."
        ),
        native_obs_cols=[
            "label",
            "Total_counts",
            "X",
            "Y",
        ],
        loader_kind="direct_h5ad",
        adapter_family="h5ad_direct",
        data_format_family="h5ad",
        current_data_path=mvc_source,
        source_archive_path=mvc_source,
        note="Registry-ready STARmap visual cortex H5AD with direct obs-level GT.",
    )
    datasets[mvc_key]["dataset_key"] = mvc_key

    return datasets


__all__ = ["build_benchmarkst_datasets"]
