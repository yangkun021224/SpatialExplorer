"""Compatibility switches for optional scientific Python dependencies."""

from __future__ import annotations


def configure_dask_dataframe_backend() -> None:
    """Disable dask-expr query planning before spatialdata/squidpy imports."""
    try:
        import dask
    except ImportError:
        return

    dask.config.set({"dataframe.query-planning": False})
