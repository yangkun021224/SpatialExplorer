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


# ─── Per-loader detect_format tests ──────────────────────────────────


class TestVisiumLoaderDetect:
    def test_dir_with_h5_and_spatial(self, tmp_path):
        from spatial_explorer.data_io.loaders.visium_loader import VisiumLoader
        (tmp_path / "matrix.h5").touch()
        (tmp_path / "spatial").mkdir()
        assert VisiumLoader().detect_format(tmp_path) is True

    def test_h5ad_file_directly(self, tmp_path):
        from spatial_explorer.data_io.loaders.visium_loader import VisiumLoader
        f = tmp_path / "data.h5ad"
        f.touch()
        assert VisiumLoader().detect_format(f) is True

    def test_empty_dir_false(self, tmp_path):
        from spatial_explorer.data_io.loaders.visium_loader import VisiumLoader
        assert VisiumLoader().detect_format(tmp_path) is False


class TestVisiumHDLoaderDetect:
    def test_binned_outputs_present(self, tmp_path):
        from spatial_explorer.data_io.loaders.visium_hd_loader import VisiumHDLoader
        (tmp_path / "binned_outputs" / "square_008um").mkdir(parents=True)
        assert VisiumHDLoader().detect_format(tmp_path) is True

    def test_no_binned_outputs(self, tmp_path):
        from spatial_explorer.data_io.loaders.visium_hd_loader import VisiumHDLoader
        (tmp_path / "spatial").mkdir()
        assert VisiumHDLoader().detect_format(tmp_path) is False

    def test_wrong_bin_name(self, tmp_path):
        from spatial_explorer.data_io.loaders.visium_hd_loader import VisiumHDLoader
        (tmp_path / "binned_outputs" / "square_050um").mkdir(parents=True)
        assert VisiumHDLoader().detect_format(tmp_path) is False


class TestXeniumLoaderDetect:
    def test_both_files_present(self, tmp_path):
        from spatial_explorer.data_io.loaders.xenium_loader import XeniumLoader
        (tmp_path / "cell_feature_matrix.h5").touch()
        (tmp_path / "cells.parquet").touch()
        assert XeniumLoader().detect_format(tmp_path) is True

    def test_missing_cells_parquet(self, tmp_path):
        from spatial_explorer.data_io.loaders.xenium_loader import XeniumLoader
        (tmp_path / "cell_feature_matrix.h5").touch()
        assert XeniumLoader().detect_format(tmp_path) is False

    def test_missing_matrix(self, tmp_path):
        from spatial_explorer.data_io.loaders.xenium_loader import XeniumLoader
        (tmp_path / "cells.parquet").touch()
        assert XeniumLoader().detect_format(tmp_path) is False


class TestMERFISHLoaderDetect:
    def test_csv_with_centroid_columns(self, tmp_path):
        from spatial_explorer.data_io.loaders.merfish_loader import MERFISHLoader
        csv = tmp_path / "cells.csv"
        csv.write_text(
            "Cell_ID,Centroid_X,Centroid_Y,Cell_class,GeneA\n"
            "c1,100.0,200.0,Astrocyte,5\n",
            encoding="utf-8",
        )
        assert MERFISHLoader().detect_format(tmp_path) is True

    def test_csv_without_centroids(self, tmp_path):
        from spatial_explorer.data_io.loaders.merfish_loader import MERFISHLoader
        csv = tmp_path / "data.csv"
        csv.write_text("Cell_ID,X,Y,Gene\nc1,1,2,3\n", encoding="utf-8")
        assert MERFISHLoader().detect_format(tmp_path) is False

    def test_empty_dir(self, tmp_path):
        from spatial_explorer.data_io.loaders.merfish_loader import MERFISHLoader
        assert MERFISHLoader().detect_format(tmp_path) is False


class TestSlideSeqLoaderDetect:
    def test_expression_gz_present(self, tmp_path):
        from spatial_explorer.data_io.loaders.slide_seq_loader import SlideSeqLoader
        (tmp_path / "Puck_200115_08.digital_expression.txt.gz").touch()
        assert SlideSeqLoader().detect_format(tmp_path) is True

    def test_no_gz_file(self, tmp_path):
        from spatial_explorer.data_io.loaders.slide_seq_loader import SlideSeqLoader
        (tmp_path / "expression.csv").touch()
        assert SlideSeqLoader().detect_format(tmp_path) is False


class TestStereoSeqLoaderDetect:
    def test_mosta_h5ad(self, tmp_path):
        from spatial_explorer.data_io.loaders.stereo_seq_loader import StereoSeqLoader
        (tmp_path / "E16.5_E1S3.MOSTA.h5ad").touch()
        assert StereoSeqLoader().detect_format(tmp_path) is True

    def test_small_h5ad_no_keyword(self, tmp_path):
        from spatial_explorer.data_io.loaders.stereo_seq_loader import StereoSeqLoader
        f = tmp_path / "small.h5ad"
        f.write_bytes(b"x" * 100)  # tiny file, no keyword
        assert StereoSeqLoader().detect_format(tmp_path) is False

    def test_non_h5ad_file(self, tmp_path):
        from spatial_explorer.data_io.loaders.stereo_seq_loader import StereoSeqLoader
        (tmp_path / "data.csv").touch()
        assert StereoSeqLoader().detect_format(tmp_path) is False


