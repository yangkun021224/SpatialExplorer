"""Visium HD loading template.

Platform: 10x Visium HD
Input: binned_outputs/square_XXXum/ directory
Output: AnnData with obsm['spatial'] in microns
Default bin: 16μm (memory-safe for 13GB RAM)

Verified against: mouse_brain_ff, mouse_brain_ffpe
"""
import json
import numpy as np
import pandas as pd
import scanpy as sc
from pathlib import Path


SUPPORTED_BINS = (2, 8, 16)
DEFAULT_BIN = 16


def detect(path: Path) -> bool:
    """Check if path contains Visium HD binned outputs."""
    path = Path(path)
    if not path.is_dir():
        return False
    binned = path / "binned_outputs"
    if not binned.is_dir():
        return False
    return any((binned / f"square_{b:03d}um").is_dir() for b in SUPPORTED_BINS)


def load(data_path: Path, bin_size_um: int = DEFAULT_BIN, adata_path: str = None) -> "AnnData":
    """Load Visium HD at specified bin resolution."""
    data_path = Path(data_path)
    bin_dir = data_path / "binned_outputs" / f"square_{bin_size_um:03d}um"

    # Read expression matrix
    matrix_h5 = bin_dir / "filtered_feature_bc_matrix.h5"
    adata = sc.read_10x_h5(str(matrix_h5))
    adata.var_names_make_unique()

    # Read coordinates from parquet
    positions_path = bin_dir / "spatial" / "tissue_positions.parquet"
    if positions_path.exists():
        pos_df = pd.read_parquet(positions_path)
        if "barcode" in pos_df.columns:
            pos_df = pos_df.set_index("barcode")
        aligned = pos_df.reindex(adata.obs_names.astype(str))

        # Coordinates: pxl_col = X, pxl_row = Y
        x_col = "pxl_col_in_fullres" if "pxl_col_in_fullres" in aligned.columns else "pxl_col"
        y_col = "pxl_row_in_fullres" if "pxl_row_in_fullres" in aligned.columns else "pxl_row"
        adata.obsm["spatial"] = np.column_stack([
            aligned[x_col].to_numpy(dtype=np.float64),
            aligned[y_col].to_numpy(dtype=np.float64),
        ])

        if "in_tissue" in aligned.columns:
            adata.obs["in_tissue"] = aligned["in_tissue"].fillna(False).astype(bool).values

    # Convert pixels to microns using scalefactors
    sf_path = bin_dir / "spatial" / "scalefactors_json.json"
    if sf_path.exists():
        sf = json.loads(sf_path.read_text(encoding="utf-8"))
        mpp = sf.get("microns_per_pixel", 0.2737)
        if "spatial" in adata.obsm:
            adata.obsm["spatial"] = adata.obsm["spatial"] * mpp

    # Inject metadata
    adata.uns["spatial_metadata"] = {
        "platform": "visium_hd",
        "resolution_um": float(bin_size_um),
        "has_he": (data_path / "spatial" / "tissue_hires_image.png").exists(),
        "coord_unit": "um",
        "platform_version": "visium_hd_v1",
    }

    if adata_path:
        adata.write_h5ad(adata_path)

    return adata


def validate(adata) -> list:
    """Validate loaded Visium HD adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("MISSING_SPATIAL")
    elif np.isnan(adata.obsm["spatial"]).any():
        n_nan = np.isnan(adata.obsm["spatial"]).any(axis=1).sum()
        issues.append(f"NAN_COORDS: {n_nan} bins have NaN coordinates")
    if hasattr(adata.X, "nnz") and adata.X.nnz == 0:
        issues.append("EMPTY_MATRIX")
    return issues
