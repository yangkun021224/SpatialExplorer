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


def test_celltype_proxy_not_renamed_to_domain_column(tmp_path):
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(4), 20)
    path = _make_adata(tmp_path, {"celltype_proxy_labels": labels})
    step = _FakeStep(
        skill_category="cell_type_annotation",
        selected_tools=["bayesspace", "scanpy"],
    )

    out = normalize_domain_columns(
        path,
        step,
        expected_n_classes=4,
        existing_columns=[],
    )

    cols = ad.read_h5ad(path).obs.columns
    assert out is None
    assert "celltype_proxy_labels" in cols
    assert "bayesspace_domains" not in cols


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
# ----------------------------------------------------------------------
# Tool-tagged fallback/tmp column sweep (Phase 5 debt #1)
# Fallback columns carry the tool in the name itself, so they can be
# canonicalized deterministically even when the primary tool resolution
# is ambiguous.
# ----------------------------------------------------------------------
def test_rename_spatial_leiden_tool_fallback(tmp_path):
    """breast_cancer case: Novae training fell back to leiden, analyst
    named the column `spatial_leiden_novae_fallback`. Normalizer must
    keep the honest fallback name instead of promoting it to `novae_domains`."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(6), 20)  # 120 cells, 6 clusters
    path = _make_adata(tmp_path, {"spatial_leiden_novae_fallback": labels})
    step = _FakeStep(
        scale_name="Spatial Domain Detection with Novae",
        selected_tools=["novae"],
    )
    out = normalize_domain_columns(path, step, expected_n_classes=6)
    assert out is None
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "novae_domains" not in cols
    assert "spatial_leiden_novae_fallback" in cols


def test_rename_underscore_fb_tmp(tmp_path):
    """mouse_brain case: `_novae_fb_tmp` tmp column leaked into obs.
    It is still a fallback/tmp column and must not become `novae_domains`."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(13), 10)[:120]
    path = _make_adata(tmp_path, {"_novae_fb_tmp": labels})
    step = _FakeStep(
        scale_name="Spatial Domain Detection with Novae",
        selected_tools=["novae"],
    )
    out = normalize_domain_columns(path, step, expected_n_classes=13)
    assert out is None
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "novae_domains" not in cols
    assert "_novae_fb_tmp" in cols


def test_sweep_skips_when_canonical_exists(tmp_path):
    """If `<tool>_domains` already exists, don't clobber it."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    real = np.repeat(np.arange(7), 20)
    leaked = np.repeat(np.arange(5), 28)
    path = _make_adata(tmp_path, {
        "novae_domains": real,
        "_novae_fb_tmp": leaked,
    })
    step = _FakeStep(selected_tools=["novae"], scale_name="Novae domain detection")
    out = normalize_domain_columns(path, step, expected_n_classes=7)
    cols = set(ad.read_h5ad(path).obs.columns)
    # canonical preserved, leaked column not clobbered
    assert "novae_domains" in cols
    assert "_novae_fb_tmp" in cols
    # No rename return since canonical already there
    assert out is None


# ----------------------------------------------------------------------
# Parallel-step abstain (Phase 5 debt #2)
# When scale_name names two or more known tools (e.g. a BANKSY+Novae
# parallel-run step), the primary rename is ambiguous. Abstain rather
# than mislabel the winning tool's output with the wrong canonical name.
# ----------------------------------------------------------------------
def test_parallel_scale_abstains_from_primary_rename(tmp_path):
    """mouse_brain regression: scale_name "Spatial Domain Detection
    with BANKSY and Novae parallel run" named both tools. Old logic
    resolved to "banksy" first and renamed `domain_labels` (the Novae
    winner promoted by the analyst) to `banksy_domains` — a mislabel.
    New logic abstains from the primary rename."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(13), 10)[:120]
    path = _make_adata(tmp_path, {"domain_labels": labels})
    step = _FakeStep(
        scale_name="Spatial Domain Detection with BANKSY and Novae parallel run",
        selected_tools=["banksy", "novae"],
    )
    out = normalize_domain_columns(path, step, expected_n_classes=13)
    assert out is None
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "domain_labels" in cols
    assert "banksy_domains" not in cols
    assert "novae_domains" not in cols


def test_parallel_still_sweeps_tool_tagged_columns(tmp_path):
    """Even in a parallel step, tool-tagged fallback columns stay honest."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    banksy_lbl = np.repeat(np.arange(11), 11)[:120]
    novae_fb = np.repeat(np.arange(13), 10)[:120]
    path = _make_adata(tmp_path, {
        "banksy_labels": banksy_lbl,
        "_novae_fb_tmp": novae_fb,
    })
    step = _FakeStep(
        scale_name="Spatial Domain Detection with BANKSY and Novae parallel run",
        selected_tools=["banksy", "novae"],
    )
    out = normalize_domain_columns(path, step, expected_n_classes=13)
    assert out is None
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "novae_domains" not in cols
    assert "_novae_fb_tmp" in cols
    # Unrelated `banksy_labels` untouched (not a canonical target, not
    # a tool-tagged fallback/tmp pattern)
    assert "banksy_labels" in cols


def test_tool_specific_alias_not_hijacked_by_other_tool(tmp_path):
    """`banksy_labels` is a BANKSY alias, not a generic Novae candidate."""
    from spatial_explorer.agents.column_normalizer import normalize_domain_columns
    import anndata as ad

    labels = np.repeat(np.arange(7), 20)
    path = _make_adata(tmp_path, {"banksy_labels": labels})
    step = _FakeStep(
        scale_name="Spatial Domain Detection with Novae",
        selected_tools=["novae"],
    )
    out = normalize_domain_columns(
        path, step,
        expected_n_classes=7,
        existing_columns=[],
    )
    assert out is None
    cols = set(ad.read_h5ad(path).obs.columns)
    assert "banksy_labels" in cols
    assert "novae_domains" not in cols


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
