"""VisiumAccessor: 10x Visium H&E extraction (Phase 5.x P5X-1).

Reads ``adata.uns["spatial"][lib_id]["images"]["hires"]`` (preferred) or
``["lowres"]`` (fallback). The array must be 3-D (H, W, 3) and
convertible to uint8 RGB.

Migrated verbatim from Phase 4 ``summary._extract_hires_png`` (now
removed) to preserve end-to-end behavior on the 3 Visium baselines
(mouse_brain / dlpfc / breast_cancer).
"""
from __future__ import annotations

import os
import tempfile
from typing import TYPE_CHECKING, Optional

from spatial_explorer.tissue_aware.image_accessors.base import HEImageAccessor

if TYPE_CHECKING:
    import anndata as ad


class VisiumAccessor(HEImageAccessor):
    """10x Visium / Visium HD H&E accessor."""

    name = "visium"

    def can_handle(self, adata: "ad.AnnData") -> bool:
        """Detect Visium-shape H&E payload in ``adata.uns["spatial"][*]["images"]``.

        This method will never raise: any malformed / missing / non-dict ``uns``
        returns ``False`` on any failure instead of propagating the exception.
        Callers rely on this to chain multiple accessors in ``extract_he_png``.
        """
        try:
            spatial = adata.uns.get("spatial")
            if not spatial:
                return False
            lib_id = next(iter(spatial.keys()), None)
            if lib_id is None:
                return False
            images = spatial[lib_id].get("images", {}) or {}
            return "hires" in images or "lowres" in images
        except Exception:
            return False

    def extract_png(
        self,
        adata: "ad.AnnData",
        tmp_dir: Optional[str] = None,
        dataset_name: str = "",
    ) -> Optional[str]:
        """Write the H&E tile to a temp PNG and return its path.

        Prefers ``hires``; falls back to ``lowres``. Converts float arrays
        (expected range 0..1) to uint8 RGB via ``np.clip * 255``.

        Never-raise contract: returns ``None`` on any failure (missing payload,
        non-3D array, PIL errors, tempfile errors) so the router in
        ``extract_he_png`` can fall through to the next accessor.
        """
        try:
            spatial = adata.uns.get("spatial")
            if not spatial:
                return None
            lib_id = next(iter(spatial.keys()), None)
            if lib_id is None:
                return None
            images = spatial[lib_id].get("images", {}) or {}
            img_arr = images.get("hires")
            if img_arr is None:
                img_arr = images.get("lowres")
            if img_arr is None:
                return None

            from PIL import Image
            import numpy as np

            arr = np.asarray(img_arr)
            if arr.ndim != 3:
                return None
            if arr.dtype != np.uint8:
                arr = (np.clip(arr, 0.0, 1.0) * 255).astype(np.uint8)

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
