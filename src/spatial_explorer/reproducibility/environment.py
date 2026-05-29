"""Environment + data fingerprinting for bless/replay.

Captures everything an external auditor would need to reproduce a run:
- pip freeze (key packages, full freeze stored separately)
- Python / CUDA / OS versions
- git SHA + dirty flag
- data SHA256

The output dict is written verbatim into ``golden_meta.json`` and used by
:mod:`spatial_explorer.reproducibility.replay` for the six-dimension gating
described in the Nature Methods plan §4.4.
"""
from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

# Packages we explicitly track for the six-dimension gating. Changes in any of
# these trigger a "stale golden" warning on replay (gate B).
_KEY_PACKAGES = (
    "scanpy",
    "anndata",
    "squidpy",
    "numpy",
    "scipy",
    "pandas",
    "scikit-learn",
    "torch",
    "litellm",
    "leidenalg",
    "GraphST",
    "STAGATE-pyG",
    "novae",
    "celltypist",
    "SpaGCN",
    "BayesSpace",
    "rpy2",
)


def _pkg_version(name: str) -> str | None:
    """Return the installed version of ``name`` or None if not importable."""
    try:
        # importlib.metadata is the canonical source — it matches what `pip freeze` sees.
        from importlib.metadata import PackageNotFoundError, version
        try:
            return version(name)
        except PackageNotFoundError:
            # Some packages register under a different distribution name; try common variants.
            for variant in (name.lower(), name.replace("-", "_"), name.replace("_", "-")):
                try:
                    return version(variant)
                except PackageNotFoundError:
                    continue
            return None
    except Exception:
        return None


def _cuda_version() -> str | None:
    """Best-effort CUDA toolkit version via torch (None if torch not installed)."""
    try:
        import torch
        return torch.version.cuda
    except Exception:
        return None


def _gpu_name() -> str | None:
    """First GPU's name via nvidia-smi (None if no nvidia-smi or no GPU)."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip().splitlines()[0].strip()
    except Exception:
        pass
    return None


def _git_state(project_root: Path) -> dict[str, Any]:
    """Return ``{sha: str|None, dirty: bool, branch: str|None}``."""
    out: dict[str, Any] = {"sha": None, "dirty": False, "branch": None}
    if not (project_root / ".git").exists():
        return out
    try:
        sha = subprocess.run(
            ["git", "-C", str(project_root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        if sha.returncode == 0:
            out["sha"] = sha.stdout.strip()
    except Exception:
        pass
    try:
        status = subprocess.run(
            ["git", "-C", str(project_root), "status", "--porcelain"],
            capture_output=True, text=True, timeout=5,
        )
        if status.returncode == 0:
            out["dirty"] = bool(status.stdout.strip())
    except Exception:
        pass
    try:
        branch = subprocess.run(
            ["git", "-C", str(project_root), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        if branch.returncode == 0:
            out["branch"] = branch.stdout.strip()
    except Exception:
        pass
    return out


def _pip_freeze_short() -> list[str]:
    """``pip freeze`` output, truncated to 500 lines (avoid bloating golden_meta.json).

    The full freeze is stored separately in ``pip_freeze.txt`` next to
    ``golden_meta.json`` — see :func:`write_pip_freeze`.
    """
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "freeze"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            lines = result.stdout.strip().splitlines()
            return lines[:500]
    except Exception:
        pass
    return []


def write_pip_freeze(out_path: Path) -> bool:
    """Write the complete ``pip freeze`` output to ``out_path``.

    Separate from :func:`capture_environment_snapshot` because the full freeze
    can be 5–20 KB and bloats the golden_meta.json. Returns True on success.
    """
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "freeze"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(result.stdout, encoding="utf-8")
            return True
    except Exception:
        pass
    return False


def capture_environment_snapshot(project_root: Path | None = None) -> dict[str, Any]:
    """Capture everything needed to fingerprint the runtime environment.

    Parameters
    ----------
    project_root
        Repository root, used for git lookup. Defaults to the directory three
        levels up from this file (the project layout).

    Returns
    -------
    dict
        Standardised snapshot. Keys are stable across releases — bump
        :data:`spatial_explorer.reproducibility.GOLDEN_VERSION` on any
        incompatible schema change.
    """
    if project_root is None:
        project_root = Path(__file__).resolve().parents[3]

    snapshot: dict[str, Any] = {
        "python": {
            "version": sys.version.split()[0],
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
        },
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "cuda": {
            "version": _cuda_version(),
            "gpu_name": _gpu_name(),
        },
        "git": _git_state(project_root),
        "key_packages": {pkg: _pkg_version(pkg) for pkg in _KEY_PACKAGES},
        "pip_freeze_preview": _pip_freeze_short()[:30],
    }
    return snapshot


def compute_data_fingerprint(data_path: Path | str) -> dict[str, Any]:
    """Compute SHA256 + size for a data file.

    The h5ad path passed to the orchestrator is the canonical input — any
    upstream tampering should change this hash. Reads in 1 MB chunks so it
    handles multi-GB h5ad files without exhausting memory.
    """
    p = Path(data_path)
    if not p.exists():
        return {"path": str(p), "exists": False, "sha256": None, "size_bytes": 0}

    h = hashlib.sha256()
    size = 0
    with p.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return {
        "path": str(p),
        "exists": True,
        "sha256": h.hexdigest(),
        "size_bytes": size,
    }


def diff_environment(
    snapshot_a: dict[str, Any], snapshot_b: dict[str, Any],
) -> dict[str, Any]:
    """Compare two environment snapshots; return only the differing fields.

    Used by replay to decide whether the cached golden is still valid.
    """
    diffs: dict[str, Any] = {}

    # Python minor version is the gating bit (3.10 vs 3.11), not the patch.
    py_a = snapshot_a.get("python", {}).get("version", "")
    py_b = snapshot_b.get("python", {}).get("version", "")
    if ".".join(py_a.split(".")[:2]) != ".".join(py_b.split(".")[:2]):
        diffs["python_minor"] = {"golden": py_a, "current": py_b}

    pkgs_a = snapshot_a.get("key_packages", {})
    pkgs_b = snapshot_b.get("key_packages", {})
    pkg_diffs = {}
    for pkg in set(pkgs_a) | set(pkgs_b):
        if pkgs_a.get(pkg) != pkgs_b.get(pkg):
            pkg_diffs[pkg] = {"golden": pkgs_a.get(pkg), "current": pkgs_b.get(pkg)}
    if pkg_diffs:
        diffs["key_packages"] = pkg_diffs

    return diffs
