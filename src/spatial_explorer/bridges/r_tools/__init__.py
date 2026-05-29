"""R tool bridges — 22 R packages via Rscript subprocess.

Each bridge exposes a `run(adata_path, **params)` function returning the
standard contract dict {"status", "result", "error", ...}.

All R tools assume R 4.4 is on PATH and the package is installed.
A common initialization block sets up paths / libraries consistently.
"""
from __future__ import annotations

from spatial_explorer.bridges import r_bridge
from spatial_explorer.bridges.r_tools.common import (
    R_TOOL_REGISTRY,
    generic_r_tool_run,
    smoke_test_all,
)

__all__ = ["R_TOOL_REGISTRY", "generic_r_tool_run", "smoke_test_all", "r_bridge"]
