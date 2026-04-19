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


# ----------------------------------------------------------------------
# existing_columns — protect pre-existing columns (ground truth etc.)
# ----------------------------------------------------------------------
def test_existing_columns_protects_ground_truth(tmp_path):
    """Regression: mouse_brain 'cluster' GT column has 15 uniques, which
    matches expected_n_classes=15 perfectly. Without pre-step snapshot
    the normalizer would steal it. With snapshot, it must be left alone."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    gt = np.repeat(np.arange(15), 10)  # 150 cells, 15 classes (like GT)
    newer = np.repeat(np.arange(13), 12)[:150]  # 13-cluster step output
    path = _make_adata(tmp_path, {"cluster": gt, "banksy_labels": newer})

    # Pre-step snapshot: only `cluster` existed before
    step = _FakeStep(selected_tools=["banksy"])
    out = normalize_domain_columns(
        path, step,
        expected_n_classes=15,
        existing_columns=["cluster"],
    )
    cols = set(ad.read_h5ad(path).obs.columns)
    # Should rename banksy_labels (new) to banksy_domains, NOT touch cluster
    assert out == "banksy_domains"
    assert "cluster" in cols, "GT column was hijacked!"
    assert "banksy_domains" in cols
    assert "banksy_labels" not in cols


def test_existing_columns_none_keeps_old_behavior(tmp_path):
    """When existing_columns is None (test mode), all obs cols are eligible."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"domain_pred": labels})
    out = normalize_domain_columns(
        path, _FakeStep(),
        expected_n_classes=7,
        existing_columns=None,
    )
    assert out == "graphst_domains"


def test_existing_columns_empty_set_allows_rename(tmp_path):
    """existing_columns=[] means 'everything is new' — rename as normal."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"domain_pred": labels})
    out = normalize_domain_columns(
        path, _FakeStep(),
        expected_n_classes=7,
        existing_columns=[],
    )
    assert out == "graphst_domains"


def test_existing_columns_blocks_when_no_new_cols(tmp_path):
    """If the only matching column is pre-existing, skip the rename."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    gt = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"cluster": gt})
    out = normalize_domain_columns(
        path, _FakeStep(),
        expected_n_classes=7,
        existing_columns=["cluster"],
    )
    assert out is None
    assert "cluster" in ad.read_h5ad(path).obs.columns
    assert "graphst_domains" not in ad.read_h5ad(path).obs.columns


# ----------------------------------------------------------------------
# scale_name takes priority over selected_tools when they disagree
# (regression for DLPFC run 20260419_160527: scale_name="Spatial Domain
# Detection with GraphST" but selected_tools=["squidpy","banksy",...]
# caused the normalizer to treat the step as BANKSY and rename a
# spatial_leiden_graphst_fallback column to banksy_domains — hijacking
# the wrong tool's identity.)
# ----------------------------------------------------------------------
def test_scale_name_overrides_selected_tools(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"domain_pred": labels})

    # scale_name says GraphST; selected_tools list would resolve to banksy.
    # The scale_name signal must win → rename target is graphst_domains.
    step = _FakeStep(
        scale_name="Spatial Domain Detection with GraphST",
        selected_tools=["squidpy", "banksy", "stagate"],
    )
    out = normalize_domain_columns(path, step, expected_n_classes=7)
    assert out == "graphst_domains"
    assert "graphst_domains" in ad.read_h5ad(path).obs.columns


# ----------------------------------------------------------------------
# Foreign-canonical guard: don't hijack a fallback column to another
# tool's canonical name when the "right" canonical column already exists.
# ----------------------------------------------------------------------
def test_foreign_canonical_guard_blocks_hijack(tmp_path):
    """Step resolved to 'banksy' but graphst_domains already exists from
    the same step (fallback scenario). Normalizer must NOT rename a
    fallback column to banksy_domains."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    graphst_labels = np.repeat(np.arange(10), 14)  # 140 cells, 10 clusters
    fallback = np.repeat(np.arange(10), 14)
    path = _make_adata(tmp_path, {
        "graphst_domains": graphst_labels,
        "spatial_leiden_graphst_fallback": fallback,
    })

    # Force tool_id resolution to banksy via selected_tools + a neutral
    # scale_name that does not contain a known tool keyword.
    step = _FakeStep(
        scale_name="Detect domains",
        selected_tools=["banksy"],
    )
    out = normalize_domain_columns(
        path, step,
        expected_n_classes=7,
        existing_columns=[],  # both columns are "new"
    )
    assert out is None
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "banksy_domains" not in cols, "foreign canonical hijack happened"
    assert "graphst_domains" in cols
    assert "spatial_leiden_graphst_fallback" in cols
