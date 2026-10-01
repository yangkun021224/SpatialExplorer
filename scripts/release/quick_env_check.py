#!/usr/bin/env python3
"""Quick check that every environment the code uses starts and imports its main packages.

No network, no analysis: each check runs one interpreter (or Rscript / julia) with a short import list, called the
way the pipeline calls it. Environment locations come from src/spatial_explorer/env_paths.py, so the same check works
after the environments were restored elsewhere (set SPATIAL_EXPLORER_ENVS_ROOT / _CONDA_ROOT). Exit status 1 if any
check fails.

- conda R environments run with --vanilla, as the QC adapters do; BASS achieves the same with R_ENVIRON_USER=/dev/null.
  Without it, ~/.Renviron puts the R 4.6 user library first, and the older R in these environments cannot load its
  compiled packages.
- conda Python environments are checked with the user site off (PYTHONNOUSERSITE=1), which is what the archives hold.
  The check also reports, as WARN, any package the environment would otherwise load from ~/.local: on the baseline
  machine the Python 3.10 environments see ~/.local/lib/python3.10 (2026-10-01).
Usage: python scripts/release/quick_env_check.py [--timeout 600]
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from spatial_explorer.env_paths import conda_env_path, env_path, host_python  # noqa: E402

HOME = Path.home()


def py(interpreter: Path, modules: list[str], extra: str = "") -> list[str]:
    code = "; ".join(f"import {m}" for m in modules) + f"; print('imported: {', '.join(modules)}'{extra})"
    return [str(interpreter), "-c", code]


def rscript(rscript_bin: str, packages: list[str], vanilla: bool = False) -> list[str]:
    loads = "; ".join(f"library({p})" for p in packages)
    return [rscript_bin, *(["--vanilla"] if vanilla else []), "-e",
            f"suppressPackageStartupMessages({{ {loads} }}); cat('loaded:', '{', '.join(packages)}', '| R', "
            f"as.character(getRversion()), '\\n')"]


NOUSER = {"PYTHONNOUSERSITE": "1"}
SHADOW_CHECK = ("import importlib.metadata as m, site, sys; u = site.getusersitepackages(); "
                "print(sorted(d.metadata['Name'] for d in m.distributions(path=[u])) if site.ENABLE_USER_SITE else [])")


CHECKS = [
    ("main env (~/envs/spatial-explorer)",
     py(host_python(), ["scanpy", "squidpy", "anndata", "torch", "GraphST", "banksy", "STAGATE_pyG", "spatial_explorer"],
        ", '| cuda:', __import__('torch').cuda.is_available()"), {"PYTHONPATH": str(REPO / "src")}),
    ("celloracle_env", py(env_path("celloracle_env", "bin", "python"), ["celloracle"]), {}),
    ("deepcell_env", py(env_path("deepcell_env", "bin", "python"), ["deepcell"]), {"TF_CPP_MIN_LOG_LEVEL": "3"}),
    ("scenicplus_env", py(env_path("scenicplus_env", "bin", "python"), ["scenicplus"]), {}),
    (".venvs/stamapper", py(REPO / ".venvs/stamapper/bin/python", ["torch", "dgl", "scanpy"]), {}),
    (".venvs/scripro_uv310", py(REPO / ".venvs/scripro_uv310/bin/python", ["lisa", "scanpy"]), {}),
    (".venvs/paperbest_tf_py310", py(REPO / ".venvs/paperbest_tf_py310/bin/python", ["tensorflow", "gpflow"]),
     {"TF_CPP_MIN_LOG_LEVEL": "3"}),
    (".venvs/scenicplus", py(REPO / ".venvs/scenicplus/bin/python", ["scenicplus"]), {}),
    ("conda cellcharter_env", py(conda_env_path("cellcharter_env", "bin", "python"), ["cellcharter", "scvi", "squidpy"]), NOUSER),
    ("conda legacy_pyg", py(conda_env_path("legacy_pyg", "bin", "python"), ["torch_geometric", "scanpy"]), NOUSER),
    ("conda modern_pyg", py(conda_env_path("modern_pyg", "bin", "python"), ["torch_geometric", "scanpy"]), NOUSER),
    ("conda mender_env", py(conda_env_path("mender_env", "bin", "python"), ["MENDER", "scanpy"]), NOUSER),
    ("conda nicheformer_env", py(conda_env_path("nicheformer_env", "bin", "python"), ["nicheformer", "scanpy"]), NOUSER),
    ("conda r_spatial (R)", rscript(str(conda_env_path("r_spatial", "bin", "Rscript")), ["BASS", "BayesSpace", "SPARK"], vanilla=True), {}),
    ("system R 4.6 + ~/R/library", rscript("Rscript", ["Seurat", "SPARK", "spacexr", "CARD", "CellChat"]), {}),
    ("r_qc_bioconda2 (R)", rscript(str(env_path("spatialexplorer_r_qc_bioconda2", "bin", "Rscript")), ["scater", "scDblFinder"],
                                    vanilla=True), {"R_LIBS": str(env_path("spatialexplorer_r_qc_bioconda2", "lib", "R", "library"))}),
    ("R lib r46_toolfix_minlib", rscript("Rscript", ["SoupX", "DropletUtils"]),
     {"R_LIBS": str(env_path("spatialexplorer_r46_toolfix_minlib"))}),
    ("R lib r46_toolfix_lib", rscript("Rscript", ["scater", "celda"]),
     {"R_LIBS": str(env_path("spatialexplorer_r46_toolfix_lib"))}),
    ("julia 1.10.5", [str(HOME / "julia-1.10.5" / "bin" / "julia"), "--version"], {}),
]

FILES = [   # files a step reads directly
    ("SCRIPro reference hg38 (lisa data)", REPO / ".venvs/scripro_uv310/lib/python3.10/site-packages/lisa/data/hg38_1000_2.0.h5"),
    ("SCRIPro reference mm10 (lisa data)", REPO / ".venvs/scripro_uv310/lib/python3.10/site-packages/lisa/data/mm10_1000_2.0.h5"),
    ("Novae human checkpoint", HOME / ".cache/huggingface/hub/models--MICS-Lab--novae-human-0"),
    ("Novae mouse checkpoint", HOME / ".cache/huggingface/hub/models--MICS-Lab--novae-mouse-0"),
    ("CellTypist models", HOME / ".celltypist" / "data" / "models"),
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args(argv)
    failed = 0
    for name, cmd, env_extra in CHECKS:
        t0 = time.time()
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout, env={**os.environ, **env_extra})
            lines = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
            ok = r.returncode == 0
            detail = next((ln for ln in reversed(r.stdout.splitlines()) if ln.strip()), "") if ok else (lines[-1] if lines else "")
        except FileNotFoundError as e:
            ok, detail = False, f"not found: {e.filename}"
        except subprocess.TimeoutExpired:
            ok, detail = False, f"timed out after {a.timeout}s"
        failed += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {name:34s} {time.time() - t0:5.1f}s  {detail[:120]}", flush=True)
    for name, cmd, env_extra in CHECKS:   # packages a conda env would load from ~/.local without PYTHONNOUSERSITE
        if env_extra is not NOUSER:
            continue
        try:
            r = subprocess.run([cmd[0], "-c", SHADOW_CHECK], capture_output=True, text=True, timeout=a.timeout)
            user_pkgs = eval(r.stdout.strip() or "[]")   # noqa: S307 (a list literal printed by the line above)
        except Exception:  # noqa: BLE001
            user_pkgs = []
        if user_pkgs:
            print(f"WARN {name:34s}         user site visible: {len(user_pkgs)} packages in ~/.local would be loaded "
                  f"first without PYTHONNOUSERSITE=1 (e.g. {', '.join(user_pkgs[:4])})", flush=True)
    for name, path in FILES:
        ok = path.exists() and (path.is_dir() or path.stat().st_size > 0)
        failed += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {name:34s}         {'present' if ok else 'missing: ' + str(path)}", flush=True)
    print("ALL ENVIRONMENTS OK" if not failed else f"{failed} CHECK(S) FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
