"""BaseLoader abstract class and SpatialMetadata contract.

All platform-specific loaders inherit from BaseLoader and must satisfy
the output contract: adata.obsm['spatial'] in microns + adata.uns['spatial_metadata'].
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import anndata as ad


@dataclass
class SpatialMetadata:
    """Standardized metadata stored in adata.uns['spatial_metadata'].

    Every loader must populate this with at least the 5 required fields.
    """
    platform: str
    resolution_um: float
    has_he: bool
    coord_unit: str = "um"
    platform_version: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if not d.get("extra"):
            d.pop("extra", None)
        return d


class BaseLoader(ABC):
    """Abstract base for platform-specific spatial data loaders.

    Contract:
    - load() returns AnnData with obsm['spatial'] in microns and
      uns['spatial_metadata'] populated.
    - detect_format() is fast (stat/glob only, no data reading).
    - Never raises on expected data issues; returns None or logs warnings.
    """

    name: str = "base"

    @abstractmethod
    def detect_format(self, path: Path) -> bool:
        """Return True if path contains data in this loader's format.

        Must be fast (stat/glob only). Must never raise.
        """
        ...

    @abstractmethod
    def load(self, path: Path, **kwargs) -> "ad.AnnData":
        """Load dataset, returning AnnData with standardized spatial metadata.

        Post-conditions:
        - adata.obsm['spatial'] shape (n_obs, 2), units microns
        - adata.uns['spatial_metadata'] dict with SpatialMetadata fields
        - adata.X contains expression matrix
        """
        ...

    @abstractmethod
    def platform_info(self) -> dict:
        """Return static platform metadata.

        Expected keys: platform, default_resolution_um,
        supports_multi_resolution, typical_n_genes, typical_n_cells_range.
        """
        ...

    @abstractmethod
    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        """Ensure adata.obsm['spatial'] is in microns.

        Called internally by load(). Exposed for re-normalization if
        coordinates are modified downstream.
        """
        ...

    def _inject_metadata(self, adata: "ad.AnnData", meta: SpatialMetadata) -> None:
        """Helper: write SpatialMetadata into adata.uns['spatial_metadata']."""
        adata.uns["spatial_metadata"] = meta.to_dict()
