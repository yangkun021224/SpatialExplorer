"""Stereo-seq loader — BGI DNA-nanoball spatial transcriptomics.

Data layout:
    <dataset>/
        <NAME>.MOSTA.h5ad   # Pre-built h5ad (can be multi-GB)

Stereo-seq uses DNA nanoball positions at 0.5μm resolution. Coordinates
in the h5ad are typically in 0.5μm units — this loader scales them to μm.

Large files (5GB+) use subsample to avoid OOM. Default 100k cells keeps
memory under ~8GB.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import ensure_float64_coords, scale_coords

if TYPE_CHECKING:
    import anndata as ad


STEREOSEQ_RESOLUTION_UM = 25.0  # Approximate: ~26μm per coordinate unit in MOSTA h5ad
DEFAULT_SUBSAMPLE_N = None  # No subsample needed (MOSTA E16.5 has only 155k cells)
_SUBSAMPLE_SEED = 42


class StereoSeqLoader(BaseLoader):
    """Loader for Stereo-seq (BGI) spatial transcriptomics data."""

    name = "stereo_seq"

    def detect_format(self, path: Path) -> bool:
        """Detect Stereo-seq: .h5ad file with MOSTA-style name or very large.

        Heuristics:
        - Filename contains 'MOSTA' / 'stereo' / 'bgi' (case-insensitive)
        - OR file size > 1 GB (larger than typical Visium h5ad)
        """
        try:
            path = Path(path)
            if path.is_file() and path.suffix == ".h5ad":
                return self._is_stereoseq_h5ad(path)
            if path.is_dir():
                for h5ad in path.glob("*.h5ad"):
                    if self._is_stereoseq_h5ad(h5ad):
                        return True
            return False
        except Exception:
            return False

    @staticmethod
    def _is_stereoseq_h5ad(h5ad_path: Path) -> bool:
        name_lower = h5ad_path.name.lower()
        if any(kw in name_lower for kw in ("mosta", "stereo", "bgi", "stereoseq")):
            return True
        try:
            size_gb = h5ad_path.stat().st_size / (1024 ** 3)
            return size_gb > 1.0
        except Exception:
            return False

    def load(
        self,
        path: Path,
        *,
        subsample_n: int | None = DEFAULT_SUBSAMPLE_N,
        coord_scale: float = 1.0,
        **kwargs,
    ) -> "ad.AnnData":
        """Load Stereo-seq h5ad with optional subsampling.

        Args:
            path: Path to .h5ad file or directory containing one.
            subsample_n: Max cells to load. None (default) = load all.
                Set to e.g. 100_000 for very large datasets (>500k cells).
            coord_scale: Multiplier for coordinates. Default 1.0 (no scaling).
                MOSTA h5ad coordinates are already in scaled spatial units.
                Default 0.5 (Stereo-seq native unit is 0.5μm).
            **kwargs: Ignored.

        Returns:
            AnnData with obsm['spatial'] in microns and spatial_metadata.
        """
        import anndata as ad
        import numpy as np

        path = Path(path)
        if path.is_dir():
            h5ad_files = list(path.glob("*.h5ad"))
            if not h5ad_files:
                raise FileNotFoundError(f"No .h5ad file found in {path}")
            h5ad_file = h5ad_files[0]
        else:
            h5ad_file = path

        # Use backed mode to avoid loading full matrix into RAM upfront
        adata = ad.read_h5ad(str(h5ad_file), backed="r")

        if subsample_n is not None and adata.n_obs > subsample_n:
            print(
                f"  [StereoSeqLoader] subsampling {subsample_n}/{adata.n_obs} "
                f"cells (seed={_SUBSAMPLE_SEED}) to control memory"
            )
            rng = np.random.default_rng(_SUBSAMPLE_SEED)
            idx = rng.choice(adata.n_obs, subsample_n, replace=False)
            idx.sort()
            adata = adata[idx].to_memory()
        else:
            adata = adata.to_memory()

        adata.var_names_make_unique()

        # Ensure spatial coordinates exist
        if "spatial" not in adata.obsm:
            # Some Stereo-seq h5ads use 'X_spatial' or store coords in obs
            for cand in ("X_spatial", "spatial_coords"):
                if cand in adata.obsm:
                    adata.obsm["spatial"] = adata.obsm[cand]
                    break
            else:
                if "x" in adata.obs.columns and "y" in adata.obs.columns:
                    adata.obsm["spatial"] = np.column_stack([
                        adata.obs["x"].to_numpy(dtype=np.float64),
                        adata.obs["y"].to_numpy(dtype=np.float64),
                    ])
                else:
                    raise ValueError(
                        f"No spatial coordinates found in {h5ad_file}"
                    )

        # Convert from 0.5μm units to microns
        if coord_scale != 1.0:
            scale_coords(adata, coord_scale)

        ensure_float64_coords(adata)

        self._inject_metadata(adata, SpatialMetadata(
            platform="stereo_seq",
            resolution_um=STEREOSEQ_RESOLUTION_UM,
            has_he=False,
            platform_version="stereo_seq_mosta",
            extra={
                "subsample_n": subsample_n,
                "original_n_obs": adata.n_obs,  # post-subsample value
                "coord_scale": coord_scale,
                "source_h5ad": str(h5ad_file),
            },
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "stereo_seq",
            "default_resolution_um": STEREOSEQ_RESOLUTION_UM,
            "supports_multi_resolution": True,
            "typical_n_genes": 30000,
            "typical_n_cells_range": (100000, 5000000),
            "has_boundaries": False,
        }

    def normalize_coords(
        self, adata: "ad.AnnData", *, coord_scale: float = 1.0, **kwargs
    ) -> "ad.AnnData":
        """Re-scale coordinates. Pass coord_scale=0.5 to apply Stereo-seq scaling."""
        if coord_scale != 1.0:
            scale_coords(adata, coord_scale)
        return ensure_float64_coords(adata)
