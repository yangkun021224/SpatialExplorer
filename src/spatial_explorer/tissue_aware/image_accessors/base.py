"""HEImageAccessor: abstract base for H&E image extraction (Phase 5.x P5X-1).

The Visium-specific ``adata.uns["spatial"][lib_id]["images"]["hires"]``
schema was hard-coded in Phase 4's ``summary._extract_hires_png``.
Phase 6 will add Xenium / MERFISH / Stereo-seq loaders whose image
locations differ; each loader implements its own accessor, registered
in ``image_accessors.__init__._ACCESSOR_REGISTRY`` so the morphology
pipeline stays platform-agnostic.

Contract — both methods MUST NEVER raise. ``can_handle`` returns False
on any error; ``extract_png`` returns None on any error. The caller
(``extract_he_png``) chains through the registry and uses the first
accessor whose ``can_handle`` returns True.

Future contract note: loaders MAY additionally stash a PNG-encoded byte
string in ``adata.uns["he_image_bytes"]``. A generic accessor reading
that key can be added to the registry as a final fallback once Phase 6
loaders adopt the convention — not required in Phase 5.x.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    import anndata as ad


class HEImageAccessor(ABC):
    """Abstract base for platform-specific H&E image extraction."""

    #: Short identifier used in logs / error messages (override per subclass).
    name: str = "base"

    @abstractmethod
    def can_handle(self, adata: "ad.AnnData") -> bool:
        """Return True iff this accessor can extract an H&E image from *adata*.

        Must never raise. Return False on any exception.
        """
        ...

    @abstractmethod
    def extract_png(
        self,
        adata: "ad.AnnData",
        tmp_dir: Optional[str] = None,
        dataset_name: str = "",
    ) -> Optional[str]:
        """Extract the H&E image, write a temp PNG, return the file path.

        Must never raise. Return None on any failure. The caller is
        responsible for deleting the file when done.

        Args:
            adata: AnnData to extract from.
            tmp_dir: Optional directory for the temp file. If None, uses
                the system default.
            dataset_name: Optional tag used in the temp file prefix for
                debuggability.
        """
        ...
