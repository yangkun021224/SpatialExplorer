"""SpatialExplorer bridge layer for cross-env / cross-language tool access.

Bridges wrap tools that run in environments outside the main `spatial-explorer`
venv (R tools via Rscript, CellOracle/SCENIC+ in isolated Python envs, Julia
binary for Baysor, etc.) and expose them through a uniform Python API.

All bridges follow the Phase 4 "never raises" contract:
- Success → {"status": "ok", "result": <data>, ...}
- Failure → {"status": "fail", "error": "<msg>", "fallback": None}
- NEVER raise — the main pipeline must never be blocked by a tool failure.

Usage:
    from spatial_explorer.bridges.r_tools.bayesspace_bridge import run
    out = run(adata, q=7)
    if out["status"] == "ok":
        cluster_labels = out["result"]["labels"]
"""
from __future__ import annotations

__all__ = ["r_bridge", "python_bridge", "julia_bridge", "fm_bridge"]
