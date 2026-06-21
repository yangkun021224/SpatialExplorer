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

from pathlib import Path

RESOURCES_DIR = Path(__file__).resolve().parent
_REPO_ROOT = RESOURCES_DIR.parents[2]  # src/spatial_explorer/resources -> repo root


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
