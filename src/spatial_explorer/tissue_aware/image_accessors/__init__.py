"""HEImageAccessor registry + main entry point for morphology pipeline.

The morphology pipeline ``tissue_aware.summary.get_morphology_summary``
calls ``extract_he_png`` which chains through ``_ACCESSOR_REGISTRY`` in
order and uses the first accessor whose ``can_handle`` returns True.

Phase 5.x ships only ``VisiumAccessor``. Phase 6 Q0-1 adds
Xenium/MERFISH/Stereo-seq accessors — each must be inserted BEFORE
``VisiumAccessor`` in the registry (specific-first, general-last).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from spatial_explorer.tissue_aware.image_accessors.base import HEImageAccessor
from spatial_explorer.tissue_aware.image_accessors.visium import VisiumAccessor
from spatial_explorer.tissue_aware.image_accessors.xenium import XeniumAccessor
from spatial_explorer.tissue_aware.image_accessors.cosmx import CosMxAccessor
from spatial_explorer.tissue_aware.image_accessors.file_metadata import (
    FileMetadataImageAccessor,
)

if TYPE_CHECKING:
    import anndata as ad


_ACCESSOR_REGISTRY: list[HEImageAccessor] = [
    XeniumAccessor(),
    CosMxAccessor(),
    FileMetadataImageAccessor(),
    VisiumAccessor(),
]


def extract_he_png(
    adata: "ad.AnnData",
    tmp_dir: Optional[str] = None,
    dataset_name: str = "",
) -> Optional[str]:
    """Extract a temp PNG from *adata* using the first matching accessor.

    Contract: never raises. Returns None when no accessor matches or all
    matching accessors fail. Caller must delete the returned file.

    Args:
        adata: Source AnnData.
        tmp_dir: Optional temp directory override.
        dataset_name: Tag used in the temp file prefix.
    """
    for accessor in _ACCESSOR_REGISTRY:
        try:
            if accessor.can_handle(adata):
                path = accessor.extract_png(
                    adata, tmp_dir=tmp_dir, dataset_name=dataset_name
                )
                if path is not None:
                    return path
        except Exception:
            # Defensive: accessor impls promise never-raise, but isolate
            # a misbehaving third-party subclass so other accessors run.
            continue
    return None


__all__ = [
    "HEImageAccessor",
    "VisiumAccessor",
    "XeniumAccessor",
    "CosMxAccessor",
    "FileMetadataImageAccessor",
    "extract_he_png",
]
