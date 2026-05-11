"""Coordinate normalization utilities for multi-platform spatial data.

All platforms must output coordinates in microns (μm). This module
provides conversion helpers for common source units.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    import anndata as ad


def pixels_to_microns(
    adata: "ad.AnnData",
    microns_per_pixel: float,
    key: str = "spatial",
) -> "ad.AnnData":
    """Convert pixel coordinates to microns in-place.

    Args:
        adata: AnnData with obsm[key] in pixel units.
        microns_per_pixel: Conversion factor (e.g. 0.274 for Visium HD).
        key: obsm key containing spatial coordinates.

    Returns:
        Same adata (modified in-place) with coords in microns.
    """
    if key in adata.obsm:
        adata.obsm[key] = np.asarray(adata.obsm[key], dtype=np.float64) * microns_per_pixel
    return adata


def scale_coords(
    adata: "ad.AnnData",
    scale_factor: float,
    key: str = "spatial",
) -> "ad.AnnData":
    """Multiply spatial coordinates by a scalar factor in-place.

    Args:
        adata: AnnData with obsm[key].
        scale_factor: Multiplicative factor (e.g. 0.5 for Stereo-seq).
        key: obsm key containing spatial coordinates.

    Returns:
        Same adata with scaled coords.
    """
    if key in adata.obsm:
        adata.obsm[key] = np.asarray(adata.obsm[key], dtype=np.float64) * scale_factor
    return adata


def ensure_float64_coords(adata: "ad.AnnData", key: str = "spatial") -> "ad.AnnData":
    """Ensure spatial coordinates are float64 (n_obs, 2) array."""
    if key in adata.obsm:
        coords = np.asarray(adata.obsm[key], dtype=np.float64)
        if coords.ndim == 2 and coords.shape[1] >= 2:
            adata.obsm[key] = coords[:, :2]
        else:
            adata.obsm[key] = coords
    return adata
