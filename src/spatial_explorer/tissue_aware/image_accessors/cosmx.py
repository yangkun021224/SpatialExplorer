"""CosMxAccessor: NanoString CosMx FOV composite image accessor (Phase 6 Q0-1).

CosMx doesn't provide true H&E — instead it ships per-FOV composite images
(DAPI + antibody channels) at CellComposite/CellComposite_F<NNN>.jpg.

The accessor returns the first FOV composite (representative tissue region).
These images are usable for VLM morphology analysis even if not H&E.

Path is stashed in adata.uns['spatial_metadata']['extra']['composite_image_paths']
by CosMxLoader.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from typing import TYPE_CHECKING, Optional

from spatial_explorer.tissue_aware.image_accessors.base import HEImageAccessor

if TYPE_CHECKING:
    import anndata as ad


class CosMxAccessor(HEImageAccessor):
    """CosMx composite image accessor (DAPI + antibody channels as H&E proxy)."""

    name = "cosmx"

    def can_handle(self, adata: "ad.AnnData") -> bool:
        """True iff spatial_metadata.platform == cosmx and composite images exist."""
        try:
            meta = adata.uns.get("spatial_metadata", {}) or {}
            if meta.get("platform") != "cosmx":
                return False
            extra = meta.get("extra", {}) or {}
            paths = extra.get("composite_image_paths") or []
            return any(os.path.exists(p) for p in paths)
        except Exception:
            return False

    def extract_png(
        self,
        adata: "ad.AnnData",
        tmp_dir: Optional[str] = None,
        dataset_name: str = "",
    ) -> Optional[str]:
        """Copy the first existing composite image to a temp PNG."""
        try:
            meta = adata.uns.get("spatial_metadata", {}) or {}
            extra = meta.get("extra", {}) or {}
            paths = extra.get("composite_image_paths") or []

            src = None
            for p in paths:
                if os.path.exists(p):
                    src = p
                    break
            if src is None:
                return None

            fd, tmp_path = tempfile.mkstemp(
                prefix=f"he_{dataset_name or self.name}_",
                suffix=".png",
                dir=tmp_dir,
            )
            os.close(fd)

            # If source is already a JPG, read and re-save as PNG for pipeline consistency
            try:
                from PIL import Image
                img = Image.open(src)
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img.save(tmp_path, format="PNG")
                return tmp_path
            except ImportError:
                shutil.copyfile(src, tmp_path)
                return tmp_path
        except Exception:
            return None
