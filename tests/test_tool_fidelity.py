"""Unit tests for tool_fidelity detection + retry-hint formatting."""
from __future__ import annotations

import anndata as ad
import numpy as np
import pandas as pd
import pytest

from spatial_explorer.agents.tool_fidelity import (
    _extract_error_hint,
    detect_silent_failures,
    format_retry_hint,
)


def _make_adata(n=30, obs_cols: dict | None = None):
    X = np.random.RandomState(0).rand(n, 5)
    obs = pd.DataFrame(index=[f"c{i}" for i in range(n)])
    for k, v in (obs_cols or {}).items():
        obs[k] = pd.Categorical(v)
    return ad.AnnData(X=X, obs=obs)


def test_no_failures_returns_empty(tmp_path):
    p = tmp_path / "a.h5ad"
    _make_adata(obs_cols={"novae_domains": ["a"] * 30}).write_h5ad(p)
    assert detect_silent_failures(p, ["novae"]) == []


def test_explicit_fallback_column_flagged(tmp_path):
    p = tmp_path / "a.h5ad"
    _make_adata(obs_cols={"novae_leiden_fallback": ["a"] * 30}).write_h5ad(p)
    out = detect_silent_failures(p, ["novae"])
    assert len(out) == 1
    assert out[0]["tool_id"] == "novae"
    assert out[0]["detection"] == "explicit_fallback_column"
    assert out[0]["fallback_column"] == "novae_leiden_fallback"


def test_shadow_copy_flagged(tmp_path):
    """canonical + matching fallback present → detector flags via explicit path
    (strongest signal wins); shadow-copy semantics tested separately."""
    p = tmp_path / "a.h5ad"
    labels = ["x"] * 15 + ["y"] * 15
    _make_adata(obs_cols={
        "novae_domains": labels,
        "novae_leiden_fallback": labels,
    }).write_h5ad(p)
    out = detect_silent_failures(p, ["novae"])
    assert len(out) == 1
    # When both patterns present, explicit fallback detection takes priority
    assert out[0]["detection"] == "explicit_fallback_column"
    assert out[0]["fallback_column"] == "novae_leiden_fallback"


def test_shadow_copy_without_tool_fallback_col(tmp_path):
    """canonical == OTHER tool's fallback (no own `novae_leiden_fallback`) → shadow."""
    p = tmp_path / "a.h5ad"
    labels = ["x"] * 15 + ["y"] * 15
    _make_adata(obs_cols={
        "novae_domains": labels,
        # Different tool's fallback column, but same values copied in
        "stagate_leiden_fallback": labels,
    }).write_h5ad(p)
    out = detect_silent_failures(p, ["novae"])
    assert len(out) == 1
    assert out[0]["detection"] == "shadow_fallback"
    assert out[0]["shadowed_column"] == "novae_domains"
    assert out[0]["fallback_column"] == "stagate_leiden_fallback"


def test_shadow_copy_distinct_content_not_flagged(tmp_path):
    """Different content → real library ran, not a shadow copy."""
    p = tmp_path / "a.h5ad"
    _make_adata(obs_cols={
        "novae_domains": ["real"] * 30,
        "novae_leiden_fallback": ["fallback"] * 30,
    }).write_h5ad(p)
    out = detect_silent_failures(p, ["novae"])
    # Different content → no shadow-fallback; still flagged for presence of
    # the explicit fallback column though.
    assert len(out) == 1
    assert out[0]["detection"] == "explicit_fallback_column"


def test_multiple_tools_each_counted_once(tmp_path):
    p = tmp_path / "a.h5ad"
    _make_adata(obs_cols={
        "novae_leiden_fallback": ["a"] * 30,
        "stagate_leiden_fallback": ["b"] * 30,
    }).write_h5ad(p)
    out = detect_silent_failures(p, ["novae", "stagate", "novae"])  # dup
    ids = sorted(f["tool_id"] for f in out)
    assert ids == ["novae", "stagate"]


def test_missing_h5ad_returns_empty():
    out = detect_silent_failures("/nonexistent/path.h5ad", ["novae"])
    assert out == []


def test_empty_selected_tools_returns_empty(tmp_path):
    p = tmp_path / "a.h5ad"
    _make_adata(obs_cols={"novae_leiden_fallback": ["a"] * 30}).write_h5ad(p)
    assert detect_silent_failures(p, []) == []


def test_shadow_copies_disabled(tmp_path):
    p = tmp_path / "a.h5ad"
    labels = ["x"] * 30
    _make_adata(obs_cols={
        "novae_domains": labels,
        "novae_leiden_fallback": labels,
    }).write_h5ad(p)
    # With shadow detection off, only explicit fallback is flagged
    out = detect_silent_failures(p, ["novae"], detect_shadow_copies=False)
    assert len(out) == 1
    assert out[0]["detection"] == "explicit_fallback_column"


def test_extract_error_hint_finds_error():
    f = "running novae... [novae] FAILED: Column adata.obs['novae_sid'] not found."
    h = _extract_error_hint(f, "novae")
    assert "not found" in h


def test_extract_error_hint_empty_on_missing():
    assert _extract_error_hint("", "novae") == ""
    assert _extract_error_hint("nothing relevant", "novae") == ""


def test_format_retry_hint_non_empty():
    failures = [{
        "tool_id": "novae",
        "detection": "explicit_fallback_column",
        "fallback_column": "novae_leiden_fallback",
        "error_hint": "missing novae_sid",
    }]
    h = format_retry_hint(failures)
    assert "novae" in h
    assert "Do NOT" in h
    assert "spatial_neighbors" in h


def test_format_retry_hint_empty_for_no_failures():
    assert format_retry_hint([]) == ""


def test_banksy_alias_domains_column(tmp_path):
    """banksy canonical alias list (`banksy_labels`) is recognized as
    canonical for shadow-copy detection when own fallback column absent."""
    p = tmp_path / "a.h5ad"
    labels = ["a"] * 30
    _make_adata(obs_cols={
        "banksy_labels": labels,
        # Some unrelated fallback column with identical content — shadow copy
        "novae_leiden_fallback": labels,
    }).write_h5ad(p)
    out = detect_silent_failures(p, ["banksy"])
    assert len(out) == 1
    assert out[0]["detection"] == "shadow_fallback"
    assert out[0]["shadowed_column"] == "banksy_labels"
