"""STARmap h5ad loader.

STARmap benchmark packages in this project are already distributed as h5ad
files. This loader keeps the same direct-read behavior while attaching the
standard spatial_metadata contract used by DataScout, PlatformContext, and
tool matching.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import ensure_float64_coords

if TYPE_CHECKING:
    import anndata as ad


STARMAP_EFFECTIVE_RESOLUTION_UM = 1.0


def _infer_normalization_state(x) -> str:
    """Infer a coarse expression state for metadata only."""
    import numpy as np
    from scipy import sparse

    values = x.data if sparse.issparse(x) else np.asarray(x).ravel()
    if values.size == 0:
        return "unknown"
    if values.size > 200_000:
        values = values[:200_000]

    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return "unknown"
    if np.nanmin(finite) < 0:
        return "transformed_or_scaled"
    if np.allclose(finite, np.rint(finite), atol=1e-6, rtol=0):
        return "raw_counts"
    return "preprocessed_float"


def _default_ground_truth_col(adata: "ad.AnnData") -> str:
    for col in ("original_clusters", "label", "ground_truth", "gt"):
        if col in adata.obs.columns:
            return col
    return ""


class StarmapLoader(BaseLoader):
    """Loader for STARmap h5ad datasets."""

    name = "starmap"

    def detect_format(self, path: Path) -> bool:
        """Conservatively detect obvious STARmap h5ad files/directories."""
        try:
            path = Path(path)
            if path.is_file():
                return path.suffix.lower() == ".h5ad" and self._looks_starmap(path)
            if path.is_dir():
                return any(self._looks_starmap(p) for p in path.glob("*.h5ad"))
            return False
        except Exception:
            return False

    def load(self, path: Path, **kwargs) -> "ad.AnnData":
        """Load a STARmap h5ad file and inject spatial metadata."""
        import numpy as np
        import scanpy as sc

        path = Path(path)
        if path.is_dir():
            h5ad_files = sorted(path.glob("*.h5ad"))
            if not h5ad_files:
                raise FileNotFoundError(f"No .h5ad file found in {path}")
            h5ad_file = h5ad_files[0]
        else:
            h5ad_file = path

        adata = sc.read_h5ad(str(h5ad_file))
        adata.var_names_make_unique()

        if "spatial" not in adata.obsm:
            for x_col, y_col in (("X", "Y"), ("x", "y")):
                if x_col in adata.obs.columns and y_col in adata.obs.columns:
                    adata.obsm["spatial"] = np.column_stack([
                        adata.obs[x_col].to_numpy(dtype=np.float64),
                        adata.obs[y_col].to_numpy(dtype=np.float64),
                    ])
                    break
            else:
                raise ValueError(f"No spatial coordinates found in {h5ad_file}")

        ensure_float64_coords(adata)

        self._inject_metadata(adata, SpatialMetadata(
            platform="starmap",
            resolution_um=STARMAP_EFFECTIVE_RESOLUTION_UM,
            has_he=False,
            coord_unit="native",
            platform_version="starmap_h5ad",
            extra={
                "source_h5ad": str(h5ad_file),
                "ground_truth_col": _default_ground_truth_col(adata),
                "normalization_state": _infer_normalization_state(adata.X),
            },
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "starmap",
            "default_resolution_um": STARMAP_EFFECTIVE_RESOLUTION_UM,
            "supports_multi_resolution": False,
            "typical_n_genes": 1000,
            "typical_n_cells_range": (1000, 10000),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        return ensure_float64_coords(adata)

    @staticmethod
    def _looks_starmap(path: Path) -> bool:
        name = path.name.lower()
        return any(token in name for token in ("starmap", "mpfc", "by3", "mvc"))
