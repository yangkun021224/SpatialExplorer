"""Unit tests for DataProfiler module (Task 3.1)."""
from __future__ import annotations

import numpy as np
import pandas as pd

import anndata as ad

from spatial_explorer.data_scout import (
    DataProfile,
    DataProfiler,
    bin_scale,
    bin_sparsity,
)


def make_mock_adata(
    n_obs: int = 500,
    n_vars: int = 200,
    zero_ratio: float = 0.9,
    bbox_size: float = 5000.0,
    species: str = "mouse",
    gt_col: str | None = None,
    gt_n_classes: int = 3,
    seed: int = 42,
) -> ad.AnnData:
    """Build a synthetic AnnData for testing."""
    rng = np.random.default_rng(seed)

    X = rng.poisson(lam=0.5, size=(n_obs, n_vars)).astype(np.float32)
    mask = rng.random(X.shape) < zero_ratio
    X[mask] = 0

    if species == "mouse":
        var_names = [f"Gene{i}" for i in range(n_vars)]
    elif species == "human":
        var_names = [f"GENE{i}" for i in range(n_vars)]
    else:
        var_names = [f"g{i}" for i in range(n_vars)]

    coords = rng.uniform(0, bbox_size, size=(n_obs, 2))

    obs_df = pd.DataFrame(index=[f"spot{i}" for i in range(n_obs)])
    if gt_col is not None:
        obs_df[gt_col] = [f"class{i % gt_n_classes}" for i in range(n_obs)]
        obs_df[gt_col] = obs_df[gt_col].astype("category")

    adata = ad.AnnData(
        X=X,
        obs=obs_df,
        var=pd.DataFrame(index=var_names),
    )
    adata.obsm["spatial"] = coords
    return adata


def test_bin_scale_small():
    assert bin_scale(500) == "small"
    assert bin_scale(999) == "small"


def test_bin_scale_medium():
    assert bin_scale(1000) == "medium"
    assert bin_scale(5000) == "medium"
    assert bin_scale(9999) == "medium"


def test_bin_scale_large():
    assert bin_scale(10000) == "large"
    assert bin_scale(30000) == "large"


def test_bin_scale_xlarge():
    assert bin_scale(50000) == "xlarge"
    assert bin_scale(200000) == "xlarge"


def test_bin_sparsity():
    assert bin_sparsity(0.5) == "low"
    assert bin_sparsity(0.9) == "medium"
    assert bin_sparsity(0.96) == "high"


def test_profiler_returns_data_profile_type():
    adata = make_mock_adata()
    profiler = DataProfiler()
    result = profiler.profile(adata, dataset_name="test")
    assert isinstance(result, DataProfile)


def test_profiler_basic_shape():
    adata = make_mock_adata(n_obs=800, n_vars=150)
    profile = DataProfiler().profile(adata, dataset_name="basic")
    assert profile.n_obs == 800
    assert profile.n_vars == 150
    assert profile.scale_bin == "small"
    assert 0.85 <= profile.zero_ratio <= 0.99
    assert profile.sparsity_bin in ("medium", "high")


def test_profiler_species_mouse():
    adata = make_mock_adata(species="mouse")
    profile = DataProfiler().profile(adata)
    assert profile.species_guess == "mouse"
    assert profile.species_confidence in ("high", "medium")


def test_profiler_species_human():
    adata = make_mock_adata(species="human")
    profile = DataProfiler().profile(adata)
    assert profile.species_guess == "human"


def test_profiler_ground_truth_detection():
    adata = make_mock_adata(gt_col="cluster", gt_n_classes=7)
    profile = DataProfiler().profile(
        adata, dataset_name="test", ground_truth_col="cluster"
    )
    assert profile.has_ground_truth
    assert profile.ground_truth_col == "cluster"
    assert profile.ground_truth_n_classes == 7


