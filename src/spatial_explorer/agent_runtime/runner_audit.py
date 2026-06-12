"""Audit helpers for direct-template Agent function runners."""

from __future__ import annotations

import hashlib
from pathlib import Path


def record_executed_code(*, out_dir: Path, code: str) -> dict[str, str]:
    """Persist generated runner code and return relative audit metadata."""

    path = out_dir / "executed_code.py"
    path.write_text(code, encoding="utf-8")
    return {
        "executed_code_path": path.relative_to(out_dir).as_posix(),
        "executed_code_sha256": hashlib.sha256(code.encode("utf-8")).hexdigest(),
    }
