"""Skip markers for tests whose inputs are local run artifacts.

Some tests read what an earlier run left behind -- `outputs/...` (never versioned)
or audit tables under `docs/` that were pruned with the superseded docs. On a
checkout without those files the test cannot run; that is not a regression, and a
failure would hide the real ones. A skip is reported as a skip, with the missing
paths in its reason, so it cannot be mistaken for a pass.

Name the specific artifact a test needs. A blanket "skip on FileNotFoundError"
would also swallow code that writes to the wrong place.
"""
from __future__ import annotations

from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent


def missing_artifacts(*paths: str) -> list[str]:
    return [p for p in paths if not (_ROOT / p).exists()]


def requires_artifacts(*paths: str):
    """Mark a test (or a module via ``pytestmark``) as needing these local artifacts."""
    missing = missing_artifacts(*paths)
    return pytest.mark.skipif(
        bool(missing),
        reason=f"local run artifact(s) not present on this checkout: {missing}",
    )
