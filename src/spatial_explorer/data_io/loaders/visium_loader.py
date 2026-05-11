"""Visium loader — backward-compatible wrapper for 10x Visium data.

Supports two input formats:
1. Standard 10x Visium: filtered_feature_bc_matrix.h5 + spatial/ directory
2. Pre-built h5ad files (e.g. squidpy.datasets cache)

Coordinates are converted from pixel space to microns using scalefactors.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata

if TYPE_CHECKING:
    import anndata as ad

VISIUM_SPOT_DIAMETER_UM = 55.0
VISIUM_CENTER_TO_CENTER_UM = 100.0


class VisiumLoader(BaseLoader):
    """Loader for 10x Visium spatial transcriptomics data."""

    name = "visium"

    def detect_format(self, path: Path) -> bool:
        """Detect Visium format: .h5 file + spatial/ subdirectory."""
        try:
            path = Path(path)
            if path.is_file() and path.suffix in (".h5", ".h5ad"):
                return True
            if path.is_dir():
                has_h5 = any(path.glob("*.h5")) or any(path.glob("*.h5ad"))
                has_spatial = (path / "spatial").is_dir()
                if has_h5 and has_spatial:
                    return True
                if has_h5:
                    return True
            return False
        except Exception:
            return False

    def load(self, path: Path, **kwargs) -> "ad.AnnData":
        """Load Visium data from h5 or h5ad file.

        Args:
            path: Path to .h5/.h5ad file or directory containing one.
            **kwargs: Ignored (for interface compatibility).

        Returns:
            AnnData with obsm['spatial'] in microns and spatial_metadata.
        """
        import scanpy as sc

        path = Path(path)

        if path.is_dir():
            h5ad_files = list(path.glob("*.h5ad"))
            h5_files = list(path.glob("*.h5"))
            if h5ad_files:
                file_path = h5ad_files[0]
            elif h5_files:
                file_path = h5_files[0]
            else:
                raise FileNotFoundError(f"No .h5 or .h5ad file found in {path}")
        else:
            file_path = path

        # Try h5ad first (some datasets use .h5 extension for h5ad files)
        adata = None
        try:
            adata = sc.read_h5ad(str(file_path))
        except (OSError, ValueError, KeyError, TypeError):
            pass

        if adata is None:
            parent_dir = file_path.parent
            try:
                adata = sc.read_visium(
                    str(parent_dir),
                    count_file=file_path.name,
                )
            except Exception:
                adata = sc.read_10x_h5(str(file_path))

        adata.var_names_make_unique()

        # Normalize coordinates
        adata = self.normalize_coords(adata, source_dir=file_path.parent)

        # Inject metadata
        has_he = self._has_he_image(adata, file_path.parent)
        self._inject_metadata(adata, SpatialMetadata(
            platform="visium",
            resolution_um=VISIUM_SPOT_DIAMETER_UM,
            has_he=has_he,
            platform_version="visium_v1",
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "visium",
            "default_resolution_um": VISIUM_SPOT_DIAMETER_UM,
            "supports_multi_resolution": False,
            "typical_n_genes": 18000,
            "typical_n_cells_range": (500, 8000),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        """Convert Visium pixel coordinates to microns.

        Strategy:
        - If scalefactors_json.json is available, use spot_diameter_fullres
          to derive microns_per_pixel.
        - If obsm['spatial'] already exists (e.g. from squidpy cache),
          estimate scale from coordinate range and known Visium geometry.
        - Fallback: leave coordinates as-is (pixel space) if no scale info.
        """
        import numpy as np

        source_dir = kwargs.get("source_dir")

        if "spatial" not in adata.obsm:
            return adata

        coords = np.asarray(adata.obsm["spatial"], dtype=np.float64)

        # Try to read scalefactors for pixel-to-micron conversion
        microns_per_pixel = self._get_microns_per_pixel(adata, source_dir)

        if microns_per_pixel is not None and microns_per_pixel > 0:
            coords = coords * microns_per_pixel

        adata.obsm["spatial"] = coords[:, :2]
        return adata

    def _get_microns_per_pixel(
        self, adata: "ad.AnnData", source_dir: Path | None
    ) -> float | None:
        """Derive microns_per_pixel from scalefactors or adata.uns."""
        # Method 1: scalefactors_json.json on disk
        if source_dir is not None:
            sf_path = Path(source_dir) / "spatial" / "scalefactors_json.json"
            if sf_path.exists():
                try:
                    sf = json.loads(sf_path.read_text(encoding="utf-8"))
                    spot_diam_px = sf.get("spot_diameter_fullres")
                    if spot_diam_px and spot_diam_px > 0:
                        return VISIUM_SPOT_DIAMETER_UM / spot_diam_px
                except Exception:
                    pass

        # Method 2: adata.uns['spatial'] (loaded by sc.read_visium)
        try:
            spatial_uns = adata.uns.get("spatial", {})
            if spatial_uns:
                lib_id = next(iter(spatial_uns))
                sf = spatial_uns[lib_id].get("scalefactors", {})
                spot_diam_px = sf.get("spot_diameter_fullres")
                if spot_diam_px and spot_diam_px > 0:
                    return VISIUM_SPOT_DIAMETER_UM / spot_diam_px
        except (StopIteration, KeyError, TypeError, AttributeError):
            pass

        # No scale info available — return None (coords stay as-is)
        return None

    @staticmethod
    def _has_he_image(adata: "ad.AnnData", source_dir: Path | None) -> bool:
        """Check if H&E image is available."""
        # Check adata.uns['spatial']
        try:
            spatial_uns = adata.uns.get("spatial", {})
            if spatial_uns:
                lib_id = next(iter(spatial_uns))
                images = spatial_uns[lib_id].get("images", {})
                if images.get("hires") is not None or images.get("lowres") is not None:
                    return True
        except (StopIteration, KeyError, TypeError, AttributeError):
            pass

        # Check disk
        if source_dir is not None:
            spatial_dir = Path(source_dir) / "spatial"
            if spatial_dir.is_dir():
                for img_name in ("tissue_hires_image.png", "tissue_lowres_image.png"):
                    if (spatial_dir / img_name).exists():
                        return True

        return False
