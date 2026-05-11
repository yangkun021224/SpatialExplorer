"""Visium HD loader — 10x Visium HD multi-resolution bin data.

Visium HD produces binned outputs at multiple resolutions (2μm/8μm/16μm).
Default is 8μm for memory/resolution balance.

Data layout:
    <dataset>/
        binned_outputs/
            square_002um/
                filtered_feature_bc_matrix.h5
                spatial/
                    tissue_positions.parquet
                    scalefactors_json.json
            square_008um/
                ...
            square_016um/
                ...
        spatial/
            tissue_hires_image.png  (optional, shared H&E)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import pixels_to_microns

if TYPE_CHECKING:
    import anndata as ad


DEFAULT_BIN_SIZE_UM = 8
SUPPORTED_BIN_SIZES = (2, 8, 16)


class VisiumHDLoader(BaseLoader):
    """Loader for 10x Visium HD spatial transcriptomics data."""

    name = "visium_hd"

    def detect_format(self, path: Path) -> bool:
        """Detect Visium HD: directory with binned_outputs/ subdirectory."""
        try:
            path = Path(path)
            if not path.is_dir():
                return False
            binned = path / "binned_outputs"
            if not binned.is_dir():
                return False
            # Must have at least one square_XXXum subdirectory
            for bin_size in SUPPORTED_BIN_SIZES:
                if (binned / f"square_{bin_size:03d}um").is_dir():
                    return True
            return False
        except Exception:
            return False

    def load(
        self,
        path: Path,
        *,
        bin_size_um: int = DEFAULT_BIN_SIZE_UM,
        **kwargs,
    ) -> "ad.AnnData":
        """Load Visium HD data at a specific bin resolution.

        Args:
            path: Path to dataset root (containing binned_outputs/).
            bin_size_um: Bin size to load (2, 8, or 16). Default 8.
            **kwargs: Ignored.

        Returns:
            AnnData with obsm['spatial'] in microns and spatial_metadata.
        """
        import scanpy as sc

        if bin_size_um not in SUPPORTED_BIN_SIZES:
            raise ValueError(
                f"bin_size_um must be one of {SUPPORTED_BIN_SIZES}, got {bin_size_um}"
            )

        path = Path(path)
        bin_dir = path / "binned_outputs" / f"square_{bin_size_um:03d}um"

        if not bin_dir.is_dir():
            raise FileNotFoundError(
                f"Bin directory not found: {bin_dir}. "
                f"Available: {[p.name for p in (path / 'binned_outputs').iterdir() if p.is_dir()]}"
            )

        matrix_h5 = bin_dir / "filtered_feature_bc_matrix.h5"
        if not matrix_h5.exists():
            raise FileNotFoundError(f"Expression matrix not found: {matrix_h5}")

        adata = sc.read_10x_h5(str(matrix_h5))
        adata.var_names_make_unique()

        # Load coordinates from tissue_positions.parquet
        coords_df = self._load_tissue_positions(bin_dir)
        if coords_df is not None:
            self._merge_coords(adata, coords_df)

        # Normalize coordinates to microns using scalefactors
        microns_per_pixel = self._get_microns_per_pixel(bin_dir)
        if microns_per_pixel is not None and "spatial" in adata.obsm:
            pixels_to_microns(adata, microns_per_pixel)

        # Check for shared H&E image at dataset root
        has_he = self._has_he_image(path)

        # Inject metadata
        self._inject_metadata(adata, SpatialMetadata(
            platform="visium_hd",
            resolution_um=float(bin_size_um),
            has_he=has_he,
            platform_version="visium_hd_v1",
            extra={"bin_size_um": bin_size_um, "dataset_root": str(path)},
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "visium_hd",
            "default_resolution_um": DEFAULT_BIN_SIZE_UM,
            "supports_multi_resolution": True,
            "available_bin_sizes_um": list(SUPPORTED_BIN_SIZES),
            "typical_n_genes": 18000,
            "typical_n_cells_range": (50000, 5000000),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        """Coordinates already normalized by load(). No-op for re-normalization.

        This method is retained for protocol compliance. If coordinates need
        re-scaling, pass microns_per_pixel via kwargs.
        """
        mpp = kwargs.get("microns_per_pixel")
        if mpp is not None and "spatial" in adata.obsm:
            pixels_to_microns(adata, mpp)
        return adata

    # ─── Internal helpers ─────────────────────────────────────────

    @staticmethod
    def _load_tissue_positions(bin_dir: Path):
        """Load tissue_positions.parquet into a DataFrame.

        Returns None if not found or pyarrow is not installed.
        """
        positions_path = bin_dir / "spatial" / "tissue_positions.parquet"
        if not positions_path.exists():
            return None

        try:
            import pandas as pd
            df = pd.read_parquet(positions_path)
            return df
        except ImportError:
            print(
                "  [VisiumHDLoader] pyarrow/pandas required to read "
                "tissue_positions.parquet — coordinates will be missing"
            )
            return None

    @staticmethod
    def _merge_coords(adata, coords_df) -> None:
        """Attach x/y coordinates from tissue_positions.parquet to adata.

        tissue_positions.parquet columns: barcode, in_tissue, array_row,
        array_col, pxl_row_in_fullres, pxl_col_in_fullres
        """
        import numpy as np

        if "barcode" in coords_df.columns:
            coords_df = coords_df.set_index("barcode")

        barcode_to_idx = {bc: i for i, bc in enumerate(adata.obs_names)}
        n_obs = adata.n_obs
        coords = np.full((n_obs, 2), np.nan, dtype=np.float64)

        for bc, row in coords_df.iterrows():
            idx = barcode_to_idx.get(bc)
            if idx is None:
                continue
            x = row.get("pxl_col_in_fullres", row.get("pxl_col", np.nan))
            y = row.get("pxl_row_in_fullres", row.get("pxl_row", np.nan))
            coords[idx] = [float(x), float(y)]

        adata.obsm["spatial"] = coords

        # Attach in_tissue flag if available
        if "in_tissue" in coords_df.columns:
            in_tissue = np.zeros(n_obs, dtype=bool)
            for bc, row in coords_df.iterrows():
                idx = barcode_to_idx.get(bc)
                if idx is not None:
                    in_tissue[idx] = bool(row["in_tissue"])
            adata.obs["in_tissue"] = in_tissue

    @staticmethod
    def _get_microns_per_pixel(bin_dir: Path) -> float | None:
        """Read microns_per_pixel from scalefactors_json.json."""
        sf_path = bin_dir / "spatial" / "scalefactors_json.json"
        if not sf_path.exists():
            return None
        try:
            sf = json.loads(sf_path.read_text(encoding="utf-8"))
            mpp = sf.get("microns_per_pixel")
            if mpp and mpp > 0:
                return float(mpp)
        except Exception:
            pass
        return None

    @staticmethod
    def _has_he_image(dataset_root: Path) -> bool:
        """Check for H&E images at dataset root or shared spatial/ dir."""
        spatial_dir = dataset_root / "spatial"
        if spatial_dir.is_dir():
            for name in ("tissue_hires_image.png", "tissue_lowres_image.png"):
                if (spatial_dir / name).exists():
                    return True
        return False
