"""Unit tests for tissue_aware.image_accessors (Phase 5.x P5X-1).

Covers VisiumAccessor.can_handle / extract_png and the extract_he_png
registry chaining contract. Phase 6 Q0-1 will add Xenium/MERFISH/Stereo-seq
accessors — stubs in place and marked skip until then.

Contract reminder: both HEImageAccessor methods MUST NEVER raise —
can_handle returns False on any error, extract_png returns None.
"""
from __future__ import annotations

import os

import numpy as np
import pytest


def _make_visium_adata(include_hires: bool = True, include_lowres: bool = False):
    import anndata as ad

    adata = ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))
    images: dict = {}
    if include_hires:
        images["hires"] = np.random.RandomState(0).rand(16, 16, 3).astype(np.float64)
    if include_lowres:
        images["lowres"] = np.random.RandomState(1).rand(8, 8, 3).astype(np.float64)
    adata.uns["spatial"] = {"LIB_ID": {"images": images, "scalefactors": {}}}
    return adata


def _make_empty_adata():
    import anndata as ad

    return ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))


# ─── VisiumAccessor.can_handle ───────────────────────────────────────────
def test_visium_can_handle_returns_true_on_hires():
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    acc = VisiumAccessor()
    assert acc.can_handle(_make_visium_adata(include_hires=True)) is True


def test_visium_can_handle_returns_true_on_lowres_only():
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    acc = VisiumAccessor()
    adata = _make_visium_adata(include_hires=False, include_lowres=True)
    assert acc.can_handle(adata) is True


def test_visium_can_handle_returns_false_on_empty_uns():
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    acc = VisiumAccessor()
    assert acc.can_handle(_make_empty_adata()) is False


def test_visium_can_handle_returns_false_when_images_missing():
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor
    import anndata as ad

    adata = ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))
    adata.uns["spatial"] = {"LIB_ID": {"images": {}, "scalefactors": {}}}
    acc = VisiumAccessor()
    assert acc.can_handle(adata) is False


def test_visium_can_handle_never_raises_on_weird_input():
    """Contract: can_handle must never raise."""
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    class _WeirdAdata:
        uns = None  # not dict-like

    acc = VisiumAccessor()
    assert acc.can_handle(_WeirdAdata()) is False


# ─── VisiumAccessor.extract_png ──────────────────────────────────────────
def test_visium_extract_png_from_hires_float(tmp_path):
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    acc = VisiumAccessor()
    adata = _make_visium_adata(include_hires=True)
    out = acc.extract_png(adata, tmp_dir=str(tmp_path), dataset_name="unit")
    assert out is not None
    assert os.path.exists(out)
    assert out.endswith(".png")
    # File is a real PNG (magic bytes)
    with open(out, "rb") as f:
        assert f.read(8) == b"\x89PNG\r\n\x1a\n"


def test_visium_extract_png_falls_back_to_lowres(tmp_path):
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    acc = VisiumAccessor()
    adata = _make_visium_adata(include_hires=False, include_lowres=True)
    out = acc.extract_png(adata, tmp_dir=str(tmp_path), dataset_name="unit")
    assert out is not None and os.path.exists(out)


def test_visium_extract_png_handles_uint8(tmp_path):
    """uint8 arrays should be accepted without re-scaling."""
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor
    import anndata as ad

    adata = ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))
    img = (np.random.RandomState(0).rand(16, 16, 3) * 255).astype(np.uint8)
    adata.uns["spatial"] = {"LIB_ID": {"images": {"hires": img}, "scalefactors": {}}}

    acc = VisiumAccessor()
    out = acc.extract_png(adata, tmp_dir=str(tmp_path), dataset_name="unit")
    assert out is not None and os.path.exists(out)


def test_visium_extract_png_returns_none_on_2d_image(tmp_path):
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor
    import anndata as ad

    adata = ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))
    bad = np.random.RandomState(0).rand(16, 16).astype(np.float64)  # 2-D, not (H,W,3)
    adata.uns["spatial"] = {"LIB_ID": {"images": {"hires": bad}, "scalefactors": {}}}

    acc = VisiumAccessor()
    out = acc.extract_png(adata, tmp_dir=str(tmp_path), dataset_name="unit")
    assert out is None


def test_visium_extract_png_returns_none_on_missing_images(tmp_path):
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    acc = VisiumAccessor()
    out = acc.extract_png(_make_empty_adata(), tmp_dir=str(tmp_path), dataset_name="unit")
    assert out is None


def test_visium_extract_png_never_raises_on_weird_input(tmp_path):
    from spatial_explorer.tissue_aware.image_accessors import VisiumAccessor

    class _WeirdAdata:
        uns = None

    acc = VisiumAccessor()
    assert acc.extract_png(_WeirdAdata(), tmp_dir=str(tmp_path)) is None


