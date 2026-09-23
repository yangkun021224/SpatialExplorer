"""Minimal dataset loader used by all per-tool runners.

Each runner runs in its own conda env (legacy_pyg / modern_pyg / cellcharter_env /
mender_env / nicheformer_env / r_spatial) — these envs deliberately do NOT have
the spatial-explorer main package installed, so we cannot `from run_agent import _load_data`.

This module ports just enough of the loading + GT-injection logic to feed adata
to the runners. It must remain dotenv-free and import-light. If you change dataset
config in run_agent.py::DATASETS, update _DATASETS below too.

Supported datasets (current final roster + supplementary legacy):
  - dlpfc_151507..151510, dlpfc_151669..151672, dlpfc_151673..151676 (12 slices)
  - sdmbench_01_* .. sdmbench_34_* (SDMBench Data ID 1-34)
  - istbench_* multi-slice rows (iSTBench combined H5AD)
  - benchmarkst_* ready rows (HER2BT, MHypo, MPFC, MVC)
  - mosta_e11.5, mosta_e12.5
  - supplementary legacy: Janesick Xenium + MOSTA E9.5/E14.5/E16.5
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Optional, Tuple


# repo root = baselines/runners/_dataset_loader.py → up two dirs
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


# ─── platform map (mirror of run_agent.py::_DATASET_PLATFORM) ────────
_DLPFC_SIDS = (
    "151507", "151508", "151509", "151510",
    "151669", "151670", "151671", "151672",
    "151673", "151674", "151675", "151676",
)

_DATASET_PLATFORM = {
    "dlpfc": "visium",
    **{f"dlpfc_{s}": "visium" for s in _DLPFC_SIDS},
    "xenium_janesick_breast_rep1":   "xenium",
    "xenium_janesick_breast_rep2":   "xenium",
    "xenium_janesick_visium_paired": "visium",
    "mosta_e9.5":  "stereo_seq",
    "mosta_e11.5": "stereo_seq",
    "mosta_e12.5": "stereo_seq",
    "mosta_e14.5": "stereo_seq",
    "mosta_e16.5": "stereo_seq",
    "stereo_seq_mosta": "stereo_seq",
    "mender_merfish_frontal_cortex_31": "merfish",
}


# ─── dataset config (h5ad_path + layer_map_tsv if any) ───────────────
_DATASETS = {
    "dlpfc": {
        "h5ad_path": "data/benchmarks/nar2025/code/NAR2025_Benchmark/Benchmark_ST_analysis-master/Dataset/DLPFC/151673/151673_filtered_feature_bc_matrix.h5",
        "ground_truth_col": "ground_truth_layer",
        "layer_map_tsv": "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 1–12/HumanPilot-master/HumanPilot-master/10X/barcode_level_layer_map.tsv",
        "layer_map_sample_id": 151673,
    },
    **{
        f"dlpfc_{sid}": {
            "h5ad_path": (
                f"data/datasets/visium/dlpfc_cohort/{sid}/"
                f"{sid}_filtered_feature_bc_matrix.h5"
            ),
            "ground_truth_col": "ground_truth_layer",
            "layer_map_tsv": "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 1–12/HumanPilot-master/HumanPilot-master/10X/barcode_level_layer_map.tsv",
            "layer_map_sample_id": int(sid),
        }
        for sid in _DLPFC_SIDS
    },
    "xenium_janesick_breast_rep1": {
        "data_path": "data/datasets/xenium/xenium_janesick_breast_rep1",
        "platform": "xenium",
        "ground_truth_col": "ground_truth_cell_type",
        "cell_type_csv": "data/datasets/xenium/xenium_janesick_breast_rep1/Cell_Barcode_Type_Matrices.csv",
        "cell_type_csv_label_col": "Cluster",
    },
    "xenium_janesick_breast_rep2": {
        "data_path": "data/datasets/xenium/xenium_janesick_breast_rep2",
        "platform": "xenium",
        "ground_truth_col": "ground_truth_cell_type",
        "cell_type_csv": "data/datasets/xenium/xenium_janesick_breast_rep2/Cell_Barcode_Type_Matrices.csv",
        "cell_type_csv_label_col": "Cluster",
    },
    "xenium_janesick_visium_paired": {
        "h5ad_path": "data/datasets/visium/xenium_janesick_visium_paired/filtered_feature_bc_matrix.h5",
        "ground_truth_col": "ground_truth_cell_type",
        "cell_type_csv": "data/datasets/visium/xenium_janesick_visium_paired/Visium_FFPE_Human_Breast_Cancer_metrics.csv",
        "cell_type_csv_label_col": "Annotation",
    },
    "mosta_e9.5": {
        "data_path": "data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 13–21/E9.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "ground_truth_col": "annotation",
    },
    "mosta_e11.5": {
        "data_path": "data/datasets/stereo_seq/mosta_e11.5/E11.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "ground_truth_col": "annotation",
    },
    "mosta_e12.5": {
        "data_path": "data/datasets/stereo_seq/mosta_e12.5/E12.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "ground_truth_col": "annotation",
    },
    "mosta_e14.5": {
        "data_path": "data/datasets/stereo_seq/mosta/E14.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "ground_truth_col": "annotation",
    },
    "mosta_e16.5": {
        "data_path": "data/datasets/stereo_seq/mosta/E16.5_E1S1.MOSTA.h5ad",
        "platform": "stereo_seq",
        "ground_truth_col": "annotation",
    },
}

def _load_sdmbench_datasets() -> dict[str, dict[str, object]]:
    """Load the SDMBench registry without importing the spatial_explorer package.

    Importing `spatial_explorer.sdmbench_registry` executes package-level imports
    from `spatial_explorer/__init__.py`, which can pull GUI / LLM dependencies
    into isolated runner envs. The registry is a standalone file, so load it by
    path and keep the runner contract import-light.
    """
    registry_path = PROJECT_ROOT / "src" / "spatial_explorer" / "sdmbench_registry.py"
    spec = importlib.util.spec_from_file_location("_spatial_explorer_sdmbench_registry", registry_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load SDMBench registry from {registry_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_sdmbench_datasets()


def _load_benchmarkst_datasets() -> dict[str, dict[str, object]]:
    registry_path = PROJECT_ROOT / "src" / "spatial_explorer" / "benchmarkst_registry.py"
    spec = importlib.util.spec_from_file_location("_spatial_explorer_benchmarkst_registry", registry_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load BenchmarkST registry from {registry_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_benchmarkst_datasets()


def _load_istbench_registry_module():
    registry_path = PROJECT_ROOT / "src" / "spatial_explorer" / "istbench_registry.py"
    spec = importlib.util.spec_from_file_location("_spatial_explorer_istbench_registry", registry_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load iSTBench registry from {registry_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_istbench_datasets() -> dict[str, dict[str, object]]:
    return _load_istbench_registry_module().build_istbench_datasets()


def _load_mender_validation_datasets() -> dict[str, dict[str, object]]:
    registry_path = PROJECT_ROOT / "src" / "spatial_explorer" / "mender_registry.py"
    spec = importlib.util.spec_from_file_location("_spatial_explorer_mender_registry", registry_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load MENDER registry from {registry_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_mender_validation_datasets()


def _load_mender_loader_module():
    loader_path = PROJECT_ROOT / "src" / "spatial_explorer" / "mender_loader.py"
    spec = importlib.util.spec_from_file_location("_spatial_explorer_mender_loader", loader_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load MENDER loader from {loader_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

_DATASETS.update(_load_benchmarkst_datasets())
_DATASETS.update(_load_istbench_datasets())
_DATASETS.update(_load_sdmbench_datasets())
_DATASETS.update(_load_mender_validation_datasets())
_DATASET_PLATFORM.update({
    key: str(spec.get("platform", "visium"))
    for key, spec in _DATASETS.items()
    if spec.get("benchmark") == "BenchmarkST"
})


def get_dataset_spec(dataset: str) -> dict:
    if dataset not in _DATASETS:
        raise KeyError(f"dataset {dataset!r} not in baselines _DATASETS")
    return _DATASETS[dataset]


def resolve_data_path(dataset: str, relpath: str) -> Path:
    """Same logic as run_agent::_resolve_data_path — prefer platform-grouped."""
    rel = Path(relpath)
    if rel.is_absolute():
        return rel
    direct_path = PROJECT_ROOT / rel
    if direct_path.exists():
        return direct_path
    parts = rel.parts
    if len(parts) >= 2 and parts[0] == "data" and parts[1] != "datasets":
        return direct_path
    if len(parts) >= 2 and parts[0] == "data" and parts[1] == "datasets":
        tail = Path(*parts[2:])
    else:
        tail = rel
    platform = _DATASET_PLATFORM.get(dataset, "visium")
    tail_parts = tail.parts
    if tail_parts and tail_parts[0] == platform:
        new_path = PROJECT_ROOT / "data" / "datasets" / tail
    else:
        new_path = PROJECT_ROOT / "data" / "datasets" / platform / tail
    old_path = PROJECT_ROOT / "data" / "datasets" / tail
    if new_path.exists():
        return new_path
    if old_path.exists():
        return old_path
    return new_path


def load_dataset(dataset: str):
    """Return (adata, ground_truth_col, platform).

    Reads h5ad / 10x Visium file. Injects ground_truth_layer (DLPFC) or
    ground_truth_cell_type (Xenium / paired Visium) into adata.obs as needed.
    For Xenium and MOSTA (non-Visium), reads the cached .h5ad directly.
    """
    import scanpy as sc
    import pandas as pd

    override_h5ad = os.environ.get("SE_RUNNER_H5AD_PATH", "")
    if override_h5ad:
        data_path = Path(override_h5ad)
        if not data_path.exists():
            raise FileNotFoundError(f"SE_RUNNER_H5AD_PATH not found: {data_path}")
        adata = sc.read_h5ad(str(data_path))
        adata.var_names_make_unique()
        gt_col = os.environ.get("SE_RUNNER_GROUND_TRUTH_COL", "")
        if not gt_col:
            for cand in (
                "ground_truth_layer",
                "ground_truth_region",
                "ground_truth_cell_type",
                "annotation",
                "Region",
                "original_clusters",
                "original_domain",
                "label",
                "tissue",
            ):
                if cand in adata.obs.columns:
                    gt_col = cand
                    break
        if (
            "slices" in adata.obs.columns
            and "original_domain" in adata.obs.columns
            and "spatial" in adata.obsm
        ):
            adata.uns["spatial_metadata"] = {
                "benchmark": "istbench",
                "slice_col": "slices",
                "spatial_key": "spatial",
            }
        return adata, gt_col or None, os.environ.get("SE_RUNNER_PLATFORM", "visium")

    ds = get_dataset_spec(dataset)
    platform = ds.get("platform", _DATASET_PLATFORM.get(dataset, "visium"))

    if ds.get("loader_kind") == "mender_sodb_merfish_31":
        loader = _load_mender_loader_module()
        data_path = resolve_data_path(dataset, ds["data_path"])
        cache_path = resolve_data_path(dataset, ds["cache_h5ad_path"])
        adata = loader.load_mender_sodb_merfish_31(data_path, cache_path)
        return adata, ds.get("ground_truth_col"), platform

    if ds.get("loader_kind") in {
        "istbench_combined_h5ad_multislice",
        "istbench_tnbc_slice_representation_h5ad",
    }:
        registry = _load_istbench_registry_module()
        adata = registry.load_istbench_dataset(dataset)
        adata.var_names_make_unique()
        return adata, ds.get("ground_truth_col"), platform

    if ds.get("loader_kind") == "h5ad_direct":
        source_key = "data_path" if ds.get("data_path") else "h5ad_path"
        data_path = resolve_data_path(dataset, ds[source_key])
        if not data_path.exists():
            raise FileNotFoundError(f"{source_key} not found: {data_path}")
        adata = sc.read_h5ad(str(data_path))
        adata.var_names_make_unique()
        return adata, ds.get("ground_truth_col"), platform

    # Non-Visium datasets go through the project loader so platform metadata,
    # coordinate normalization, and BenchmarkST section kwargs stay consistent.
    if platform != "visium" and (ds.get("data_path") or ds.get("h5ad_path")):
        source_key = "data_path" if ds.get("data_path") else "h5ad_path"
        data_path = resolve_data_path(dataset, ds[source_key])
        if not data_path.exists():
            raise FileNotFoundError(f"{source_key} not found: {data_path}")
        from spatial_explorer.data_io import load_dataset as _load_platform
        loader_kwargs = dict(ds.get("loader_kwargs", {}) or {})
        adata = _load_platform(data_path, platform=platform, **loader_kwargs)
    elif ds.get("data_path"):
        data_path = resolve_data_path(dataset, ds["data_path"])
        if data_path.is_file() and data_path.suffix == ".h5ad":
            adata = sc.read_h5ad(str(data_path))
        elif data_path.is_dir():
            cached = data_path / "adata.h5ad"
            if cached.exists():
                adata = sc.read_h5ad(str(cached))
            else:
                from spatial_explorer.data_io import load_dataset as _load_platform
                adata = _load_platform(data_path, platform=platform, subsample_n=None)
        else:
            raise FileNotFoundError(f"data_path not found: {data_path}")
    else:
        # Visium: read 10x .h5 (or fallback to .h5ad)
        h5ad_path = resolve_data_path(dataset, ds["h5ad_path"])
        try:
            adata = sc.read_h5ad(str(h5ad_path))
        except (OSError, ValueError, KeyError, TypeError):
            adata = sc.read_visium(
                str(h5ad_path.parent),
                count_file=h5ad_path.name,
            )
        adata.var_names_make_unique()

    # ── Inject DLPFC layer GT ────────────────────────────────────────
    if ds.get("layer_map_tsv"):
        layer_path = resolve_data_path(dataset, ds["layer_map_tsv"])
        if layer_path.exists():
            df = pd.read_csv(
                str(layer_path), sep="\t", header=None,
                names=["barcode", "sample_id", "layer"],
            )
            sid = ds.get("layer_map_sample_id")
            if sid is not None:
                df = df[df["sample_id"] == sid]
            mapping = dict(zip(df["barcode"].astype(str), df["layer"].astype(str)))
            adata.obs["ground_truth_layer"] = pd.Categorical(
                adata.obs_names.to_series().map(mapping)
            )

    # ── Inject cell-type GT for Xenium / paired Visium ──────────────
    if ds.get("cell_type_csv"):
        csv_path = resolve_data_path(dataset, ds["cell_type_csv"])
        if csv_path.exists():
            df = pd.read_csv(str(csv_path))
            barcode_col = "Barcode" if "Barcode" in df.columns else df.columns[0]
            label_col = ds.get("cell_type_csv_label_col", "Cluster")
            if label_col in df.columns:
                mapping = dict(
                    zip(df[barcode_col].astype(str), df[label_col].astype(str))
                )
                target_col = ds.get("ground_truth_col", "ground_truth_cell_type")
                adata.obs[target_col] = pd.Categorical(
                    adata.obs_names.to_series().map(mapping)
                )

    gt_col = ds.get("ground_truth_col")
    return adata, gt_col, platform
