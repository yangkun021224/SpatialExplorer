"""Bundled, data-independent runtime resources for the SpatialExplorer tools.

These small reference files (GRN transcription-factor lists, pathway gene-set
databases) are part of the *tool* (the project), **not** the *data*. They live
inside the installed package so the pipeline runs on any user-supplied input
without the replaceable / deletable ``data/`` directory.

``data/`` is for datasets (our baseline benchmarks, or a user's new input) and
can be deleted or swapped freely. The tool never *requires* it: any legacy
``data/derived/...`` path below is only an optional fallback so existing
reproduction checkouts keep resolving the same file.
"""

from __future__ import annotations

import os
from pathlib import Path

RESOURCES_DIR = Path(__file__).resolve().parent
_REPO_ROOT = RESOURCES_DIR.parents[2]  # src/spatial_explorer/resources -> repo root
_DEFAULT_TOOLS_ROOT = _REPO_ROOT / "vendor" / "core5_tools"
_LEGACY_TOOLS_ROOT = _REPO_ROOT / "data" / "derived" / "core5_tools"


def bundled_resource(*parts: str, legacy: str | None = None) -> Path:
    """Resolve a packaged runtime resource.

    Resolution order:
      1. the in-package ``resources/<parts...>`` file, if it exists (canonical);
      2. the legacy ``data/``-relative path, if given and it exists (fallback);
      3. the canonical in-package path even when absent, so callers report the
         intended location and degrade gracefully via their own ``.exists()`` guard.
    """
    packaged = RESOURCES_DIR.joinpath(*parts)
    if packaged.exists():
        return packaged
    if legacy:
        legacy_path = _REPO_ROOT / legacy
        if legacy_path.exists():
            return legacy_path
    return packaged


def tools_root() -> Path:
    """Root of vendored (non-pip) tool *source* — part of the tool, not the data.

    Configurable via ``SPATIAL_EXPLORER_TOOLS_ROOT``; defaults to
    ``<repo>/vendor/core5_tools`` with the legacy ``data/derived/core5_tools`` as
    a fallback so existing checkouts keep resolving.
    """
    env = os.environ.get("SPATIAL_EXPLORER_TOOLS_ROOT")
    if env:
        return Path(env)
    if _DEFAULT_TOOLS_ROOT.exists():
        return _DEFAULT_TOOLS_ROOT
    if _LEGACY_TOOLS_ROOT.exists():
        return _LEGACY_TOOLS_ROOT
    return _DEFAULT_TOOLS_ROOT


def tool_source(*parts: str) -> Path:
    """Resolve a path under the vendored tool-source root (``tools_root()``)."""
    return tools_root().joinpath(*parts)
