"""Tests for the data_io multi-platform loader module."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import (
    ensure_float64_coords,
    pixels_to_microns,
    scale_coords,
)
from spatial_explorer.data_io.factory import _build_registry, load_dataset


# ─── SpatialMetadata tests ───────────────────────────────────────────


class TestSpatialMetadata:
    def test_to_dict_required_fields(self):
        meta = SpatialMetadata(
            platform="xenium",
            resolution_um=0.5,
            has_he=True,
        )
        d = meta.to_dict()
        assert d["platform"] == "xenium"
        assert d["resolution_um"] == 0.5
        assert d["has_he"] is True
        assert d["coord_unit"] == "um"
        assert "extra" not in d  # empty extra is stripped

    def test_to_dict_with_extra(self):
        meta = SpatialMetadata(
            platform="visium_hd",
            resolution_um=8.0,
            has_he=True,
            extra={"bin_size_um": 8},
        )
        d = meta.to_dict()
        assert d["extra"] == {"bin_size_um": 8}

    def test_default_coord_unit(self):
        meta = SpatialMetadata(platform="merfish", resolution_um=1.0, has_he=False)
        assert meta.coord_unit == "um"


# ─── Coordinate normalizer tests ─────────────────────────────────────


class TestCoordNormalizer:
    def _make_adata(self, coords):
        """Create a minimal mock AnnData with obsm['spatial']."""
        import numpy as np

        adata = MagicMock()
        adata.obsm = {"spatial": np.array(coords, dtype=np.float64)}
        return adata

    def test_pixels_to_microns(self):
        import numpy as np

        adata = self._make_adata([[100.0, 200.0], [300.0, 400.0]])
        result = pixels_to_microns(adata, microns_per_pixel=0.274)
        expected = np.array([[27.4, 54.8], [82.2, 109.6]])
        np.testing.assert_allclose(result.obsm["spatial"], expected, rtol=1e-5)

    def test_scale_coords(self):
        import numpy as np

        adata = self._make_adata([[10.0, 20.0], [30.0, 40.0]])
        result = scale_coords(adata, scale_factor=0.5)
        expected = np.array([[5.0, 10.0], [15.0, 20.0]])
        np.testing.assert_allclose(result.obsm["spatial"], expected)

    def test_ensure_float64_coords_3col(self):
        import numpy as np

        adata = self._make_adata([[1, 2, 3], [4, 5, 6]])
        adata.obsm["spatial"] = np.array([[1, 2, 3], [4, 5, 6]], dtype=np.int32)
        result = ensure_float64_coords(adata)
        assert result.obsm["spatial"].dtype == np.float64
        assert result.obsm["spatial"].shape == (2, 2)

    def test_missing_key_no_error(self):
        adata = MagicMock()
        adata.obsm = {}
        result = pixels_to_microns(adata, microns_per_pixel=0.5)
        assert result.obsm == {}


# ─── Factory tests ────────────────────────────────────────────────────


class TestFactory:
    def test_build_registry_returns_list(self):
        registry = _build_registry()
        assert isinstance(registry, list)
        # All entries are BaseLoader subclasses
        for loader in registry:
            assert isinstance(loader, BaseLoader)

    def test_load_dataset_unknown_platform_raises(self, tmp_path):
        with pytest.raises(ValueError, match="No loader registered"):
            load_dataset(tmp_path, platform="nonexistent_platform")

    def test_load_dataset_no_detection_raises(self, tmp_path):
        # Empty directory, no loader should detect it
        with pytest.raises(ValueError, match="No loader could auto-detect"):
            load_dataset(tmp_path)


# ─── BaseLoader contract tests ────────────────────────────────────────


class TestBaseLoaderContract:
    def test_cannot_instantiate_directly(self):
        with pytest.raises(TypeError):
            BaseLoader()

    def test_inject_metadata(self):
        class DummyLoader(BaseLoader):
            name = "dummy"

            def detect_format(self, path):
                return False

            def load(self, path, **kwargs):
                pass

            def platform_info(self):
                return {}

            def normalize_coords(self, adata, **kwargs):
                return adata

        loader = DummyLoader()
        adata = MagicMock()
        adata.uns = {}
        meta = SpatialMetadata(platform="dummy", resolution_um=1.0, has_he=False)
        loader._inject_metadata(adata, meta)
        assert adata.uns["spatial_metadata"]["platform"] == "dummy"
        assert adata.uns["spatial_metadata"]["coord_unit"] == "um"
