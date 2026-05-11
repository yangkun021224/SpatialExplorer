"""Xenium loader — 10x Xenium single-cell spatial data.

Data layout:
    <dataset>/
        cell_feature_matrix.h5     # 10x-format expression matrix (targeted panel)
        cells.parquet              # cell metadata + centroid coordinates (microns)
        cell_boundaries.parquet    # cell polygon vertices
        nucleus_boundaries.parquet # nucleus polygon vertices
        transcripts.parquet        # per-molecule transcript data (optional, large)
        gene_panel.json            # targeted gene panel (~300 genes)
        he_image.ome.tif           # H&E pyramid image (OME-TIFF, may be very large)
        morphology_mip.ome.tif     # DAPI MIP pyramid image

Coordinates in cells.parquet are already in microns (native Xenium unit).
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import ensure_float64_coords

if TYPE_CHECKING:
    import anndata as ad


XENIUM_EFFECTIVE_RESOLUTION_UM = 1.0  # Single-cell resolution


class XeniumLoader(BaseLoader):
    """Loader for 10x Xenium single-cell spatial transcriptomics data."""

    name = "xenium"

    def detect_format(self, path: Path) -> bool:
        """Detect Xenium: cell_feature_matrix.h5 AND cells.parquet both exist."""
        try:
            path = Path(path)
            if not path.is_dir():
                return False
            has_matrix = (path / "cell_feature_matrix.h5").exists()
            has_cells = (path / "cells.parquet").exists()
            return has_matrix and has_cells
        except Exception:
            return False

    def load(self, path: Path, **kwargs) -> "ad.AnnData":
        """Load Xenium data from cell_feature_matrix.h5 + cells.parquet.

        Args:
            path: Path to Xenium dataset directory.
            **kwargs: Ignored.

        Returns:
            AnnData with obsm['spatial'] in microns and spatial_metadata.
        """
        import scanpy as sc

        path = Path(path)
        matrix_h5 = path / "cell_feature_matrix.h5"
        cells_parquet = path / "cells.parquet"

        if not matrix_h5.exists():
            raise FileNotFoundError(f"cell_feature_matrix.h5 not found at {path}")
        if not cells_parquet.exists():
            raise FileNotFoundError(f"cells.parquet not found at {path}")

        # Load expression matrix
        adata = sc.read_10x_h5(str(matrix_h5))
        adata.var_names_make_unique()

        # Load cell metadata and coordinates
        cells_df = self._load_cells(cells_parquet)
        if cells_df is not None:
            self._merge_cells(adata, cells_df)

        # Coordinates are already in microns — ensure float64 shape
        ensure_float64_coords(adata)

        # Store reference paths for downstream tools
        extra = {"dataset_root": str(path)}
        for extra_name, filename in [
            ("cell_boundaries_path", "cell_boundaries.parquet"),
            ("nucleus_boundaries_path", "nucleus_boundaries.parquet"),
            ("he_image_path", "he_image.ome.tif"),
            ("morphology_mip_path", "morphology_mip.ome.tif"),
            ("gene_panel_path", "gene_panel.json"),
        ]:
            f = path / filename
            if f.exists():
                extra[extra_name] = str(f)

        has_he = (path / "he_image.ome.tif").exists()

        self._inject_metadata(adata, SpatialMetadata(
            platform="xenium",
            resolution_um=XENIUM_EFFECTIVE_RESOLUTION_UM,
            has_he=has_he,
            platform_version="xenium_v1",
            extra=extra,
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "xenium",
            "default_resolution_um": XENIUM_EFFECTIVE_RESOLUTION_UM,
            "supports_multi_resolution": False,
            "typical_n_genes": 300,
            "typical_n_cells_range": (50000, 500000),
            "has_boundaries": True,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        """Xenium coordinates are already in microns — just ensure float64."""
        return ensure_float64_coords(adata)

    # ─── Internal helpers ─────────────────────────────────────────

    @staticmethod
    def _load_cells(cells_parquet: Path):
        """Load cells.parquet into a DataFrame."""
        try:
            import pandas as pd
            return pd.read_parquet(cells_parquet)
        except ImportError:
            print(
                "  [XeniumLoader] pyarrow/pandas required to read cells.parquet — "
                "cell coordinates will be missing"
            )
            return None

    @staticmethod
    def _merge_cells(adata, cells_df) -> None:
        """Merge cells.parquet columns into adata.obs and obsm['spatial'].

        cells.parquet columns (Xenium v1/v2):
            cell_id, x_centroid, y_centroid, transcript_counts,
            control_probe_counts, cell_area, nucleus_area, ...
        """
        import numpy as np

        # Find the cell id column (varies between Xenium versions)
        id_col = None
        for cand in ("cell_id", "Cell_ID", "barcode"):
            if cand in cells_df.columns:
                id_col = cand
                break

        if id_col is None:
            # No matching id column; just align by row order if lengths match
            if len(cells_df) == adata.n_obs:
                x = cells_df.get("x_centroid", cells_df.get("x"))
                y = cells_df.get("y_centroid", cells_df.get("y"))
                if x is not None and y is not None:
                    adata.obsm["spatial"] = np.column_stack([
                        np.asarray(x, dtype=np.float64),
                        np.asarray(y, dtype=np.float64),
                    ])
                # Attach other columns as obs metadata
                for col in cells_df.columns:
                    if col not in ("x_centroid", "y_centroid", "x", "y"):
                        adata.obs[col] = cells_df[col].values
            return

        # Build lookup from cell_id → row index in adata
        cells_df = cells_df.copy()
        cells_df[id_col] = cells_df[id_col].astype(str)
        adata_ids = [str(x) for x in adata.obs_names]
        id_to_idx = {cid: i for i, cid in enumerate(adata_ids)}

        n_obs = adata.n_obs
        coords = np.full((n_obs, 2), np.nan, dtype=np.float64)

        x_col = "x_centroid" if "x_centroid" in cells_df.columns else "x"
        y_col = "y_centroid" if "y_centroid" in cells_df.columns else "y"

        meta_cols = [c for c in cells_df.columns if c not in (id_col, x_col, y_col)]
        meta_arrays = {c: np.full(n_obs, np.nan, dtype=object) for c in meta_cols}

        for _, row in cells_df.iterrows():
            idx = id_to_idx.get(row[id_col])
            if idx is None:
                continue
            coords[idx] = [float(row[x_col]), float(row[y_col])]
            for c in meta_cols:
                meta_arrays[c][idx] = row[c]

        adata.obsm["spatial"] = coords
        for c in meta_cols:
            adata.obs[c] = meta_arrays[c]
