"""Generic file-path H&E image accessor.

Some loaders, including BenchmarkST HER2ST, expose an image path in
``adata.uns['spatial_metadata']['extra']`` instead of embedding image arrays in
AnnData. This accessor reads ordinary PNG/JPEG files and small TIFFs from those
metadata paths and writes a VLM-friendly temporary PNG.
"""
from __future__ import annotations

import os
import tempfile
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from spatial_explorer.tissue_aware.image_accessors.base import HEImageAccessor

if TYPE_CHECKING:
    import anndata as ad


_PATH_KEYS = (
    "source_image_path",
    "he_image_path",
    "image_path",
    "source_annotated_image_path",
)
_SUPPORTED_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
_MAX_TIFF_BYTES = 100 * 1024 * 1024
_MAX_DIM_PX = 2048


class FileMetadataImageAccessor(HEImageAccessor):
    """Read H&E images from spatial_metadata.extra file paths."""

    name = "file_metadata"

    def can_handle(self, adata: "ad.AnnData") -> bool:
        try:
            path = self._resolve_image_path(adata)
            return path is not None
        except Exception:
            return False

    def extract_png(
        self,
        adata: "ad.AnnData",
        tmp_dir: Optional[str] = None,
        dataset_name: str = "",
    ) -> Optional[str]:
        try:
            path = self._resolve_image_path(adata)
            if path is None:
                return None

            from PIL import Image

            with warnings.catch_warnings():
                warnings.simplefilter("ignore", Image.DecompressionBombWarning)
                img = Image.open(path)
                img.load()
            with img:
                img = img.convert("RGB")
                img.thumbnail((_MAX_DIM_PX, _MAX_DIM_PX))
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

    @staticmethod
    def _resolve_image_path(adata: "ad.AnnData") -> Path | None:
        try:
            meta = adata.uns.get("spatial_metadata", {}) or {}
            extra = meta.get("extra", {}) or {}
            for key in _PATH_KEYS:
                value = str(extra.get(key) or "").strip()
                if not value:
                    continue
                path = Path(value)
                if not path.exists() or not path.is_file():
                    continue
                suffix = path.suffix.lower()
                if suffix not in _SUPPORTED_SUFFIXES:
                    continue
                if (
                    suffix in {".tif", ".tiff"}
                    and path.stat().st_size > _MAX_TIFF_BYTES
                ):
                    continue
                return path
            return None
        except Exception:
            return None
