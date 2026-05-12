"""Xenium loading template.

Platform: 10x Xenium (single-cell, targeted panel)
Input: cell_feature_matrix.h5 + cells.parquet
Output: AnnData with obsm['spatial'] in microns (already native unit)
Note: 280-gene panel — DO NOT do HVG selection

Verified against: breast_cancer_idc (574,852 cells × 280 genes)
"""
import numpy as np
import pandas as pd
import scanpy as sc
from pathlib import Path


SUBSAMPLE_DEFAULT = 200_000


def detect(path: Path) -> bool:
    """Check for Xenium: cell_feature_matrix.h5 AND cells.parquet."""
    path = Path(path)
    if not path.is_dir():
        return False
    return (path / "cell_feature_matrix.h5").exists() and (path / "cells.parquet").exists()


def load(data_path: Path, subsample_n: int = SUBSAMPLE_DEFAULT, adata_path: str = None) -> "AnnData":
    """Load Xenium data. Coordinates are already in microns."""
    data_path = Path(data_path)

    # Expression matrix (10x format)
    adata = sc.read_10x_h5(str(data_path / "cell_feature_matrix.h5"))
    adata.var_names_make_unique()

    # Cell coordinates from parquet (already in microns!)
    cells_df = pd.read_parquet(data_path / "cells.parquet")

    # Find cell_id column
    id_col = next((c for c in ("cell_id", "Cell_ID", "barcode") if c in cells_df.columns), None)

    if id_col:
        cells_df[id_col] = cells_df[id_col].astype(str)
        cells_df = cells_df.set_index(id_col)
        aligned = cells_df.reindex(adata.obs_names.astype(str))
    else:
        # Align by row order
        aligned = cells_df.iloc[:adata.n_obs].reset_index(drop=True)
        aligned.index = adata.obs_names

    # Coordinates (already microns — no conversion needed)
    x_col = "x_centroid" if "x_centroid" in aligned.columns else "x"
    y_col = "y_centroid" if "y_centroid" in aligned.columns else "y"
    adata.obsm["spatial"] = np.column_stack([
        aligned[x_col].to_numpy(dtype=np.float64),
        aligned[y_col].to_numpy(dtype=np.float64),
    ])

    # Attach numeric metadata columns (preserve dtypes for h5ad serialization)
    for col in aligned.columns:
        if col in (x_col, y_col):
            continue
        series = aligned[col]
        if pd.api.types.is_numeric_dtype(series):
            adata.obs[col] = series.values

    # Subsample if too large
    if subsample_n and adata.n_obs > subsample_n:
        rng = np.random.default_rng(42)
        idx = np.sort(rng.choice(adata.n_obs, subsample_n, replace=False))
        adata = adata[idx].copy()
        print(f"  [Xenium] Subsampled {subsample_n}/{cells_df.shape[0]} cells")

    # Metadata
    adata.uns["spatial_metadata"] = {
        "platform": "xenium",
        "resolution_um": 1.0,
        "has_he": (data_path / "he_image.ome.tif").exists(),
        "coord_unit": "um",
        "platform_version": "xenium_v1",
    }

    if adata_path:
        adata.write_h5ad(adata_path)

    return adata


def validate(adata) -> list:
    """Validate loaded Xenium adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("MISSING_SPATIAL")
    elif np.isnan(adata.obsm["spatial"]).any():
        n_nan = np.isnan(adata.obsm["spatial"]).any(axis=1).sum()
        issues.append(f"NAN_COORDS: {n_nan}/{adata.n_obs} cells have NaN coordinates")
    if adata.n_vars > 500:
        issues.append(f"UNEXPECTED_GENE_COUNT: {adata.n_vars} genes (Xenium typically has 280-300)")
    if hasattr(adata.X, "nnz") and adata.X.nnz == 0:
        issues.append("EMPTY_MATRIX")
    return issues