def test_profiler_ground_truth_classes_ignore_unlabeled():
    adata = make_mock_adata(gt_col="ground_truth_region", gt_n_classes=3)
    adata.obs["ground_truth_region"] = [
        "R1", "R2", "R3", "Unlabeled", "unknown",
    ] * (adata.n_obs // 5)
    adata.obs["ground_truth_region"] = adata.obs["ground_truth_region"].astype("category")
    profile = DataProfiler().profile(
        adata, dataset_name="xenium", ground_truth_col="ground_truth_region"
    )
    assert profile.has_ground_truth
    assert profile.ground_truth_n_classes == 3


def test_profiler_no_ground_truth():
    adata = make_mock_adata()
    profile = DataProfiler().profile(adata)
    assert not profile.has_ground_truth
    assert profile.ground_truth_col is None
    assert profile.ground_truth_n_classes is None


def test_profiler_spatial_bbox():
    adata = make_mock_adata(bbox_size=4000.0)
    profile = DataProfiler().profile(adata)
    assert profile.spatial_bbox_width > 0
    assert profile.spatial_bbox_height > 0
    assert profile.spot_density > 0


def test_profiler_platform_visium_signature():
    adata = make_mock_adata(n_obs=3000, bbox_size=8000.0)
    profile = DataProfiler().profile(adata)
    assert profile.platform_guess == "visium"


def test_profiler_canonicalizes_loader_platform_alias():
    adata = make_mock_adata(n_obs=3000, bbox_size=8000.0)
    adata.uns["spatial_metadata"] = {
        "platform": "benchmarkst_mhypo",
        "resolution_um": 1.0,
        "has_he": False,
        "coord_unit": "um",
    }
    profile = DataProfiler().profile(adata)
    assert profile.platform_guess == "merfish"
    assert profile.platform_confidence == "definitive"


def test_profiler_he_flags_passthrough():
    adata = make_mock_adata()
    p1 = DataProfiler().profile(adata, has_he_image=True, has_reference_scrna=False)
    assert p1.has_he_image is True
    assert p1.has_reference_scrna is False
    p2 = DataProfiler().profile(adata, has_he_image=False, has_reference_scrna=True)
    assert p2.has_he_image is False
    assert p2.has_reference_scrna is True


def test_profiler_to_dict_serializable():
    import json
    adata = make_mock_adata()
    profile = DataProfiler().profile(adata, dataset_name="serialize-test")
    d = profile.to_dict()
    s = json.dumps(d)
    assert "serialize-test" in s
    reloaded = json.loads(s)
    assert reloaded["n_obs"] == profile.n_obs


def test_profiler_handles_missing_spatial():
    adata = make_mock_adata()
    del adata.obsm["spatial"]
    profile = DataProfiler().profile(adata)
    assert profile.spatial_bbox_width == 0.0
    assert profile.platform_guess == "unknown"


def test_profiler_morans_I_computed_or_fallback():
    """Moran's I should either compute or gracefully return zeros."""
    adata = make_mock_adata(n_obs=500, n_vars=200)
    profile = DataProfiler().profile(adata)
    assert isinstance(profile.morans_I_top20_mean, float)
    assert isinstance(profile.morans_I_top5_genes, dict)


# ─── Phase 5.x P5X-2: Moran's I computation status diagnostics ───────────────


def test_profiler_morans_status_ok_on_normal_data():
    """Normal synthetic spatial data should yield status='ok'."""
    adata = make_mock_adata(n_obs=500, n_vars=200)
    profile = DataProfiler().profile(adata)
    assert profile.morans_computation_status == "ok"


def test_profiler_morans_status_failed_unknown_on_missing_spatial(recwarn):
    """Missing obsm['spatial'] triggers KeyError inside the squidpy path
    → status='failed_unknown', zeros populated, empty top5 dict."""
    adata = make_mock_adata()
    del adata.obsm["spatial"]
    profile = DataProfiler().profile(adata)
    assert profile.morans_computation_status == "failed_unknown"
    assert profile.morans_I_top20_mean == 0.0
    assert profile.morans_I_top5_genes == {}


def test_profiler_morans_status_failed_import(monkeypatch):
    """If squidpy import fails, status must be 'failed_import'."""
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "squidpy":
            raise ImportError("mocked: squidpy unavailable")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    from spatial_explorer.data_scout.data_profiler import _compute_spatial_signal_top20

    adata = make_mock_adata()
    mean, mx, mn, top5, status = _compute_spatial_signal_top20(adata)
    assert status == "failed_import"
    assert mean == mx == mn == 0.0
    assert top5 == {}


def test_profiler_morans_status_default_backward_compat():
    """DataProfile constructed without passing the new field must default to 'ok'."""
    p = DataProfile(
        n_obs=100, n_vars=50, zero_ratio=0.9, median_umi=100.0,
        spatial_bbox_width=1000, spatial_bbox_height=1000, spot_density=0.0001,
        platform_guess="visium", platform_confidence="high",
        morans_I_top20_mean=0.3, morans_I_top20_max=0.5, morans_I_top20_min=0.1,
    )
    assert p.morans_computation_status == "ok"
