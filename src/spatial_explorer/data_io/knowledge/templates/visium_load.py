"""Visium standard loading template.

Platform: 10x Visium
Input: .h5/.h5ad file + spatial/ directory
Output: AnnData with obsm['spatial'] in microns

Verified against: dlpfc_151673, breast_cancer, mouse_brain
"""
import json
import numpy as np
import scanpy as sc
from pathlib import Path
from scipy import sparse


def detect(path: Path) -> bool:
    """Check if path contains Visium data."""
    path = Path(path)
    if path.is_file() and path.suffix in (".h5", ".h5ad"):
        return True
    if path.is_dir():
        has_h5 = any(path.glob("*.h5")) or any(path.glob("*.h5ad"))
        has_spatial = (path / "spatial").is_dir()
        return has_h5 and has_spatial
    return False


def load(data_path: Path, adata_path: str = None) -> "AnnData":
    """Load Visium data and normalize coordinates to microns."""
    data_path = Path(data_path)

    if data_path.is_dir():
        h5ad_files = list(data_path.glob("*.h5ad"))
        h5_files = list(data_path.glob("*.h5"))
        file_path = h5ad_files[0] if h5ad_files else h5_files[0]
    else:
        file_path = data_path

    # Try h5ad first (DLPFC .h5 is actually h5ad format)
    adata = None
    try:
        adata = sc.read_h5ad(str(file_path))
    except (OSError, ValueError, KeyError, TypeError):
        pass

    if adata is None:
        try:
            adata = sc.read_visium(str(file_path.parent), count_file=file_path.name)
        except Exception:
            adata = sc.read_10x_h5(str(file_path))

    adata.var_names_make_unique()

    # Normalize coordinates to microns
    if "spatial" in adata.obsm:
        sf_path = file_path.parent / "spatial" / "scalefactors_json.json"
        if sf_path.exists():
            sf = json.loads(sf_path.read_text(encoding="utf-8"))
            spot_diam_px = sf.get("spot_diameter_fullres", 0)
            if spot_diam_px > 0:
                microns_per_pixel = 55.0 / spot_diam_px
                adata.obsm["spatial"] = adata.obsm["spatial"].astype(np.float64) * microns_per_pixel

    # Inject spatial_metadata
    adata.uns["spatial_metadata"] = {
        "platform": "visium",
        "resolution_um": 55.0,
        "has_he": _has_he(adata, file_path.parent),
        "coord_unit": "um",
        "platform_version": "visium_v1",
    }

    if adata_path:
        adata.write_h5ad(adata_path)

    return adata


def validate(adata) -> list:
    """Validate loaded Visium adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("MISSING_SPATIAL: obsm['spatial'] not found")
    elif np.isnan(adata.obsm["spatial"]).any():
        issues.append("NAN_COORDS: spatial coordinates contain NaN")
    if hasattr(adata.X, "nnz") and adata.X.nnz == 0:
        issues.append("EMPTY_MATRIX: X has zero non-zero entries")
    return issues


def _has_he(adata, source_dir: Path) -> bool:
    try:
        spatial = adata.uns.get("spatial", {})
        if spatial:
            lib_id = next(iter(spatial))
            images = spatial[lib_id].get("images", {})
            if images.get("hires") is not None or images.get("lowres") is not None:
                return True
    except Exception:
        pass
    spatial_dir = source_dir / "spatial"
    if spatial_dir.is_dir():
        for name in ("tissue_hires_image.png", "tissue_lowres_image.png"):
            if (spatial_dir / name).exists():
                return True
    return False
