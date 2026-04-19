"""Unit tests for column_normalizer (Phase 5 P1-3).

Exercises the rename path, skip paths (wrong category, already canonical,
no candidates), expected_n_classes filtering, and never-throws contract.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pytest


# ----------------------------------------------------------------------
# Minimal step stub
# ----------------------------------------------------------------------
@dataclass
class _FakeStep:
    scale_name: str = "Detect domains"
    skill_category: str = "spatial_domain_detection"
    selected_tools: list = field(default_factory=lambda: ["graphst"])


# ----------------------------------------------------------------------
# AnnData fixture
# ----------------------------------------------------------------------
def _make_adata(tmp_path, obs_cols: dict, filename="adata_cache.h5ad"):
    import anndata as ad
    import pandas as pd

    n = len(next(iter(obs_cols.values())))
    X = np.zeros((n, 5), dtype=np.float32)
    obs = pd.DataFrame(obs_cols)
    obs.index = [f"cell_{i}" for i in range(n)]
    var = pd.DataFrame(index=[f"gene_{i}" for i in range(5)])
    adata = ad.AnnData(X=X, obs=obs, var=var)
    path = tmp_path / filename
    adata.write_h5ad(path)
    return str(path)


# ----------------------------------------------------------------------
# Rename — the core case: GraphST emits mclust / domain_pred
# ----------------------------------------------------------------------
def test_rename_domain_pred_to_graphst_domains(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(7), 20)  # 140 cells, 7 classes
    path = _make_adata(tmp_path, {"domain_pred": labels})

    out = normalize_domain_columns(path, _FakeStep(), expected_n_classes=7)
    assert out == "graphst_domains"
    adata = ad.read_h5ad(path)
    assert "graphst_domains" in adata.obs.columns
    assert "domain_pred" not in adata.obs.columns


def test_rename_mclust_to_graphst_domains(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"mclust": labels})
    out = normalize_domain_columns(path, _FakeStep(), expected_n_classes=7)
    assert out == "graphst_domains"
    assert "graphst_domains" in ad.read_h5ad(path).obs.columns


# ----------------------------------------------------------------------
# Skip paths
# ----------------------------------------------------------------------
def test_skip_when_already_canonical(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {
        "graphst_domains": labels,
        "domain_pred": labels,  # should be left alone since canonical exists
    })
    out = normalize_domain_columns(path, _FakeStep(), expected_n_classes=7)
    assert out is None
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "graphst_domains" in cols
    assert "domain_pred" in cols  # untouched


def test_skip_for_non_domain_category(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"domain_pred": labels})
    step = _FakeStep(skill_category="quality_control")
    out = normalize_domain_columns(path, step, expected_n_classes=7)
    assert out is None
    assert "domain_pred" in ad.read_h5ad(path).obs.columns


def test_skip_when_no_known_tool(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"domain_pred": labels})
    step = _FakeStep(selected_tools=["made_up_tool"])
    out = normalize_domain_columns(path, step, expected_n_classes=7)
    assert out is None


def test_skip_when_n_unique_off_target(tmp_path):
    """140 unique integers (one per row) is not a domain column — tolerance filter trips."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns

    col_values = np.arange(140)  # 140 unique
    path = _make_adata(tmp_path, {"domain_pred": col_values})
    # Also clamp to 100 unique cap — should not pick up
    out = normalize_domain_columns(path, _FakeStep(), expected_n_classes=7)
    assert out is None


# ----------------------------------------------------------------------
# Fallback search when generic name is absent
# ----------------------------------------------------------------------
def test_fallback_picks_closest_n_unique(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels_7 = np.repeat(np.arange(7), 20)
    labels_3 = np.repeat(np.arange(3), 47)[:140]
    # "my_label" has 7 uniques — should win over my_cluster=3 when expected=7
    path = _make_adata(tmp_path, {
        "my_label": labels_7,
        "my_cluster": labels_3,
    })
    step = _FakeStep(selected_tools=["banksy"])
    out = normalize_domain_columns(path, step, expected_n_classes=7)
    assert out == "banksy_domains"
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "banksy_domains" in cols
    assert "my_cluster" in cols  # untouched loser


# ----------------------------------------------------------------------
# Never-throw contract
# ----------------------------------------------------------------------
def test_missing_file_returns_none(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    out = normalize_domain_columns(
        str(tmp_path / "does_not_exist.h5ad"),
        _FakeStep(),
        expected_n_classes=7,
    )
    assert out is None


def test_corrupt_file_returns_none(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    bad = tmp_path / "broken.h5ad"
    bad.write_bytes(b"not a real h5 file")
    out = normalize_domain_columns(str(bad), _FakeStep(), expected_n_classes=7)
    assert out is None
