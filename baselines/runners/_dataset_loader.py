"""Minimal dataset loader used by all per-tool runners.

Each runner runs in its own conda env (legacy_pyg / modern_pyg / cellcharter_env /
mender_env / nicheformer_env / r_spatial) — these envs deliberately do NOT have
the spatial-explorer main package installed, so we cannot `from run_agent import _load_data`.

This module ports just enough of the loading + GT-injection logic to feed adata
to the runners. It must remain dotenv-free and import-light. If you change dataset
config in run_agent.py::DATASETS, update _DATASETS below too.

Supported datasets (current final roster + supplementary legacy):
  - dlpfc_151507..151510, dlpfc_151669..151672, dlpfc_151673..151676 (12 slices)
  - xenium_v1_mouse_brain_section_1/2/3
  - mosta_e11.5, mosta_e12.5
  - supplementary legacy: Janesick Xenium + MOSTA E9.5/E14.5/E16.5
"""
from __future__ import annotations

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
    "xenium_v1_mouse_brain_section_1": "xenium",
    "xenium_v1_mouse_brain_section_2": "xenium",
    "xenium_v1_mouse_brain_section_3": "xenium",
    "mosta_e9.5":  "stereo_seq",
    "mosta_e11.5": "stereo_seq",
    "mosta_e12.5": "stereo_seq",
    "mosta_e14.5": "stereo_seq",
    "mosta_e16.5": "stereo_seq",
    "stereo_seq_mosta": "stereo_seq",
}


# ─── dataset config (h5ad_path + layer_map_tsv if any) ───────────────
_DATASETS = {
    "dlpfc": {
        "h5ad_path": "data/datasets/visium/dlpfc_151673/151673_filtered_feature_bc_matrix.h5",
        "ground_truth_col": "ground_truth_layer",
        "layer_map_tsv": "data/datasets/visium/dlpfc_151673/barcode_level_layer_map.tsv",
        "layer_map_sample_id": 151673,
    },
    **{
        f"dlpfc_{sid}": {
            "h5ad_path": (
                f"data/datasets/visium/dlpfc_cohort/{sid}/"
                f"{sid}_filtered_feature_bc_matrix.h5"
            ),
            "ground_truth_col": "ground_truth_layer",
            "layer_map_tsv": "data/datasets/visium/dlpfc_cohort/barcode_level_layer_map.tsv",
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
    "xenium_v1_mouse_brain_section_1": {
        "data_path": "data/datasets/xenium/mouse_brain_section_1/outs",
        "platform": "xenium",
        "ground_truth_col": "ground_truth_region",
        "cell_type_csv": "data/datasets/xenium/mouse_brain_section_1/ground_truth_salas.csv",
        "cell_type_csv_label_col": "Annotation",
    },
    "xenium_v1_mouse_brain_section_2": {
        "data_path": "data/datasets/xenium/mouse_brain_section_2/outs",
        "platform": "xenium",
        "ground_truth_col": "ground_truth_region",
        "cell_type_csv": "data/datasets/xenium/mouse_brain_section_2/ground_truth_salas.csv",
        "cell_type_csv_label_col": "Annotation",
    },
    "xenium_v1_mouse_brain_section_3": {
        "data_path": "data/datasets/xenium/mouse_brain_section_3/outs",
        "platform": "xenium",
        "ground_truth_col": "ground_truth_region",
        "cell_type_csv": "data/datasets/xenium/mouse_brain_section_3/ground_truth_salas.csv",
        "cell_type_csv_label_col": "Annotation",
    },
    "mosta_e9.5": {
        "data_path": "data/datasets/stereo_seq/mosta/E9.5_E1S1.MOSTA.h5ad",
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


def get_dataset_spec(dataset: str) -> dict:
    if dataset not in _DATASETS:
        raise KeyError(f"dataset {dataset!r} not in baselines _DATASETS")
    return _DATASETS[dataset]


def resolve_data_path(dataset: str, relpath: str) -> Path:
    """Same logic as run_agent::_resolve_data_path — prefer platform-grouped."""
    rel = Path(relpath)
    parts = rel.parts
    if len(parts) >= 2 and parts[0] == "data" and parts[1] == "datasets":
        tail = Path(*parts[2:])
    else:
        tail = rel
    platform = _DATASET_PLATFORM.get(dataset, "visium")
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

    ds = get_dataset_spec(dataset)
    platform = ds.get("platform", _DATASET_PLATFORM.get(dataset, "visium"))

    # Non-Visium with explicit data_path -> may be .h5ad directly
    if ds.get("data_path"):
        data_path = resolve_data_path(dataset, ds["data_path"])
        if data_path.is_file() and data_path.suffix == ".h5ad":
            adata = sc.read_h5ad(str(data_path))
        elif data_path.is_dir():
            # Xenium / 10x output dir. Prefer a cached h5ad if present;
            # otherwise use the project loader on raw 10x Xenium outputs.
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