class TestCosMxLoaderDetect:
    def test_flat_dir_with_exprmat(self, tmp_path):
        from spatial_explorer.data_io.loaders.cosmx_loader import CosMxLoader
        sub = tmp_path / "Lung5_Rep1-Flat_files_and_images"
        sub.mkdir()
        (sub / "Lung5_Rep1_exprMat_file.csv").touch()
        assert CosMxLoader().detect_format(tmp_path) is True

    def test_direct_exprmat(self, tmp_path):
        from spatial_explorer.data_io.loaders.cosmx_loader import CosMxLoader
        (tmp_path / "Sample_exprMat_file.csv").touch()
        assert CosMxLoader().detect_format(tmp_path) is True

    def test_no_exprmat(self, tmp_path):
        from spatial_explorer.data_io.loaders.cosmx_loader import CosMxLoader
        (tmp_path / "metadata.csv").touch()
        assert CosMxLoader().detect_format(tmp_path) is False


class TestBenchmarkSTTabularLoaderDetect:
    def test_her2st_root(self, tmp_path):
        from spatial_explorer.data_io.loaders.benchmarkst_tabular_loader import (
            BenchmarkSTHer2STLoader,
        )

        (tmp_path / "ST-cnts").mkdir()
        (tmp_path / "ST-spotfiles").mkdir()
        (tmp_path / "ST-pat" / "lbl").mkdir(parents=True)
        assert BenchmarkSTHer2STLoader().detect_format(tmp_path) is True

    def test_her2st_missing_label_dir(self, tmp_path):
        from spatial_explorer.data_io.loaders.benchmarkst_tabular_loader import (
            BenchmarkSTHer2STLoader,
        )

        (tmp_path / "ST-cnts").mkdir()
        (tmp_path / "ST-spotfiles").mkdir()
        assert BenchmarkSTHer2STLoader().detect_format(tmp_path) is False

    def test_mhypo_xlsx_pair(self, tmp_path):
        from spatial_explorer.data_io.loaders.benchmarkst_tabular_loader import (
            BenchmarkSTMerfishHypothalamusLoader,
        )

        (tmp_path / "MERFISH_Animal1_cnts.xlsx").touch()
        (tmp_path / "MERFISH_Animal1_info.xlsx").touch()
        assert BenchmarkSTMerfishHypothalamusLoader().detect_format(tmp_path) is True

    def test_mpfc_xlsx_pair(self, tmp_path):
        from spatial_explorer.data_io.loaders.benchmarkst_tabular_loader import (
            BenchmarkSTStarMapMPFCLoader,
        )

        (tmp_path / "starmap_mpfc_starmap_cnts.xlsx").touch()
        (tmp_path / "starmap_mpfc_starmap_info.xlsx").touch()
        assert BenchmarkSTStarMapMPFCLoader().detect_format(tmp_path) is True


# ─── Platform info contract tests ────────────────────────────────────


class TestPlatformInfoContract:
    """Verify all loaders return platform_info with required keys."""

    REQUIRED_KEYS = {"platform", "default_resolution_um", "supports_multi_resolution",
                     "typical_n_genes", "typical_n_cells_range"}

    def test_all_loaders_have_required_keys(self):
        registry = _build_registry()
        for loader in registry:
            info = loader.platform_info()
            missing = self.REQUIRED_KEYS - set(info.keys())
            assert not missing, (
                f"{loader.name} platform_info missing keys: {missing}"
            )


# ─── Factory registry priority tests ─────────────────────────────────


class TestFactoryPriority:
    """Verify auto-detection priority ordering."""

    def test_registry_order(self):
        registry = _build_registry()
        names = [l.name for l in registry]
        # Xenium must come before Visium (both have .h5 files)
        assert names.index("xenium") < names.index("visium")
        # Visium HD must come before Visium (both have spatial/ dirs)
        assert names.index("visium_hd") < names.index("visium")
        # STARmap h5ad files must come before generic Visium h5ad fallback
        assert names.index("starmap") < names.index("visium")
        # Visium is always last (most generic fallback)
        assert names[-1] == "visium"

    def test_all_loaders_present(self):
        registry = _build_registry()
        names = {l.name for l in registry}
        expected = {"visium", "visium_hd", "xenium", "merfish",
                    "slide_seq", "stereo_seq", "cosmx",
                    "starmap",
                    "benchmarkst_her2st", "benchmarkst_mhypo",
                    "benchmarkst_mpfc"}
        assert names == expected

    def test_xenium_detected_over_visium(self, tmp_path):
        """Xenium dir has .h5 file — should NOT be detected as Visium."""
        from spatial_explorer.data_io.loaders.xenium_loader import XeniumLoader
        from spatial_explorer.data_io.loaders.visium_loader import VisiumLoader
        (tmp_path / "cell_feature_matrix.h5").touch()
        (tmp_path / "cells.parquet").touch()
        assert XeniumLoader().detect_format(tmp_path) is True
        # Visium would also detect .h5 — but Xenium is checked first in registry


# ─── SpatialMetadata contract validation ─────────────────────────────


class TestSpatialMetadataContract:
    """Verify SpatialMetadata fields are valid for all platforms."""

    VALID_PLATFORMS = {"visium", "visium_hd", "xenium", "merfish",
                      "slide_seq", "stereo_seq", "cosmx",
                      "starmap",
                      "benchmarkst_her2st", "benchmarkst_mhypo",
                      "benchmarkst_mpfc"}

    def test_all_platforms_covered(self):
        registry = _build_registry()
        for loader in registry:
            info = loader.platform_info()
            assert info["platform"] in self.VALID_PLATFORMS

    def test_resolution_positive(self):
        registry = _build_registry()
        for loader in registry:
            info = loader.platform_info()
            assert info["default_resolution_um"] > 0, (
                f"{loader.name} has non-positive resolution"
            )
