"""Julia / Baysor bridge.

Baysor is a binary CLI tool (Julia-based). We invoke via subprocess, passing
a molecule CSV input and receiving segmentation output TSVs.

Contract: never raises.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

BAYSOR_BIN = os.environ.get(
    "SPATIAL_EXPLORER_BAYSOR",
    str(Path.home() / "baysor" / "bin" / "baysor"),
)


def _julia_exe() -> str | None:
    return shutil.which("julia") or (
        str(Path.home() / "julia-1.10.5" / "bin" / "julia")
        if (Path.home() / "julia-1.10.5" / "bin" / "julia").is_file() else None
    )


def baysor_available() -> bool:
    if shutil.which("baysor"):
        return True
    if Path(BAYSOR_BIN).is_file():
        return True
    # Fallback: Baysor installed as a Julia package
    jl = _julia_exe()
    if jl is None:
        return False
    try:
        r = subprocess.run(
            [jl, "-e", 'using Pkg; exit(haskey(Pkg.project().dependencies, "Baysor") ? 0 : 1)'],
            capture_output=True, text=True, timeout=30, check=False,
        )
        return r.returncode == 0
    except Exception:
        return False


def baysor_version() -> dict[str, Any]:
    # Prefer native binary
    exe = shutil.which("baysor") or (BAYSOR_BIN if Path(BAYSOR_BIN).is_file() else None)
    if exe is not None:
        try:
            proc = subprocess.run(
                [exe, "--version"],
                capture_output=True, text=True, timeout=10, check=False,
            )
            return {
                "status": "ok" if proc.returncode == 0 else "fail",
                "result": {"version": (proc.stdout or "").strip(), "mode": "binary"},
                "stderr": (proc.stderr or "").strip()[:500],
            }
        except Exception as e:
            return {"status": "fail", "error": f"{type(e).__name__}: {e}", "result": None}
    # Fallback: Julia package
    jl = _julia_exe()
    if jl is None:
        return {"status": "skip", "error": "neither baysor binary nor julia found", "result": None}
    try:
        proc = subprocess.run(
            [jl, "-e", 'using Baysor; println(pkgversion(Baysor))'],
            capture_output=True, text=True, timeout=60, check=False,
        )
        if proc.returncode == 0:
            return {"status": "ok",
                    "result": {"version": (proc.stdout or "").strip(), "mode": "julia_pkg"}}
        return {"status": "fail", "error": (proc.stderr or "").strip()[:500], "result": None}
    except Exception as e:
        return {"status": "fail", "error": f"{type(e).__name__}: {e}", "result": None}


def run_baysor(
    molecules_csv: str | Path,
    output_dir: str | Path,
    config: dict[str, Any] | None = None,
    timeout_sec: int = 3600,
) -> dict[str, Any]:
    """Run Baysor segmentation on a molecule-level CSV.

    Args:
        molecules_csv: Path to molecule table (x, y, gene columns at minimum).
        output_dir: Where Baysor writes segmentation.csv + other outputs.
        config: Dict of CLI flags (e.g. {"scale": 50, "n_clusters_init": 20}).
        timeout_sec: Subprocess timeout.

    Returns:
        dict with status / result (output path map) / error.
    """
    if not baysor_available():
        return {"status": "skip", "error": "baysor not installed", "result": None}

    mol_path = Path(molecules_csv)
    if not mol_path.is_file():
        return {"status": "fail", "error": f"molecules CSV not found: {mol_path}", "result": None}

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    exe = shutil.which("baysor") or BAYSOR_BIN
    cmd = [exe, "run"]
    for k, v in (config or {}).items():
        cmd.extend([f"--{k.replace('_', '-')}", str(v)])
    cmd.extend(["-o", str(out_dir), str(mol_path)])

    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True,
            timeout=timeout_sec, check=False,
        )
        if proc.returncode != 0:
            return {
                "status": "fail",
                "error": f"Baysor exit {proc.returncode}: {(proc.stderr or '')[-500:]}",
                "result": None,
                "stdout": (proc.stdout or "")[-1000:],
            }
        # Collect outputs
        outputs = {p.name: str(p) for p in out_dir.glob("*")}
        return {
            "status": "ok",
            "result": {"output_dir": str(out_dir), "files": outputs},
            "stdout": (proc.stdout or "")[-1000:],
        }
    except subprocess.TimeoutExpired:
        return {"status": "fail", "error": f"Baysor timeout {timeout_sec}s", "result": None}
    except Exception as e:
        return {"status": "fail", "error": f"{type(e).__name__}: {e}", "result": None}
