"""Unit tests for tissue_aware.get_morphology_summary (Phase 4 Task 4.4-c).

Contract: NEVER raises. Returns Optional[str].
All real VLM/Anthropic calls are mocked.
"""
from __future__ import annotations

import numpy as np
import pytest


def _make_adata_with_he(include_hires: bool = True):
    """Build a minimal AnnData-like object with a synthetic hires HE image."""
    import anndata as ad

    n = 10
    adata = ad.AnnData(X=np.zeros((n, 5), dtype=np.float32))
    if include_hires:
        # 32x32 RGB float image in [0, 1] — same dtype squidpy uses.
        img = np.random.RandomState(0).rand(32, 32, 3).astype(np.float64)
        adata.uns["spatial"] = {
            "LIB": {"images": {"hires": img}, "scalefactors": {}}
        }
    return adata


def _make_adata_no_spatial():
    import anndata as ad

    adata = ad.AnnData(X=np.zeros((10, 5), dtype=np.float32))
    return adata


# ----------------------------------------------------------------------
# Skip path: has_he_image=False or no uns["spatial"]
# ----------------------------------------------------------------------
def test_returns_none_when_has_he_image_false():
    from spatial_explorer.tissue_aware import get_morphology_summary

    adata = _make_adata_with_he(include_hires=True)
    out = get_morphology_summary(
        adata=adata,
        dataset_name="x",
        tissue_context="ctx",
        has_he_image=False,
    )
    assert out is None


def test_returns_none_when_uns_spatial_missing():
    from spatial_explorer.tissue_aware import get_morphology_summary

    adata = _make_adata_no_spatial()
    out = get_morphology_summary(
        adata=adata,
        dataset_name="x",
        tissue_context="ctx",
        has_he_image=True,
    )
    assert out is None


def test_returns_none_when_hires_missing():
    import anndata as ad

    adata = ad.AnnData(X=np.zeros((10, 5), dtype=np.float32))
    adata.uns["spatial"] = {"LIB": {"images": {}}}

    from spatial_explorer.tissue_aware import get_morphology_summary

    out = get_morphology_summary(
        adata=adata, dataset_name="x", tissue_context="ctx", has_he_image=True,
    )
    assert out is None


# ----------------------------------------------------------------------
# VLM success path (mocked)
# ----------------------------------------------------------------------
def test_returns_summary_when_vlm_succeeds(monkeypatch, tmp_path):
    from spatial_explorer.tissue_aware import get_morphology_summary
    import spatial_explorer.tissue_aware.summary as summary_mod

    captured: dict = {}

    class _FakeAnalyzer:
        def analyze_tissue(self, he_image_path, tissue_context, additional_context=""):
            captured["he_image_path"] = he_image_path
            captured["tissue_context"] = tissue_context
            captured["additional_context"] = additional_context
            return {
                "tissue_type": "mouse cortex",
                "regions": [
                    {"name": "cortex", "description": "dense", "estimated_area_fraction": 0.6},
                ],
                "spatial_relationships": "cortex superficial, WM deep",
                "notable_features": ["pial surface"],
                "hypothesis_seeds": [],
            }

        def get_region_summary(self, result):
            return (f"Tissue type: {result['tissue_type']}\n"
                    f"{len(result['regions'])} regions")

    monkeypatch.setattr(
        summary_mod, "TissueMorphologyAnalyzer",
        lambda *a, **kw: _FakeAnalyzer(),
        raising=False,
    )
    # Also patch the import location inside the function
    import spatial_explorer.tissue_aware.morphology_analyzer as morph_mod
    monkeypatch.setattr(morph_mod, "TissueMorphologyAnalyzer", _FakeAnalyzer)

    adata = _make_adata_with_he(include_hires=True)
    out = get_morphology_summary(
        adata=adata,
        dataset_name="mouse_brain",
        tissue_context="mouse brain",
        has_he_image=True,
        paper_summary="context ctx",
    )
    assert out is not None
    assert "mouse cortex" in out
    # The analyzer saw the context we passed through
    assert captured["tissue_context"] == "mouse brain"
    assert captured["additional_context"] == "context ctx"
    # The temp file was a PNG — and it should have been cleaned up
    import os
    assert not os.path.exists(captured["he_image_path"]), \
        "temp PNG should be deleted on success"


# ----------------------------------------------------------------------
# VLM failure / parse-error paths
# ----------------------------------------------------------------------
def test_returns_none_when_analyzer_raises(monkeypatch):
    from spatial_explorer.tissue_aware import get_morphology_summary
    import spatial_explorer.tissue_aware.morphology_analyzer as morph_mod

    class _BadAnalyzer:
        def analyze_tissue(self, **kw):
            raise RuntimeError("proxy 524")

        def get_region_summary(self, r):
            return ""

    monkeypatch.setattr(morph_mod, "TissueMorphologyAnalyzer", _BadAnalyzer)

    out = get_morphology_summary(
        adata=_make_adata_with_he(),
        dataset_name="x",
        tissue_context="ctx",
        has_he_image=True,
    )
    assert out is None


def test_returns_none_on_parse_error(monkeypatch):
    from spatial_explorer.tissue_aware import get_morphology_summary
    import spatial_explorer.tissue_aware.morphology_analyzer as morph_mod

    class _ParseErrAnalyzer:
        def analyze_tissue(self, **kw):
            return {"parse_error": True, "raw_response": "not json"}

        def get_region_summary(self, r):
            return ""

    monkeypatch.setattr(morph_mod, "TissueMorphologyAnalyzer", _ParseErrAnalyzer)

    out = get_morphology_summary(
        adata=_make_adata_with_he(),
        dataset_name="x",
        tissue_context="ctx",
        has_he_image=True,
    )
    assert out is None


def test_returns_none_on_empty_summary(monkeypatch):
    from spatial_explorer.tissue_aware import get_morphology_summary
    import spatial_explorer.tissue_aware.morphology_analyzer as morph_mod

    class _EmptyAnalyzer:
        def analyze_tissue(self, **kw):
            return {"tissue_type": "x", "regions": []}

        def get_region_summary(self, r):
            return "   "  # whitespace only

    monkeypatch.setattr(morph_mod, "TissueMorphologyAnalyzer", _EmptyAnalyzer)

    out = get_morphology_summary(
        adata=_make_adata_with_he(),
        dataset_name="x",
        tissue_context="ctx",
        has_he_image=True,
    )
    assert out is None
