"""Multi-platform spatial transcriptomics data loading.

Public API:
    load_dataset(path, platform=None, **kwargs) -> AnnData
    BaseLoader  -- abstract base class for platform loaders
    SpatialMetadata -- standardized metadata dataclass
"""
from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.factory import load_dataset

__all__ = ["BaseLoader", "SpatialMetadata", "load_dataset"]
