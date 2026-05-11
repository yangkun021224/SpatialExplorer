"""CosMx loader — NanoString spatial molecular imaging.

Data layout (NanoString flat files):
    <dataset>/
        <NAME>-Flat_files_and_images/
            <NAME>_exprMat_file.csv       # cells × genes (cell_ID + expression)
            <NAME>_metadata_file.csv     # cell metadata + CenterX/Y_global_px
            <NAME>_fov_positions_file.csv   # per-FOV global offsets (optional)
            <NAME>_tx_file.csv           # per-transcript data (optional, huge)
            CellComposite/
                CellComposite_F001.jpg   # per-FOV composite images
                CellComposite_F002.jpg
                ...

Coordinates are in pixels (NanoString default 0.18 μm/pixel).
exprMat and metadata share (fov, cell_ID) composite keys.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import pixels_to_microns

if TYPE_CHECKING:
    import anndata as ad


COSMX_PIXEL_SIZE_UM = 0.18


class CosMxLoader(BaseLoader):
    """Loader for NanoString CosMx (SMI) spatial transcriptomics data."""

    name = "cosmx"

    def detect_format(self, path: Path) -> bool:
        """Detect CosMx: directory containing *_exprMat_file.csv."""
        try:
            path = Path(path)
            if not path.is_dir():
                return False
            if any(path.glob("*_exprMat_file.csv")):
                return True
            for sub in path.iterdir():
                if sub.is_dir() and any(sub.glob("*_exprMat_file.csv")):
                    return True
            return False
        except Exception:
            return False

    def load(
        self,
        path: Path,
        *,
        pixel_size_um: float = COSMX_PIXEL_SIZE_UM,
        **kwargs,
    ) -> "ad.AnnData":
        """Load CosMx data from CSV files.

        Args:
            path: Path to CosMx dataset directory.
            pixel_size_um: Pixel-to-micron conversion factor. Default 0.18.
            **kwargs: Ignored.

        Returns:
            AnnData with obsm['spatial'] in microns and spatial_metadata.
        """
        import anndata as ad
        import numpy as np
        import pandas as pd
        from scipy import sparse

        path = Path(path)
        flat_dir = self._resolve_flat_dir(path)

        expr_files = list(flat_dir.glob("*_exprMat_file.csv"))
        meta_files = list(flat_dir.glob("*_metadata_file.csv"))
        fov_files = list(flat_dir.glob("*_fov_positions_file.csv"))

        if not expr_files:
            raise FileNotFoundError(f"No *_exprMat_file.csv in {flat_dir}")
        if not meta_files:
            raise FileNotFoundError(f"No *_metadata_file.csv in {flat_dir}")

        expr_df = pd.read_csv(expr_files[0])
        meta_df = pd.read_csv(meta_files[0])

        for key in ("fov", "cell_ID"):
            if key not in expr_df.columns:
                raise ValueError(f"exprMat missing column '{key}'")
            if key not in meta_df.columns:
                raise ValueError(f"metadata missing column '{key}'")

        # Composite cell UID (handles duplicate cell_IDs across FOVs)
        expr_df["_cell_uid"] = (
            expr_df["fov"].astype(str) + "_" + expr_df["cell_ID"].astype(str)
        )
        meta_df["_cell_uid"] = (
            meta_df["fov"].astype(str) + "_" + meta_df["cell_ID"].astype(str)
        )
        meta_aligned = meta_df.set_index("_cell_uid").reindex(expr_df["_cell_uid"])

        gene_cols = [c for c in expr_df.columns if c not in ("fov", "cell_ID", "_cell_uid")]
        X = sparse.csr_matrix(expr_df[gene_cols].to_numpy(dtype=np.float32))

        x_col = "CenterX_global_px"
        y_col = "CenterY_global_px"
        if x_col not in meta_aligned.columns or y_col not in meta_aligned.columns:
            raise ValueError(
                f"metadata missing {x_col}/{y_col} columns"
            )
        coords_px = meta_aligned[[x_col, y_col]].to_numpy(dtype=np.float64)

        obs = meta_aligned.copy()
        obs.index = obs.index.astype(str)
        obs.index.name = None

        adata = ad.AnnData(
            X=X,
            obs=obs,
            var=pd.DataFrame(index=gene_cols),
        )
        adata.obsm["spatial"] = coords_px

        # Convert pixel coordinates to microns
        pixels_to_microns(adata, pixel_size_um)

        # Locate composite images for accessor
        composite_dir = flat_dir / "CellComposite"
        composite_images = []
        if composite_dir.is_dir():
            composite_images = sorted(composite_dir.glob("CellComposite_F*.jpg"))

        fov_positions_path = str(fov_files[0]) if fov_files else None
        has_he = len(composite_images) > 0

        self._inject_metadata(adata, SpatialMetadata(
            platform="cosmx",
            resolution_um=1.0,
            has_he=has_he,
            platform_version="cosmx_smi_v1",
            extra={
                "pixel_size_um": pixel_size_um,
                "n_fovs": int(meta_aligned["fov"].nunique())
                if "fov" in meta_aligned.columns else 0,
                "fov_positions_path": fov_positions_path,
                "composite_image_paths": [str(p) for p in composite_images[:5]],
                "flat_dir": str(flat_dir),
            },
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "cosmx",
            "default_resolution_um": 1.0,
            "supports_multi_resolution": False,
            "typical_n_genes": 1000,
            "typical_n_cells_range": (50000, 500000),
            "has_boundaries": False,
            "pixel_size_um": COSMX_PIXEL_SIZE_UM,
        }

    def normalize_coords(
        self, adata: "ad.AnnData", *, pixel_size_um: float = COSMX_PIXEL_SIZE_UM, **kwargs
    ) -> "ad.AnnData":
        """Re-apply pixel→micron scaling."""
        return pixels_to_microns(adata, pixel_size_um)

    @staticmethod
    def _resolve_flat_dir(path: Path) -> Path:
        """Return the directory containing *_exprMat_file.csv."""
        if any(path.glob("*_exprMat_file.csv")):
            return path
        for sub in path.iterdir():
            if sub.is_dir() and any(sub.glob("*_exprMat_file.csv")):
                return sub
        return path
