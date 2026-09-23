"""Programmatic registry for SDMBench Data ID 1-34.

The registry keeps the main benchmark datasets in one place so both the
agent loader and baseline runners can reuse the same dataset metadata.
All paths are relative to the repository root.
"""

from __future__ import annotations

import re

def _slug(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", text).strip("_").lower()


def _entry(
    *,
    manifest_id: int,
    manifest_name: str,
    technology: str,
    platform: str,
    h5ad_path: str,
    ground_truth_col: str,
    native_obs_cols: list[str],
    tissue_type: str,
    tissue_context: str,
    paper_summary: str,
    loader_kind: str = "",
) -> tuple[str, dict[str, object]]:
    key = f"sdmbench_{manifest_id:02d}_{_slug(manifest_name)}"
    return key, {
        "benchmark": "SDMBench",
        "manifest_data_id": manifest_id,
        "manifest_data_name": manifest_name,
        "technology": technology,
        "platform": platform,
        "loader_kind": loader_kind,
        "h5ad_path": h5ad_path,
        "tissue_type": tissue_type,
        "tissue_context": tissue_context,
        "paper_summary": paper_summary,
        "ground_truth_col": ground_truth_col,
        "native_obs_cols": native_obs_cols,
    }


def build_sdmbench_datasets() -> dict[str, dict[str, object]]:
    """Return dataset specs for SDMBench Data ID 1-34."""
    datasets: dict[str, dict[str, object]] = {}

    # 2026-09-22 重新解包到 data/benchmarks/sdmbench/data/ 下（压缩包同名目录），
    # 各文件的对应关系见 data/targets/sdd_dataset_manifest.csv。
    mosta_root = "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 13\u201321"
    new_dataset_root = "data/benchmarks/sdmbench/data/new SDMBench dataset"
    dlpfc_root = f"{new_dataset_root}/10x visium datasets"
    baristaseq_root = f"{new_dataset_root}/BaristaSeq datasets"
    merfish_root = f"{new_dataset_root}/MERFISH datasets"
    starmap_root = f"{new_dataset_root}/STARmap datasets"

    def add(**kwargs) -> None:
        key, spec = _entry(**kwargs)
        datasets[key] = spec

    # DLPFC 1-12
    dlpfc_slices = [
        (1, "151507"), (2, "151508"), (3, "151509"), (4, "151510"),
        (5, "151669"), (6, "151670"), (7, "151671"), (8, "151672"),
        (9, "151673"), (10, "151674"), (11, "151675"), (12, "151676"),
    ]
    for manifest_id, name in dlpfc_slices:
        add(
            manifest_id=manifest_id,
            manifest_name=name,
            technology="10x Visium",
            platform="visium",
            h5ad_path=f"{dlpfc_root}/{name}.h5ad",
            ground_truth_col="Region",
            native_obs_cols=["Region", "array_row", "array_col"],
            tissue_type="brain",
            tissue_context=f"SDMBench DLPFC slice {name} (10x Visium)",
            paper_summary=(
                f"SDMBench DLPFC slice {name}. Human cortex layer benchmark with "
                "Region ground truth."
            ),
        )

    # MOSTA E9.5 13-17
    mosta_e95 = [
        (13, "E9.5_E1S1.MOSTA"),
        (14, "E9.5_E2S1.MOSTA"),
        (15, "E9.5_E2S2.MOSTA"),
        (16, "E9.5_E2S3.MOSTA"),
        (17, "E9.5_E2S4.MOSTA"),
    ]
    for manifest_id, name in mosta_e95:
        add(
            manifest_id=manifest_id,
            manifest_name=name,
            technology="Stereo-seq",
            platform="stereo_seq",
            h5ad_path=f"{mosta_root}/{name}.h5ad",
            ground_truth_col="annotation",
            native_obs_cols=["annotation"],
            tissue_type="embryo",
            tissue_context=f"SDMBench MOSTA E9.5 slice {name}",
            paper_summary=(
                f"SDMBench MOSTA E9.5 slice {name}. Stereo-seq embryo benchmark "
                "with annotation ground truth."
            ),
        )

    # MOSTA E10.5 18-21
    mosta_e105 = [
        (18, "E10.5_E1S1.MOSTA"),
        (19, "E10.5_E1S2.MOSTA"),
        (20, "E10.5_E1S3.MOSTA"),
        (21, "E10.5_E2S1.MOSTA"),
    ]
    for manifest_id, name in mosta_e105:
        add(
            manifest_id=manifest_id,
            manifest_name=name,
            technology="Stereo-seq",
            platform="stereo_seq",
            h5ad_path=f"{mosta_root}/{name}.h5ad",
            ground_truth_col="annotation",
            native_obs_cols=["annotation"],
            tissue_type="embryo",
            tissue_context=f"SDMBench MOSTA E10.5 slice {name}",
            paper_summary=(
                f"SDMBench MOSTA E10.5 slice {name}. Stereo-seq embryo benchmark "
                "with annotation ground truth."
            ),
        )

    # BaristaSeq 22-24
    baristaseq = [
        (22, "Slice_1"),
        (23, "Slice_2"),
        (24, "Slice_3"),
    ]
    for manifest_id, name in baristaseq:
        add(
            manifest_id=manifest_id,
            manifest_name=name,
            technology="BaristaSeq",
            platform="slide_seq",
            h5ad_path=f"{baristaseq_root}/{name}_removed.h5ad",
            ground_truth_col="Region",
            native_obs_cols=["Region", "x", "y", "x_um", "y_um", "depth_um", "Slice"],
            tissue_type="brain",
            tissue_context=f"SDMBench BaristaSeq slice {name}",
            paper_summary=(
                f"SDMBench BaristaSeq slice {name}. Primary visual cortex region "
                "benchmark with Region ground truth."
            ),
            loader_kind="h5ad_direct",
        )

    # MERFISH 25-29
    merfish = [
        (25, "MERFISH_0.04"),
        (26, "MERFISH_0.09"),
        (27, "MERFISH_0.14"),
        (28, "MERFISH_0.19"),
        (29, "MERFISH_0.24"),
    ]
    for manifest_id, name in merfish:
        add(
            manifest_id=manifest_id,
            manifest_name=name,
            technology="MERFISH",
            platform="merfish",
            h5ad_path=f"{merfish_root}/{name}.h5ad",
            ground_truth_col="Region",
            native_obs_cols=["Region", "cell_class", "neuron_class", "domain"],
            tissue_type="brain",
            tissue_context=f"SDMBench MERFISH slice {name}",
            paper_summary=(
                f"SDMBench MERFISH slice {name}. Hypothalamus benchmark with "
                "Region ground truth."
            ),
            loader_kind="h5ad_direct",
        )

    # osmFISH 30
    add(
        manifest_id=30,
        manifest_name="osmfish",
        technology="osmFISH",
        platform="merfish",
        h5ad_path=f"{new_dataset_root}/osmfish_remove_excluded.h5ad",
        ground_truth_col="Region",
        native_obs_cols=["Region", "ClusterName", "ClusterID"],
        tissue_type="brain",
        tissue_context="SDMBench osmFISH somatosensory cortex",
        paper_summary=(
            "SDMBench osmFISH somatosensory cortex. Region ground truth with "
            "ClusterName as supplemental annotation."
        ),
        loader_kind="h5ad_direct",
    )

    # STARmap MPFC 31-33
    starmap_mpfc = [
        (31, "20180417_BZ5_control"),
        (32, "20180419_BZ9_control"),
        (33, "20180424_BZ14_control"),
    ]
    for manifest_id, name in starmap_mpfc:
        add(
            manifest_id=manifest_id,
            manifest_name=name,
            technology="STARmap",
            platform="starmap",
            h5ad_path=f"{starmap_root}/{name}.h5ad",
            ground_truth_col="Region",
            native_obs_cols=["Region", "region"],
            tissue_type="brain",
            tissue_context=f"SDMBench STARmap MPFC slice {name}",
            paper_summary=(
                f"SDMBench STARmap MPFC slice {name}. Medial prefrontal cortex "
                "benchmark with Region ground truth."
            ),
        )

    # STARmap BY3 34
    add(
        manifest_id=34,
        manifest_name="STARmap_20180505_BY3_1k",
        technology="STARmap",
        platform="starmap",
        h5ad_path=f"{new_dataset_root}/STARmap_BY3_1k.h5ad",
        ground_truth_col="label",
        native_obs_cols=["label", "X", "Y"],
        tissue_type="brain",
        tissue_context="SDMBench STARmap primary visual cortex BY3 1k",
        paper_summary=(
            "SDMBench STARmap primary visual cortex BY3 1k. GT field is label."
        ),
    )

    return datasets
