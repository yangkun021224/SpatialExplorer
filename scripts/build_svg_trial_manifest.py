#!/usr/bin/env python3
"""Build the SVG single-function trial manifest from local benchmark archives."""

from __future__ import annotations

import json
import tarfile
import zipfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SIMULATION_ZIP = ROOT / "data" / "datasets" / "SVG" / "SVG_Benchmarking_data" / "simulation_data.zip"
SNAKEMAKE_OUTPUTS_TAR = (
    ROOT / "data" / "datasets" / "SVG" / "SVG_Benchmarking_data" / "02_snakemake_simulate_data.tar.gz"
)
OUT_PATH = ROOT / "data" / "derived" / "core5_trials" / "svg_trial_manifest.json"

SELECTED_DATASETS = [
    "01_10x_Visium_mouse_brain",
    "21_slide_seqv2_Mouse_Olfactory_Bulb",
    "32_10x_Xenium_Human_Colon_Cancer",
    "34_MERFISH_Human_cortex",
    "49_STARmap_Wang2018_2D_zstep10_0",
]

METHODS = [
    "nnSVG",
    "Spanve",
    "SPARK-X",
    "SPARK",
    "SpatialDE2",
    "SpatialDE",
    "SOMDE",
    "MoranI",
    "scGCO",
    "SpaGCN",
    "SpaGFT",
    "GPcounts",
    "Sepal",
    "BOOST-GP",
]


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _zip_members(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with zipfile.ZipFile(path) as zf:
        return set(zf.namelist())


def _tar_members(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with tarfile.open(path, "r:gz") as tf:
        return {member.name for member in tf.getmembers() if member.isfile()}


def _archive_info(path: Path) -> dict[str, Any]:
    return {
        "path": rel(path),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else None,
    }


def build_svg_trial_manifest() -> dict[str, Any]:
    simulation_members = _zip_members(SIMULATION_ZIP)
    output_members = _tar_members(SNAKEMAKE_OUTPUTS_TAR)

    simulation_datasets = {}
    for dataset in SELECTED_DATASETS:
        member = f"simulation_data/{dataset}.h5ad"
        simulation_datasets[dataset] = {
            "member": member,
            "exists": member in simulation_members,
        }

    benchmark_output_availability = {}
    for method in METHODS:
        selected_csvs = [
            f"02_snakemake_simulate_data/output/{method}/{dataset}.csv"
            for dataset in SELECTED_DATASETS
            if f"02_snakemake_simulate_data/output/{method}/{dataset}.csv" in output_members
        ]
        all_method_csvs = [
            member
            for member in output_members
            if member.startswith(f"02_snakemake_simulate_data/output/{method}/")
            and member.endswith(".csv")
            and "/.ipynb_checkpoints/" not in member
        ]
        benchmark_output_availability[method] = {
            "selected_dataset_csv_count": len(selected_csvs),
            "selected_dataset_csvs": selected_csvs,
            "all_csv_count": len(all_method_csvs),
        }

    return {
        "schema_version": "svg_trial_manifest.v1",
        "archives": {
            "simulation_data_zip": _archive_info(SIMULATION_ZIP),
            "snakemake_outputs_tar_gz": _archive_info(SNAKEMAKE_OUTPUTS_TAR),
        },
        "selected_datasets": SELECTED_DATASETS,
        "methods": METHODS,
        "simulation_datasets": simulation_datasets,
        "benchmark_output_availability": benchmark_output_availability,
    }


def main() -> None:
    manifest = build_svg_trial_manifest()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    missing_datasets = [
        dataset
        for dataset, info in manifest["simulation_datasets"].items()
        if not info["exists"]
    ]
    print(f"Wrote {rel(OUT_PATH)}")
    print(f"selected_datasets={len(SELECTED_DATASETS)} missing_datasets={len(missing_datasets)}")
    for method, info in manifest["benchmark_output_availability"].items():
        print(
            f"{method}: selected_csvs={info['selected_dataset_csv_count']} "
            f"all_csvs={info['all_csv_count']}"
        )


if __name__ == "__main__":
    main()
