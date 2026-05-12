"""Stereo-seq loading template (MOSTA h5ad).

Platform: Stereo-seq (BGI)
Input: Pre-built .h5ad file
Output: AnnData with obsm['spatial'] (coordinates as-is, already scaled)
Note: 155k cells × 28k genes — NO subsample needed
Note: Coordinates are in scaled units (not raw 0.5μm DNB), use directly

Verified against: E16.5_E1S3.MOSTA.h5ad (155,741 cells × 28,579 genes)
  - obsm['spatial'] exists, range X=[-529,-183], Y=[105,673]
  - obs has 'annotation' column (23 organ/tissue categories = ground truth)
  - obs has ~450 Regulon columns + 32 Module columns (SCENIC results)
"""
import numpy as np
import anndata as ad
from pathlib import Path


def detect(path: Path) -> bool:
    """Check for Stereo-seq: h5ad with MOSTA/stereo keyword or large size."""
    path = Path(path)
    if path.is_file() and path.suffix == ".h5ad":
        return _is_stereoseq(path)
    if path.is_dir():
        for f in path.glob("*.h5ad"):
            if _is_stereoseq(f):
                return True
    return False


def _is_stereoseq(h5ad_path: Path) -> bool:
    name = h5ad_path.name.lower()
    return any(kw in name for kw in ("mosta", "stereo", "bgi"))


def load(data_path: Path, adata_path: str = None) -> "AnnData":
    """Load Stereo-seq h5ad. No subsample needed for 155k cells."""
    data_path = Path(data_path)

    if data_path.is_dir():
        h5ad_file = next(data_path.glob("*.h5ad"))
    else:
        h5ad_file = data_path

    # Load with backed mode then convert to memory
    # (5.3GB file but only 155k cells — the size is from ~500 obs columns)
    adata = ad.read_h5ad(str(h5ad_file), backed="r")
    adata = adata.to_memory()
    adata.var_names_make_unique()

    # Verify spatial coordinates exist
    if "spatial" not in adata.obsm:
        # Fallback: check obs for x/y columns
        if "x" in adata.obs.columns and "y" in adata.obs.columns:
            adata.obsm["spatial"] = np.column_stack([
                adata.obs["x"].to_numpy(dtype=np.float64),
                adata.obs["y"].to_numpy(dtype=np.float64),
            ])

    # Coordinates are already in scaled spatial units — use directly
    # (NOT raw 0.5μm DNB coords; this h5ad has been pre-processed)
    if "spatial" in adata.obsm:
        adata.obsm["spatial"] = adata.obsm["spatial"].astype(np.float64)

    # Metadata
    adata.uns["spatial_metadata"] = {
        "platform": "stereo_seq",
        "resolution_um": 25.0,  # approximate: ~26μm per coordinate unit
        "has_he": False,
        "coord_unit": "um",  # treated as spatial units (approximate μm)
        "platform_version": "stereo_seq_mosta",
    }

    if adata_path:
        adata.write_h5ad(adata_path)

    return adata


def validate(adata) -> list:
    """Validate loaded Stereo-seq adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("MISSING_SPATIAL")
    elif np.isnan(adata.obsm["spatial"]).any():
        issues.append("NAN_COORDS")
    if hasattr(adata.X, "nnz") and adata.X.nnz == 0:
        issues.append("EMPTY_MATRIX")
    if "annotation" not in adata.obs.columns:
        issues.append("MISSING_ANNOTATION: expected 'annotation' column for ground truth")
    return issues