# ─── extract_he_png router ────────────────────────────────────────────────
def test_extract_he_png_uses_visium_accessor(tmp_path):
    from spatial_explorer.tissue_aware.image_accessors import extract_he_png

    adata = _make_visium_adata(include_hires=True)
    out = extract_he_png(adata, tmp_dir=str(tmp_path), dataset_name="routed")
    assert out is not None and os.path.exists(out)
    # Temp file prefix includes dataset name for debuggability
    assert "routed" in os.path.basename(out)


def test_extract_he_png_returns_none_when_no_accessor_matches():
    from spatial_explorer.tissue_aware.image_accessors import extract_he_png

    adata = _make_empty_adata()
    assert extract_he_png(adata) is None


def test_extract_he_png_skips_misbehaving_accessor(monkeypatch, tmp_path):
    """A rogue accessor that raises should not stop the chain."""
    from spatial_explorer.tissue_aware import image_accessors as mod
    from spatial_explorer.tissue_aware.image_accessors.base import HEImageAccessor

    class _Explosive(HEImageAccessor):
        name = "boom"

        def can_handle(self, adata):
            raise RuntimeError("defensive isolation test")

        def extract_png(self, adata, tmp_dir=None, dataset_name=""):
            return None

    # Inject explosive accessor FIRST, then real Visium
    from spatial_explorer.tissue_aware.image_accessors.visium import VisiumAccessor

    monkeypatch.setattr(
        mod, "_ACCESSOR_REGISTRY", [_Explosive(), VisiumAccessor()]
    )
    adata = _make_visium_adata(include_hires=True)
    out = mod.extract_he_png(adata, tmp_dir=str(tmp_path), dataset_name="chain")
    assert out is not None and os.path.exists(out)


def test_file_metadata_accessor_extracts_png(tmp_path):
    from PIL import Image
    import anndata as ad
    from spatial_explorer.tissue_aware.image_accessors import FileMetadataImageAccessor

    src = tmp_path / "he.jpg"
    Image.fromarray((np.ones((12, 10, 3)) * 127).astype(np.uint8)).save(src)
    adata = ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))
    adata.uns["spatial_metadata"] = {
        "platform": "benchmarkst_her2st",
        "has_he": True,
        "extra": {"source_image_path": str(src)},
    }

    acc = FileMetadataImageAccessor()
    assert acc.can_handle(adata) is True
    out = acc.extract_png(adata, tmp_dir=str(tmp_path), dataset_name="filemeta")
    assert out is not None and os.path.exists(out)
    with open(out, "rb") as f:
        assert f.read(8) == b"\x89PNG\r\n\x1a\n"


def test_extract_he_png_uses_file_metadata_accessor(tmp_path):
    from PIL import Image
    import anndata as ad
    from spatial_explorer.tissue_aware.image_accessors import extract_he_png

    src = tmp_path / "he.png"
    Image.fromarray((np.zeros((8, 8, 3)) + 200).astype(np.uint8)).save(src)
    adata = ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))
    adata.uns["spatial_metadata"] = {
        "platform": "benchmarkst_her2st",
        "has_he": True,
        "extra": {"source_image_path": str(src)},
    }

    out = extract_he_png(adata, tmp_dir=str(tmp_path), dataset_name="benchmarkst")
    assert out is not None and os.path.exists(out)
    assert "benchmarkst" in os.path.basename(out)


def test_file_metadata_accessor_ignores_missing_path():
    import anndata as ad
    from spatial_explorer.tissue_aware.image_accessors import FileMetadataImageAccessor

    adata = ad.AnnData(X=np.zeros((5, 3), dtype=np.float32))
    adata.uns["spatial_metadata"] = {
        "platform": "benchmarkst_her2st",
        "has_he": True,
        "extra": {"source_image_path": "/definitely/missing/he.jpg"},
    }

    acc = FileMetadataImageAccessor()
    assert acc.can_handle(adata) is False
    assert acc.extract_png(adata) is None


# ─── Phase 6 Q0-1 placeholders ───────────────────────────────────────────
@pytest.mark.skip(reason="Phase 6 Q0-1: XeniumAccessor not implemented yet")
def test_xenium_accessor_reads_ome_tiff():
    pass


@pytest.mark.skip(reason="Phase 6 Q0-1: MERFISHAccessor not implemented yet")
def test_merfish_accessor_reads_dapi_stack():
    pass


@pytest.mark.skip(reason="Phase 6 Q0-1: StereoSeqAccessor not implemented yet")
def test_stereoseq_accessor_reads_gem():
    pass
