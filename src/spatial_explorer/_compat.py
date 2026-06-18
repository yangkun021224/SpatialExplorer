"""Compatibility switches for optional scientific Python dependencies."""

from __future__ import annotations


def configure_dask_dataframe_backend() -> None:
    """Keep ``import dask.dataframe`` working across dask generations.

    Older spatialdata/squidpy stacks needed the dask-expr query-planning backend
    disabled before import (it changed some dataframe semantics they relied on).
    Newer dask (the 2025+ line) *removed* the legacy non-query-planning backend
    entirely and made query planning mandatory, so forcing
    ``dataframe.query-planning=False`` now raises ``NotImplementedError`` the
    instant ``dask.dataframe`` is imported -- which, because this runs at
    ``spatial_explorer`` import time, takes the whole pipeline down before it can
    start.

    So we apply the workaround *only when the running dask actually honours it*:
    set the flag, probe-import ``dask.dataframe``, and if the legacy backend is
    gone, restore dask's own default and import cleanly instead.
    """
    try:
        import dask
    except ImportError:
        return

    dask.config.set({"dataframe.query-planning": False})
    try:
        import dask.dataframe  # noqa: F401  # validate the legacy backend is viable
    except (ImportError, NotImplementedError, RuntimeError):
        # Legacy (non-query-planning) backend unavailable on this dask version.
        # Restore the mandatory query-planning default so dask.dataframe loads.
        import sys

        dask.config.set({"dataframe.query-planning": True})
        sys.modules.pop("dask.dataframe", None)
        import dask.dataframe  # noqa: F401
