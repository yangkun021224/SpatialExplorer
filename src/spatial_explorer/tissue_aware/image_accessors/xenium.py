"""XeniumAccessor: 10x Xenium H&E image extraction (Phase 6 Q0-1).

Xenium provides he_image.ome.tif (typically multi-GB pyramid) at the
dataset root. The path is stashed in adata.uns['spatial_metadata']['extra']
['he_image_path'] by XeniumLoader.

Strategy: read the lowest-resolution pyramid level via tifffile, downsample
further if needed (target ~2048 px max dim for VLM-friendly size), write
temp PNG.

Contract — never raises; returns None on any failure so the registry can
fall through to the next accessor.
"""
from __future__ import annotations

import os
import tempfile
from typing import TYPE_CHECKING, Optional

from spatial_explorer.tissue_aware.image_accessors.base import HEImageAccessor

if TYPE_CHECKING:
    import anndata as ad


_MAX_DIM_PX = 2048


class XeniumAccessor(HEImageAccessor):
    """Xenium H&E accessor that reads OME-TIFF pyramid images."""

    name = "xenium"

    def can_handle(self, adata: "ad.AnnData") -> bool:
        """True iff spatial_metadata has platform='xenium' and he_image_path."""
        try:
            meta = adata.uns.get("spatial_metadata", {}) or {}
            if meta.get("platform") != "xenium":
                return False
            extra = meta.get("extra", {}) or {}
            he_path = extra.get("he_image_path")
            if not he_path:
                return False
            return os.path.exists(he_path)
        except Exception:
            return False

    def extract_png(
        self,
        adata: "ad.AnnData",
        tmp_dir: Optional[str] = None,
        dataset_name: str = "",
    ) -> Optional[str]:
        """Read lowest pyramid level from OME-TIFF, downsample, write PNG."""
        try:
            meta = adata.uns.get("spatial_metadata", {}) or {}
            extra = meta.get("extra", {}) or {}
            he_path = extra.get("he_image_path")
            if not he_path or not os.path.exists(he_path):
                return None

            arr = self._read_lowest_pyramid_level(he_path)
            if arr is None:
                return None

            arr = self._downsample_if_needed(arr, _MAX_DIM_PX)
            arr = self._ensure_rgb_uint8(arr)
            if arr is None:
                return None

            from PIL import Image

            img = Image.fromarray(arr)
            fd, tmp_path = tempfile.mkstemp(
                prefix=f"he_{dataset_name or self.name}_",
                suffix=".png",
                dir=tmp_dir,
            )
            os.close(fd)
            img.save(tmp_path, format="PNG")
            return tmp_path
        except Exception:
            return None

    # ─── Internal helpers ─────────────────────────────────────────

    @staticmethod
    def _read_lowest_pyramid_level(tif_path: str):
        """Read the smallest (lowest-res) pyramid level from an OME-TIFF."""
        try:
            import tifffile
            with tifffile.TiffFile(tif_path) as tf:
                # OME-TIFF pyramids: series[0] has multiple levels
                series = tf.series
                if not series:
                    return None
                # Find the series with the smallest level
                levels = series[0].levels if hasattr(series[0], "levels") else [series[0]]
                # Pick the smallest level (last in pyramid)
                smallest = levels[-1]
                return smallest.asarray()
        except ImportError:
            print(
                "  [XeniumAccessor] tifffile required to read OME-TIFF — "
                "H&E extraction skipped"
            )
            return None
        except Exception:
            return None

    @staticmethod
    def _downsample_if_needed(arr, max_dim: int):
        """Downsample numpy array if largest dim exceeds max_dim."""
        try:
            import numpy as np

            if arr.ndim < 2:
                return arr
            h, w = arr.shape[:2]
            largest = max(h, w)
            if largest <= max_dim:
                return arr
            step = max(1, largest // max_dim)
            if arr.ndim == 2:
                return arr[::step, ::step]
            return arr[::step, ::step, :]
        except Exception:
            return arr

    @staticmethod
    def _ensure_rgb_uint8(arr):
        """Convert array to RGB uint8 for PIL. Returns None on failure."""
        try:
            import numpy as np

            if arr.ndim == 2:
                # Grayscale → RGB
                if arr.dtype != np.uint8:
                    vmax = float(arr.max()) if arr.size else 1.0
                    if vmax > 0:
                        arr = (arr.astype(np.float64) / vmax * 255).astype(np.uint8)
                    else:
                        arr = arr.astype(np.uint8)
                arr = np.stack([arr] * 3, axis=-1)
            elif arr.ndim == 3:
                # Standardize to HxWx3
                if arr.shape[-1] > 3:
                    arr = arr[..., :3]
                elif arr.shape[0] in (1, 3, 4) and arr.shape[-1] not in (1, 3, 4):
                    # Channels-first layout → transpose to channels-last
                    arr = np.moveaxis(arr, 0, -1)
                    if arr.shape[-1] > 3:
                        arr = arr[..., :3]
                if arr.dtype != np.uint8:
                    vmax = float(arr.max()) if arr.size else 1.0
                    if vmax > 1.0:
                        arr = np.clip(arr / vmax * 255, 0, 255).astype(np.uint8)
                    else:
                        arr = (np.clip(arr, 0.0, 1.0) * 255).astype(np.uint8)
                if arr.shape[-1] == 1:
                    arr = np.repeat(arr, 3, axis=-1)
            else:
                return None
            return arr
        except Exception:
            return None
