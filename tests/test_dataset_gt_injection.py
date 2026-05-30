"""GT injection smoke tests for the v5 dataset roster.

Verifies that `run_agent._load_data` correctly injects ground-truth labels
for the Janesick Xenium triple (Rep1/Rep2/Visium paired) and the DLPFC
cohort. The contract:

    1. `ground_truth_col` exists in `adata.obs.columns` after load.
    2. ≥95% of cells/spots map to a non-null label.
    3. Number of unique labels matches the expected cardinality.
    4. The GT column survives `clean_obs=True` whitelist cleanup.
    5. Critical native obs columns (in_tissue / array_row / array_col for
       Visium, x_centroid coords moving to obsm['spatial'] for Xenium) are
       preserved.

Datasets are large enough to be skipped automatically when their files
are missing from the local clone (CI without dataset bundles).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Bring run_agent.py onto the path (it's at the repo root, not under src/).
_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))


def _maybe_skip_if_missing(dataset_key: str) -> None:
    """Skip when the dataset's data_path / h5ad_path is not on disk."""
    from run_agent import DATASETS, _resolve_data_path

    ds = DATASETS[dataset_key]
    candidates = []
    if ds.get("data_path"):
        candidates.append(_resolve_data_path(dataset_key, ds["data_path"]))
    if ds.get("h5ad_path"):
        candidates.append(_resolve_data_path(dataset_key, ds["h5ad_path"]))
    if not any(p.exists() for p in candidates if p is not None):
        pytest.skip(
            f"{dataset_key} files not on disk — skipping "
            f"(checked {[str(p) for p in candidates]})"
        )


@pytest.mark.parametrize(
    "dataset_key,expected_n_classes,expected_label_col,min_map_ratio",
    [
        # Xenium Janesick supervised CSVs — `Cluster` is the human-readable col
        ("xenium_janesick_breast_rep1", 20, "Cluster", 0.99),
        ("xenium_janesick_breast_rep2", 20, "Cluster", 0.99),
        # CytAssist Visium paired — `Annotation` is the human-readable col
        ("xenium_janesick_visium_paired", 11, "Annotation", 0.99),
    ],
)
def test_xenium_triple_gt_injection(
    dataset_key, expected_n_classes, expected_label_col, min_map_ratio
):
    """Janesick Xenium Rep1/Rep2/paired Visium should map 100% with right cardinality."""
    _maybe_skip_if_missing(dataset_key)

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")

    from run_agent import DATASETS, _load_data

    ds = DATASETS[dataset_key]
    gt_col_expected = ds["ground_truth_col"]
    assert gt_col_expected == "ground_truth_cell_type", (
        f"{dataset_key} ground_truth_col misconfigured: {gt_col_expected!r}"
    )

    h5ad_path, summary, adata, returned_gt = _load_data(
        dataset_key, clean_obs=True,
    )

    # Returned tuple's gt_col == DATASETS["ground_truth_col"]
    assert returned_gt == gt_col_expected, (
        f"_load_data returned gt_col={returned_gt!r} but DATASETS says {gt_col_expected!r}"
    )

    # GT column must survive clean_obs=True
    assert gt_col_expected in adata.obs.columns, (
        f"{gt_col_expected!r} missing from obs after clean_obs; "
        f"obs cols: {list(adata.obs.columns)}"
    )

    s = adata.obs[gt_col_expected]
    n_total = len(s)
    n_mapped = int(s.notna().sum())
    map_ratio = n_mapped / n_total if n_total else 0.0

    assert map_ratio >= min_map_ratio, (
        f"{dataset_key}: only {n_mapped}/{n_total} ({map_ratio:.2%}) "
        f"mapped (expected ≥ {min_map_ratio:.0%})"
    )

    n_classes = int(s.dropna().nunique())
    assert n_classes == expected_n_classes, (
        f"{dataset_key}: got {n_classes} unique labels, expected {expected_n_classes}"
    )


@pytest.mark.parametrize("sid", ["151673"])
def test_dlpfc_layer_injection(sid):
    """DLPFC slices should inject ground_truth_layer (7 classes typically)."""
    dataset_key = f"dlpfc_{sid}"
    _maybe_skip_if_missing(dataset_key)

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")

    from run_agent import _load_data

    h5ad_path, summary, adata, gt_col = _load_data(dataset_key, clean_obs=True)
    assert gt_col == "ground_truth_layer"
    assert gt_col in adata.obs.columns

    s = adata.obs[gt_col]
    n_mapped = int(s.notna().sum())
    assert n_mapped / len(s) >= 0.95, (
        f"DLPFC {sid}: only {n_mapped}/{len(s)} spots mapped"
    )
    n_classes = int(s.dropna().nunique())
    # DLPFC sample 151673 has 7 layers (L1-L6 + WM)
    assert 5 <= n_classes <= 7, f"DLPFC {sid}: got {n_classes} layers"


def test_visium_paired_obs_preservation():
    """Visium paired should preserve in_tissue / array_row / array_col."""
    _maybe_skip_if_missing("xenium_janesick_visium_paired")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")

    from run_agent import _load_data

    _, _, adata, _ = _load_data("xenium_janesick_visium_paired", clean_obs=True)
    for required in ("in_tissue", "array_row", "array_col"):
        assert required in adata.obs.columns, (
            f"{required!r} dropped by clean_obs; obs={list(adata.obs.columns)}"
        )


def test_xenium_spatial_obsm_present():
    """Xenium Rep2 must have obsm['spatial'] populated after load."""
    _maybe_skip_if_missing("xenium_janesick_breast_rep2")

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")

    from run_agent import _load_data

    _, _, adata, _ = _load_data("xenium_janesick_breast_rep2", clean_obs=True)
    assert "spatial" in adata.obsm, "Xenium loader must populate obsm['spatial']"
    assert adata.obsm["spatial"].shape == (adata.n_obs, 2)


def test_non_visium_h5ad_dataset_uses_platform_loader(monkeypatch, tmp_path):
    """Stereo-seq h5ad datasets must still get loader spatial_metadata.

    MOSTA uses DATASETS["h5ad_path"] rather than "data_path"; without the
    platform loader DataScout falls back to geometry heuristics and can call
    MOSTA "merfish".
    """
    import numpy as np
    import pandas as pd
    import anndata as ad

    import run_agent

    h5ad = tmp_path / "E11.5_E1S1.MOSTA.h5ad"
    adata_in = ad.AnnData(
        X=np.ones((6, 4), dtype=np.float32),
        obs=pd.DataFrame(
            {"annotation": pd.Categorical(["a", "b", "a", "c", "b", "c"])},
            index=[f"bin{i}" for i in range(6)],
        ),
        var=pd.DataFrame(index=[f"Gene{i}" for i in range(4)]),
    )
    adata_in.obsm["spatial"] = np.column_stack([
        np.linspace(0.0, 50.0, adata_in.n_obs),
        np.linspace(0.0, 80.0, adata_in.n_obs),
    ])
    adata_in.write_h5ad(h5ad)

    monkeypatch.setitem(run_agent.DATASETS, "unit_mosta", {
        "h5ad_path": str(h5ad),
        "platform": "stereo_seq",
        "tissue_context": "unit Stereo-seq MOSTA",
        "ground_truth_col": "annotation",
        "native_obs_cols": ["annotation"],
    })
    monkeypatch.setitem(run_agent._DATASET_PLATFORM, "unit_mosta", "stereo_seq")

    _, _, adata, gt_col = run_agent._load_data("unit_mosta", clean_obs=True)

    assert gt_col == "annotation"
    assert adata.uns["spatial_metadata"]["platform"] == "stereo_seq"
