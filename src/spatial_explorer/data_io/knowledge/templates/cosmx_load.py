"""CosMx loading template (NanoString flat files).

Platform: NanoString CosMx SMI
Input: 4 CSVs in *-Flat_files_and_images/ subdirectory
Output: AnnData with obsm['spatial'] in microns
Note: 980-gene panel — DO NOT do HVG selection
Note: Coordinates are in pixels, convert with 0.18 μm/pixel

Verified against: nsclc_lung5_rep1 (100,292 cells × 980 genes, 32 FOVs)
"""
import numpy as np
import pandas as pd
import anndata as ad
from pathlib import Path
from scipy import sparse


PIXEL_SIZE_UM = 0.18  # NanoString CosMx specification


def detect(path: Path) -> bool:
    """Check for CosMx: *_exprMat_file.csv in path or subdirectory."""
    path = Path(path)
    if not path.is_dir():
        return False
    if any(path.glob("*_exprMat_file.csv")):
        return True
    for sub in path.iterdir():
        if sub.is_dir() and any(sub.glob("*_exprMat_file.csv")):
            return True
    return False


def load(data_path: Path, pixel_size_um: float = PIXEL_SIZE_UM, adata_path: str = None) -> "AnnData":
    """Load CosMx from flat CSV files."""
    data_path = Path(data_path)
    flat_dir = _find_flat_dir(data_path)

    # Read expression and metadata
    expr_file = next(flat_dir.glob("*_exprMat_file.csv"))
    meta_file = next(flat_dir.glob("*_metadata_file.csv"))

    expr_df = pd.read_csv(expr_file)
    meta_df = pd.read_csv(meta_file)

    # Create unique cell ID (fov + cell_ID composite key)
    expr_df["_uid"] = expr_df["fov"].astype(str) + "_" + expr_df["cell_ID"].astype(str)
    meta_df["_uid"] = meta_df["fov"].astype(str) + "_" + meta_df["cell_ID"].astype(str)

    # Align metadata to expression order
    meta_df = meta_df.set_index("_uid")
    meta_aligned = meta_df.reindex(expr_df["_uid"])

    # Expression matrix (exclude fov, cell_ID, _uid)
    gene_cols = [c for c in expr_df.columns if c not in ("fov", "cell_ID", "_uid")]
    X = sparse.csr_matrix(expr_df[gene_cols].to_numpy(dtype=np.float32))

    # Coordinates (pixels → microns)
    coords_px = meta_aligned[["CenterX_global_px", "CenterY_global_px"]].to_numpy(dtype=np.float64)
    coords_um = coords_px * pixel_size_um

    # Build obs (only numeric/categorical columns to avoid h5ad serialization issues)
    obs = pd.DataFrame(index=expr_df["_uid"].values.astype(str))
    for col in ("fov", "cell_ID", "Area", "AspectRatio"):
        if col in meta_aligned.columns:
            obs[col] = meta_aligned[col].values

    adata = ad.AnnData(X=X, obs=obs, var=pd.DataFrame(index=gene_cols))
    adata.obsm["spatial"] = coords_um

    # Metadata
    composite_dir = flat_dir / "CellComposite"
    has_images = composite_dir.is_dir() and any(composite_dir.glob("*.jpg"))

    adata.uns["spatial_metadata"] = {
        "platform": "cosmx",
        "resolution_um": 1.0,
        "has_he": has_images,
        "coord_unit": "um",
        "platform_version": "cosmx_smi_v1",
    }

    if adata_path:
        adata.write_h5ad(adata_path)

    return adata


def _find_flat_dir(path: Path) -> Path:
    """Find the directory containing *_exprMat_file.csv."""
    if any(path.glob("*_exprMat_file.csv")):
        return path
    for sub in path.iterdir():
        if sub.is_dir() and any(sub.glob("*_exprMat_file.csv")):
            return sub
    raise FileNotFoundError(f"No CosMx flat files found at {path}")


def validate(adata) -> list:
    """Validate loaded CosMx adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("MISSING_SPATIAL")
    elif np.isnan(adata.obsm["spatial"]).any():
        n_nan = np.isnan(adata.obsm["spatial"]).any(axis=1).sum()
        issues.append(f"NAN_COORDS: {n_nan}/{adata.n_obs} cells have NaN")
    if adata.n_vars > 1500:
        issues.append(f"UNEXPECTED_GENE_COUNT: {adata.n_vars} (CosMx typically ~1000)")
    if hasattr(adata.X, "nnz") and adata.X.nnz == 0:
        issues.append("EMPTY_MATRIX")
    return issues
