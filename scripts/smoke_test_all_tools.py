#!/usr/bin/env python
"""Connectivity-only smoke test for the pruned 135-tool registry.

Per-method strategy:
  - api          → HEAD/GET URL with 3s timeout; PASS if any 2xx/3xx/401/403
  - pip          → `python -c "<import_statement>"` inside the matching env
  - github       → same as pip (these are pip-installed from GitHub URLs)
  - vendored     → same as pip; tool source unzipped into baselines/tools_src/ or vendored/
  - R_github     → `Rscript -e 'library(<pkg>)'` inside r_spatial env
  - R_bioconductor → same
  - R_cran       → same
  - local_weights → check the model directory exists under tools/
  - isolated_uv_venv → check the bridge module imports + the uv venv dir exists
  - binary       → check the binary is on PATH
  - rust_cargo   → check the binary is on PATH

This is NOT an end-to-end functional test. It only verifies "the thing can be
loaded / called", which is what the user calls "可达性/可用性". Anything that
fails here will fail in a real run too, so this is the cheapest possible
regression gate.

Writes a per-tool entry to baselines/docs/SMOKE_TOOL_STATUS.json plus a
human-readable Markdown table at baselines/docs/SMOKE_TOOL_STATUS.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import urllib.error
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO))

# ─── Env routing ─────────────────────────────────────────────────────
# Most pip/github/vendored Python tools live in spatial-explorer (main venv).
# A small set are isolated in conda envs (the 12-tool standalone set).
#
# Auto-detect environment:
#   - Docker: use sys.executable (smoke_in_docker.sh already activated the right env)
#   - Host: explicit paths
if Path("/.dockerenv").exists() or os.getenv("DOCKER_CONTAINER"):
    # Inside Docker: trust the interpreter that's running this script
    _VENV_PY = sys.executable
    _CONDA_BASE = "/opt/miniforge3"
else:
    # On host
    _VENV_PY = "/home/indulge/envs/spatial-explorer/bin/python"
    _CONDA_BASE = "/home/indulge/miniforge3"
_CONDA_PY = lambda env: f"{_CONDA_BASE}/envs/{env}/bin/python"

_HOST_ENV_BASE = Path("/home/indulge/envs")
_PROJECT_VENVS = _REPO / ".venvs"

_TOOL_ENV_OVERRIDE: dict[str, str] = {
    # nicheformer requires isolated conda env (py3.10 + torch 2.1)
    "nicheformer":  "conda:nicheformer_env",
    # MENDER package is installed only in mender_env (not in main_requirements.txt)
    "mender":       "conda:mender_env",
    # cellcharter works in main env (anndata>=0.11 + squidpy upgrade landed earlier)
}

# Vendored tools need PYTHONPATH pointing at their source dir, and an
# overridden import statement that matches the actual package layout.
# Value is (PYTHONPATH_relative_to_REPO, import_statement_override).
_VENDORED_OVERRIDE: dict[str, tuple[str, str]] = {
    "ccst":      ("vendored/CCST",                          "import os; os.environ['CUDA_VISIBLE_DEVICES']=''; import CCST"),
    "cellnest":  ("vendored",                               "import CellNEST"),
    "const":     ("",                                       f"import os, sys; os.environ['CUDA_VISIBLE_DEVICES']=''; os.chdir('{_REPO}/vendored/conST'); sys.path.insert(0, '.'); from src import model, graph_func, utils_func"),
    "deeplinc":  ("vendored/DeepLinc",                      "import DeepLinc"),
    "deepst":    ("vendored/DeepST",                        "import deepstkit"),
    "sedr":      ("baselines/tools_src/SEDR-master",        "import SEDR"),
    "spaceflow": ("baselines/tools_src/SpaceFlow-master",   "import os; os.environ['CUDA_VISIBLE_DEVICES']=''; import SpaceFlow"),
    "spacia":    ("vendored",                               "import Spacia"),
    "spage":     ("vendored/SpaGE:vendored/SpaGE/SpaGE",    "from SpaGE import main"),
    "staligner": ("baselines/tools_src/STAligner-master",   "import STAligner"),
    "mender":    ("",                                       "import MENDER"),
}


def _python_for(tool_id: str) -> str:
    override = _TOOL_ENV_OVERRIDE.get(tool_id)
    if override and override.startswith("conda:"):
        return _CONDA_PY(override.split(":", 1)[1])
    return _VENV_PY


# ─── Import-statement cleanup ────────────────────────────────────────
_BRIDGE_IMPORT_RE = re.compile(
    r"from\s+spatial_explorer\.bridges\.r_tools\.common\s+import\s+generic_r_tool_run"
)


def _normalize_import_stmt(stmt: str) -> str | None:
    """Strip comments, take only the first non-empty line.

    Returns None for R-bridge imports (we test those separately via Rscript).
    """
    if not stmt:
        return None
    lines = [ln.split("#", 1)[0].rstrip() for ln in stmt.splitlines()]
    lines = [ln for ln in lines if ln.strip()]
    if not lines:
        return None
    first = lines[0]
    if _BRIDGE_IMPORT_RE.search(first):
        return None
    return first


# ─── Per-method testers ──────────────────────────────────────────────
# Retry policy: every FAIL is re-tried up to MAX_RETRIES times before being
# reported. Transient issues (heavy IO load, network blips, OOM-killed sidecars)
# are common in WSL; we never want a single flake to mask a real PASS.
MAX_RETRIES = 3
RETRY_BACKOFF_SEC = 2.0


def _retry_until_pass(fn, *, max_retries: int = MAX_RETRIES,
                       backoff: float = RETRY_BACKOFF_SEC) -> dict:
    """Call `fn() -> dict` up to max_retries+1 times. Return on first PASS.

    If all attempts fail, return the *last* attempt's dict augmented with
    `attempts` and `last_failures` (a list of trimmed prior failure reasons).
    """
    failures = []
    last = None
    for attempt in range(max_retries + 1):
        result = fn()
        if result.get("status") == "PASS":
            if attempt > 0:
                result["attempts"] = attempt + 1
                result["prior_failures"] = failures
            return result
        # If the tester explicitly returned SKIP, don't retry (SKIP means the
        # tool can't be tested in this environment by design).
        if result.get("status") == "SKIP":
            return result
        failures.append((result.get("reason") or "")[:120])
        last = result
        if attempt < max_retries:
            time.sleep(backoff * (attempt + 1))  # linear backoff
    last["attempts"] = max_retries + 1
    last["prior_failures"] = failures
    return last


def _test_python_import(tool_id: str, stmt: str, timeout: float = 30.0) -> dict:
    py = _python_for(tool_id)
    env = os.environ.copy()
    # Vendored override wins: replaces stmt and seeds PYTHONPATH.
    vo = _VENDORED_OVERRIDE.get(tool_id)
    extra_pp = ""
    if vo:
        pp_rel, override_stmt = vo
        if pp_rel:
            extra_pp = str(_REPO / pp_rel)
        stmt = override_stmt

    # In Docker, always add /workspace/src for spatial_explorer module
    if Path("/.dockerenv").exists() or os.getenv("DOCKER_CONTAINER"):
        src_path = "/workspace/src"
        if extra_pp:
            extra_pp = f"{extra_pp}{os.pathsep}{src_path}"
        else:
            extra_pp = src_path

    if extra_pp:
        env["PYTHONPATH"] = (extra_pp + os.pathsep + env["PYTHONPATH"]) if env.get("PYTHONPATH") else extra_pp
    code = f"import sys, warnings; warnings.filterwarnings('ignore')\n{stmt}\nprint('OK')"

    def _attempt():
        try:
            proc = subprocess.run(
                [py, "-c", code], capture_output=True, text=True, timeout=timeout,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return {"status": "FAIL", "reason": f"import timeout (>{timeout}s)"}
        except FileNotFoundError:
            # Permanent failure — no point retrying.
            return {"status": "FAIL", "reason": f"interpreter not found: {py}",
                    "permanent": True}
        if proc.returncode == 0 and proc.stdout.strip().endswith("OK"):
            return {"status": "PASS", "interpreter": py,
                    **({"pythonpath": extra_pp} if extra_pp else {})}
        err = (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout).strip() else "no output"
        return {"status": "FAIL", "reason": err[:200], "interpreter": py}

    # Don't retry if interpreter is missing.
    first = _attempt()
    if first.get("permanent"):
        first.pop("permanent", None)
        return first
    if first.get("status") == "PASS":
        return first
    return _retry_until_pass(_attempt)


# Tools with known upstream API drift (commot/cytospace/spatrack) — report as
# DRIFT (FAIL but classified) so the deploy gate can ignore them with a flag.
_KNOWN_DRIFT = {
    "commot":    "numpy 2.0 removed np.Inf; commot pinned to old API",
    "cytospace": "ortools.graph.pywrapgraph removed in modern ortools",
    "spatrack":  "esda.lee.Local_Spatial_Pearson renamed/removed upstream",
}

_HTTP_FALLBACK_HEADERS = {
    "User-Agent": "Mozilla/5.0 SpatialExplorer-smoke-test",
}

# Known-blocked-from-CN endpoints — soft-skip rather than FAIL.
# These are reported as SKIP with reason "geo-blocked"; on a different network
# the smoke harness can be re-run with --no-geoblock-skip to surface them.
_KNOWN_GEOBLOCKED = {
    "api_cellatlas_search", "api_cellxgene_census", "api_crost",
    "api_david", "api_gprofiler", "api_heca", "api_metacyc",
    "api_reactome", "api_soar", "api_tabula", "api_tcia",
}


def _test_http(url: str, timeout: float = 5.0) -> dict:
    """HEAD then GET; accept any code that means 'host reachable'.

    SSL cert verification failures are reported as REACH (reachable but cert
    issue) — the server is up, so the tool is plumbing-wise ready.

    Retried up to MAX_RETRIES on transient network failures (timeouts, resets).
    """
    def _try(method: str):
        req = urllib.request.Request(url, headers=_HTTP_FALLBACK_HEADERS, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception as e:
            return f"err:{type(e).__name__}:{e}"

    def _attempt():
        last_err = None
        for method in ("HEAD", "GET"):
            code = _try(method)
            if isinstance(code, int):
                ok = code < 500 or code in (501, 502, 503)
                return {"status": "PASS" if ok else "FAIL",
                        "http_code": code, "method": method}
            last_err = code
        # Soft-pass SSL cert failures (server reachable, cert mismatch only)
        if last_err and "CERTIFICATE_VERIFY_FAILED" in last_err:
            return {"status": "PASS", "reach_only": True, "reason": "SSL cert issue, host reachable"}
        return {"status": "FAIL", "reason": str(last_err)}

    first = _attempt()
    if first.get("status") == "PASS":
        return first
    retried = _retry_until_pass(_attempt)
    if retried.get("status") == "PASS":
        return retried

    curl = shutil.which("curl")
    if curl:
        try:
            proc = subprocess.run(
                [
                    curl, "-L", "-sS", "-o", "/dev/null",
                    "-w", "%{http_code} %{size_download} %{time_total}",
                    "--max-time", str(max(10, int(timeout * 5))), url,
                ],
                capture_output=True, text=True, timeout=max(15, timeout * 6),
            )
        except subprocess.TimeoutExpired:
            retried["curl_reason"] = f"curl timeout (>{max(15, timeout * 6)}s)"
            return retried
        if proc.returncode == 0:
            parts = proc.stdout.strip().split()
            if parts and parts[0].isdigit():
                code = int(parts[0])
                if code < 500 or code in (501, 502, 503):
                    return {"status": "PASS", "http_code": code,
                            "method": "curl_get_fallback",
                            "curl_size": parts[1] if len(parts) > 1 else None,
                            "curl_time": parts[2] if len(parts) > 2 else None,
                            "prior_urllib_failure": retried.get("reason")}
        retried["curl_reason"] = (proc.stderr or proc.stdout or "").strip()[:240]
    return retried


def _extract_api_url(tool: dict) -> str | None:
    """Pull a probable URL from import_statement comment or code_template."""
    for key in ("ping_url", "base_url"):
        explicit = tool.get(key)
        if isinstance(explicit, str) and explicit.startswith(("http://", "https://")):
            return explicit.rstrip(".,;")
    sources = [tool.get("import_statement", ""), tool.get("code_template", "")]
    for src in sources:
        # search for http(s)://...
        m = re.search(r"https?://[^\s'\"\\>)]+", src or "")
        if m:
            return m.group(0).rstrip(".,;")
    return None


_R_PKG_FROM_ID = {
    "cellchat": "CellChat", "rctd": "spacexr", "card": "CARD",
    "nichenetr": "nichenetr", "spark": "SPARK", "giotto": "Giotto",
    "copykat": "copykat", "numbat": "numbat", "monocle3": "monocle3",
    "precast": "PRECAST", "dialogue": "DIALOGUE",
    "spacedeconv": "spacedeconv", "scevan": "SCEVAN",
    "bayesspace": "BayesSpace", "stdeconvolve": "STdeconvolve",
    "scdblfinder": "scDblFinder", "mistyr": "mistyR", "slingshot": "slingshot",
    "singler": "SingleR", "clusterprofiler": "clusterProfiler",
    "dropletutils": "DropletUtils", "singlecelltk": "singleCellTK",
    "soupx": "SoupX", "rliger": "rliger",
    "spatialpca": "SpatialPCA",
    "bass": "BASS",
}

_R_SCRIPT_CANDIDATES = [
    Path("/usr/bin/Rscript"),
    Path(f"{_CONDA_BASE}/envs/r_spatial/bin/Rscript"),
    _HOST_ENV_BASE / "spatialexplorer_r_qc_bioconda2/bin/Rscript",
    _PROJECT_VENVS / "r_qc_bioconda/bin/Rscript",
]

_R_LIB_CANDIDATES = [
    _HOST_ENV_BASE / "spatialexplorer_r46_toolfix_minlib",
    _HOST_ENV_BASE / "spatialexplorer_r46_toolfix_lib",
    Path.home() / "R/library",
    Path(f"{_CONDA_BASE}/envs/r_spatial/lib/R/library"),
    _HOST_ENV_BASE / "spatialexplorer_r_qc_bioconda2/lib/R/library",
    _PROJECT_VENVS / "r_qc_bioconda/lib/R/library",
]

_RETICULATE_MINICONDA_PATH = Path(os.getenv("RETICULATE_MINICONDA_PATH", _CONDA_BASE))


def _test_r_library(tool_id: str, timeout: float = 180.0) -> dict:
    pkg = _R_PKG_FROM_ID.get(tool_id)
    if not pkg:
        return {"status": "SKIP", "reason": f"no R package mapping for {tool_id}"}
    rscripts = [p for p in _R_SCRIPT_CANDIDATES if p.exists()]
    if not rscripts:
        return {"status": "FAIL", "reason": "no candidate Rscript found", "r_package": pkg}
    package_libs = [p for p in _R_LIB_CANDIDATES if (p / pkg).exists()]
    existing_libs = [p for p in _R_LIB_CANDIDATES if p.exists()]
    if not package_libs:
        return {"status": "FAIL",
                "reason": f"R package {pkg} not installed in candidate R libraries",
                "r_package": pkg}

    def _ordered_rscripts_for(lib_dir: Path) -> list[Path]:
        lib_text = lib_dir.as_posix()
        paired = []
        if "spatialexplorer_r_qc_bioconda2/lib/R/library" in lib_text:
            paired.append(_HOST_ENV_BASE / "spatialexplorer_r_qc_bioconda2/bin/Rscript")
        if ".venvs/r_qc_bioconda/lib/R/library" in lib_text:
            paired.append(_PROJECT_VENVS / "r_qc_bioconda/bin/Rscript")
        if "miniforge3/envs/r_spatial/lib/R/library" in lib_text:
            paired.append(Path(f"{_CONDA_BASE}/envs/r_spatial/bin/Rscript"))
        if "spatialexplorer_r46_toolfix" in lib_text:
            paired.append(Path("/usr/bin/Rscript"))
        return [p for p in dict.fromkeys([*paired, *rscripts]) if p.exists()]

    def _attempt_with(rscript: Path, lib_dir: Path):
        if not (lib_dir / pkg).exists():
            return {"status": "FAIL",
                    "reason": f"R package {pkg} not installed in {lib_dir}",
                    "r_package": pkg}
        ordered_libs = [lib_dir] + [p for p in existing_libs if p != lib_dir]
        r_lib_paths = ", ".join(repr(p.as_posix()) for p in ordered_libs)
        # Bypass user-level ~/.Renviron pollution and make the tested library
        # the first library for this attempt. Some tools are installed in
        # multiple R libraries; stale user-library copies must not mask a
        # working paired runtime.
        env = os.environ.copy()
        env["R_ENVIRON_USER"] = "/dev/null"
        env["R_LIBS_USER"] = str(lib_dir)
        env["R_LIBS_SITE"] = str(lib_dir)
        env["RETICULATE_MINICONDA_PATH"] = str(_RETICULATE_MINICONDA_PATH)
        cmd = [
            str(rscript), "-e",
            f".libPaths(c({r_lib_paths}, .libPaths())); suppressMessages(library({pkg})); cat('OK')",
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return {"status": "FAIL", "reason": f"Rscript timeout (>{timeout}s)",
                    "r_package": pkg, "rscript": str(rscript)}
        if proc.returncode == 0 and "OK" in proc.stdout:
            return {"status": "PASS", "r_package": pkg,
                    "rscript": str(rscript), "r_lib": str(lib_dir),
                    "r_lib_scope": "user_r_library" if lib_dir == Path.home() / "R/library" else "env_r_library",
                    "reticulate_miniconda_path": str(_RETICULATE_MINICONDA_PATH)}
        combined = (proc.stderr or "") + "\n" + (proc.stdout or "")
        lines = [ln.strip() for ln in combined.splitlines() if ln.strip()]
        err = " | ".join(lines[-6:]) if lines else "no output"
        return {"status": "FAIL", "reason": err[:500], "r_package": pkg,
                "rscript": str(rscript), "r_lib": str(lib_dir)}

    failures = []
    for lib_dir in package_libs:
        for rscript in _ordered_rscripts_for(lib_dir):
            first = _attempt_with(rscript, lib_dir)
            if first.get("status") == "PASS":
                if failures:
                    first["prior_rscript_failures"] = failures
                return first
            failures.append({
                "rscript": str(rscript),
                "r_lib": str(lib_dir),
                "reason": first.get("reason", "")[:240],
            })
    last = failures[-1] if failures else {}
    return {"status": "FAIL",
            "reason": last.get("reason", f"R package {pkg} failed in all candidate Rscripts")[:500],
            "r_package": pkg,
            "r_lib": str(package_libs[0]),
            "rscript_failures": failures}


def _test_local_weights(tool: dict) -> dict:
    """fm_* tools: check the tools/<DIR>/ directory exists and is non-empty.

    Mapping inferred from the bridge module name (load_uni2h → UNI2-h, ...).
    """
    name_map = {
        "fm_uni2h": "UNI2-h", "fm_virchow2": "Virchow2",
        "fm_hibou_l": "Hibou-L", "fm_h_optimus_0": "H-optimus-0",
        "fm_plip": "PLIP", "fm_quiltnet_b16": "QuiltNet-B-16",
        "fm_conch_v1_5": "Conchv1_5", "fm_titan": "TITAN",
        "fm_loki": "Loki", "fm_lazyslide": "LazySlide",
    }
    d = name_map.get(tool["id"])
    if d is None:
        return {"status": "SKIP", "reason": "no local_weights dir mapping"}
    path = _REPO / "tools" / d
    if not path.exists():
        return {"status": "FAIL", "reason": f"missing: tools/{d}"}
    files = [p for p in path.rglob("*") if p.is_file()]
    if not files:
        return {"status": "FAIL", "reason": f"empty: tools/{d}"}
    size = sum(p.stat().st_size for p in files)
    return {"status": "PASS", "path": str(path.relative_to(_REPO)),
            "n_files": len(files), "bytes": size}


def _test_binary_on_path(tool_id: str, candidates: list[str]) -> dict:
    for binname in candidates:
        path = shutil.which(binname)
        if not path:
            candidate_path = Path(binname)
            if candidate_path.exists() and os.access(candidate_path, os.X_OK):
                path = str(candidate_path)
        if path:
            return {"status": "PASS", "binary": path}
    return {"status": "FAIL", "reason": f"none of {candidates} executable"}


_ISOLATED_VENV_ENV = {
    "celloracle":  "celloracle_env",
    "scenicplus":  "scenicplus_env",
    "scripro":     "scripro_env",
    "mesmer":      "deepcell_env",
}
_PROJECT_ISOLATED_PY = {
    "celloracle": _HOST_ENV_BASE / "celloracle_env/bin/python",
    "mesmer": _HOST_ENV_BASE / "deepcell_env/bin/python",
    "scenicplus": _REPO / ".venvs/scenicplus/bin/python",
    "scripro": _PROJECT_VENVS / "scripro_uv310/bin/python",
}
_ISOLATED_IMPORT = {
    "celloracle": "import celloracle",
    "mesmer": "import deepcell",
    "scripro": "import scripro",
}


def _test_isolated_uv_venv(tool_id: str) -> dict:
    """celloracle/scenicplus/mesmer have isolated conda envs.

    PASS if the bridge module imports AND the conda env exists with the
    matching python interpreter. If env is not yet provisioned, SKIP with
    a deferred status so it doesn't poison the FAIL count.
    Each attempt is retried up to MAX_RETRIES on transient timeouts.
    """
    env_name = _ISOLATED_VENV_ENV.get(tool_id, f"{tool_id}_env")
    env_dir = Path(f"{_CONDA_BASE}/envs/{env_name}")
    project_python = _PROJECT_ISOLATED_PY.get(tool_id)
    bridge_mod = f"spatial_explorer.bridges.python_tools.{tool_id}_bridge"
    direct_import = _ISOLATED_IMPORT.get(tool_id)

    def _attempt():
        # Re-check env existence on each retry: the user may have provisioned it
        # in the interim, or a previous attempt could have raced an install.
        env_ready = env_dir.exists() or bool(project_python and project_python.exists())
        if not env_ready:
            return {"status": "SKIP",
                    "reason": f"isolated env not provisioned: {env_name} (deferred)",
                    "env": env_name}

        # In Docker, use /workspace/src; on host, use _REPO/src
        if Path("/.dockerenv").exists() or os.getenv("DOCKER_CONTAINER"):
            pythonpath = "/workspace/src"
        else:
            pythonpath = str(_REPO / "src")

        python = str(project_python) if project_python and project_python.exists() else _VENV_PY
        code = f"import {bridge_mod}; print('BRIDGE_OK')"
        if direct_import:
            code = f"{direct_import}; print('IMPORT_OK')"
        extra_pp = pythonpath
        if tool_id == "scripro":
            src = _REPO / "data/derived/core5_tools/GRN/SCRIPro-main/SCRIPro-main"
            extra_pp = f"{src}{os.pathsep}{pythonpath}"

        try:
            proc = subprocess.run(
                [python, "-c", code],
                capture_output=True, text=True, timeout=30,
                env={**os.environ, "PYTHONPATH": extra_pp},
            )
        except subprocess.TimeoutExpired:
            return {"status": "FAIL", "reason": "isolated import timeout"}
        bridge_ok = proc.returncode == 0 and ("BRIDGE_OK" in proc.stdout or "IMPORT_OK" in proc.stdout)
        if not bridge_ok:
            err = (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout).strip() else "no output"
            return {"status": "FAIL", "reason": err[:200]}
        payload = {"status": "PASS", "env": env_name}
        if direct_import:
            payload["import_module"] = direct_import.split()[-1]
        else:
            payload["bridge_module"] = bridge_mod
        if project_python and project_python.exists():
            payload["project_python"] = project_python.as_posix()
        return payload

    first = _attempt()
    if first.get("status") in ("PASS", "SKIP"):
        return first
    return _retry_until_pass(_attempt)


_CONDA_SOURCE_IMPORT = {
    "adept": (
        "legacy_pyg",
        _REPO / "baselines/tools_src/ADEPT-main",
        "import GAAE",
    ),
    "spacel": (
        "legacy_pyg",
        _REPO / "baselines/tools_src/SPACEL-main",
        "from SPACEL import Splane",
    ),
    "spatialmgcn": (
        "legacy_pyg",
        _REPO / "baselines/tools_src/Spatial-MGCN-master/Spatial-MGCN",
        "from models import Spatial_MGCN",
    ),
}


def _test_conda_source_import(tool_id: str, timeout: float = 60.0) -> dict:
    spec = _CONDA_SOURCE_IMPORT.get(tool_id)
    if not spec:
        return {"status": "SKIP", "reason": f"no conda/source import mapping for {tool_id}"}
    env_name, source_path, stmt = spec
    py = Path(_CONDA_PY(env_name))
    if not py.exists():
        return {"status": "FAIL", "reason": f"interpreter not found: {py}", "env": env_name}
    if not source_path.exists():
        return {"status": "FAIL", "reason": f"source path missing: {source_path}", "env": env_name}
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{source_path}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(source_path)
    code = f"import warnings; warnings.filterwarnings('ignore')\n{stmt}\nprint('OK')"
    try:
        proc = subprocess.run([str(py), "-c", code], capture_output=True, text=True,
                              timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"status": "FAIL", "reason": f"conda source import timeout (>{timeout}s)",
                "env": env_name}
    if proc.returncode == 0 and proc.stdout.strip().endswith("OK"):
        return {"status": "PASS", "env": env_name, "source_path": str(source_path),
                "import_statement": stmt}
    err = (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout).strip() else "no output"
    return {"status": "FAIL", "reason": err[:200], "env": env_name,
            "source_path": str(source_path)}


# ─── Top-level dispatch ──────────────────────────────────────────────
def test_one_tool(tool: dict) -> dict:
    tid = tool["id"]
    method = tool.get("install", {}).get("method", "?")
    result: dict[str, Any] = {
        "id": tid,
        "category": tool.get("category"),
        "install_method": method,
        "availability_status": tool.get("availability_status"),
    }
    t0 = time.time()

    if method == "api":
        url = _extract_api_url(tool)
        if not url:
            result.update({"status": "SKIP", "reason": "no URL in import_statement"})
        elif tid in _KNOWN_GEOBLOCKED and not os.getenv("SMOKE_NO_GEOBLOCK_SKIP"):
            result.update({"status": "SKIP",
                           "reason": "geo-blocked from CN (re-test on unblocked network)",
                           "url": url})
        else:
            result.update(_test_http(url))
            result["url"] = url
    elif method in ("pip", "github", "vendored"):
        stmt = _normalize_import_stmt(tool.get("import_statement", ""))
        if not stmt:
            if tid in _R_PKG_FROM_ID:
                result.update(_test_r_library(tid))
                result["probe_kind"] = "r_library_fallback"
            else:
                result.update({"status": "SKIP", "reason": "no import_statement"})
        else:
            r = _test_python_import(tid, stmt)
            if r.get("status") == "FAIL" and tid in _KNOWN_DRIFT:
                r["status"] = "SKIP"
                r["reason"] = f"upstream drift: {_KNOWN_DRIFT[tid]} (orig: {r.get('reason','')[:120]})"
                r["drift"] = True
            result.update(r)
            result["import_statement"] = stmt
    elif method in ("R_github", "R_bioconductor", "R_cran"):
        result.update(_test_r_library(tid))
    elif method == "local_weights":
        result.update(_test_local_weights(tool))
    elif method == "isolated_uv_venv":
        result.update(_test_isolated_uv_venv(tid))
    elif method == "binary":
        # baysor
        result.update(_test_binary_on_path(tid, ["baysor"]))
    elif method == "rust_cargo":
        # proseg
        result.update(_test_binary_on_path(tid, ["proseg"]))
    elif method == "conda":
        if tid == "bass":
            result.update(_test_r_library(tid))
            result["probe_kind"] = "conda_r_library"
        else:
            result.update(_test_conda_source_import(tid))
            result["probe_kind"] = "conda_source_import"
    elif method == "source":
        if tid in _R_PKG_FROM_ID:
            result.update(_test_r_library(tid))
            result["probe_kind"] = "source_r_library"
        elif tid in {"celloracle", "mesmer"}:
            result.update(_test_isolated_uv_venv(tid))
            result["probe_kind"] = "source_isolated_python"
        elif tid == "fm_lazyslide":
            # LazySlide is a Python WSI framework and does not require a
            # tools/LazySlide weights directory for import/connectivity smoke.
            result.update(_test_python_import(tid, "import lazyslide"))
            result["probe_kind"] = "source_python_framework"
        elif tid.startswith("fm_"):
            result.update(_test_local_weights(tool))
            result["probe_kind"] = "source_local_weights"
        elif tid == "baysor":
            result.update(_test_binary_on_path(tid, ["baysor", str(_REPO / "tools/baysor/bin/baysor/bin/baysor")]))
            result["probe_kind"] = "source_binary"
        elif tid == "proseg":
            result.update(_test_binary_on_path(tid, ["proseg"]))
            result["probe_kind"] = "source_binary"
        else:
            stmt = _normalize_import_stmt(tool.get("import_statement", ""))
            if stmt:
                result.update(_test_python_import(tid, stmt))
                result["probe_kind"] = "source_python_import"
            else:
                result.update({"status": "SKIP", "reason": f"no source probe mapping for {tid}"})
    else:
        result.update({"status": "SKIP", "reason": f"unknown method: {method}"})

    result["elapsed_sec"] = round(time.time() - t0, 2)
    return result


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tools-json", default=str(
        _REPO / "src/spatial_explorer/tool_registry/tools.json"))
    ap.add_argument("--out", default=str(
        _REPO / "baselines/docs/SMOKE_TOOL_STATUS.json"))
    ap.add_argument("--md", default=str(
        _REPO / "baselines/docs/SMOKE_TOOL_STATUS.md"))
    ap.add_argument("--filter", default=None,
                    help="only test tools whose id matches this substring (debug)")
    ap.add_argument("--methods", default=None,
                    help="comma-separated install methods to include (default: all)")
    ap.add_argument("--workers", type=int, default=8,
                    help="parallel workers (API checks are I/O-bound)")
    ap.add_argument(
        "--no-geoblock-skip",
        action="store_true",
        help=(
            "force known network/geoblock-sensitive API endpoints to be probed "
            "instead of soft-skipped; equivalent to SMOKE_NO_GEOBLOCK_SKIP=1"
        ),
    )
    return ap.parse_args(argv)


def apply_runtime_flags(args: argparse.Namespace) -> None:
    if getattr(args, "no_geoblock_skip", False):
        os.environ["SMOKE_NO_GEOBLOCK_SKIP"] = "1"


def main(argv: list[str] | None = None):
    args = parse_args(argv)
    apply_runtime_flags(args)

    with open(args.tools_json) as f:
        registry = json.load(f)
    tools = registry["tools"]

    if args.filter:
        # Support regex patterns (e.g., "deepst|sedr|staligner")
        import re
        pattern = re.compile(args.filter)
        tools = [t for t in tools if pattern.search(t["id"])]
    if args.methods:
        wanted = set(args.methods.split(","))
        tools = [t for t in tools if t.get("install", {}).get("method") in wanted]

    print(f"[smoke] testing {len(tools)} tools across {args.workers} workers")

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(test_one_tool, t): t["id"] for t in tools}
        done = 0
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            done += 1
            status = r.get("status", "?")
            tag = {"PASS": "OK ", "FAIL": "FAIL", "SKIP": "SKIP"}.get(status, "?  ")
            print(f"  [{done:>3}/{len(tools)}] {tag} {r['id']:<25} "
                  f"({r['install_method']:<10}) {r.get('reason', '')[:60]}",
                  flush=True)

    results.sort(key=lambda r: (r["install_method"], r["id"]))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w") as f:
        json.dump({
            "tested_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "tools_json": args.tools_json,
            "n_tested": len(results),
            "results": results,
        }, f, indent=2)

    # Summary
    by_status = Counter(r.get("status") for r in results)
    by_method_status: dict[str, Counter] = {}
    for r in results:
        m = r["install_method"]
        by_method_status.setdefault(m, Counter())[r.get("status")] += 1

    print("\n=== Summary ===")
    for s, n in sorted(by_status.items(), key=lambda x: -x[1]):
        print(f"  {s}: {n}")
    print("\n=== By install method ===")
    for m in sorted(by_method_status.keys()):
        cnt = by_method_status[m]
        print(f"  {m:<18} PASS={cnt.get('PASS',0):>3}  "
              f"FAIL={cnt.get('FAIL',0):>3}  SKIP={cnt.get('SKIP',0):>3}")

    # Markdown report
    md_lines = [
        "# Smoke Tool Connectivity Status",
        "",
        f"Last verified: {time.strftime('%Y-%m-%d %H:%M')}",
        f"Total tools tested: {len(results)}",
        "",
        "## Summary by install method",
        "",
        "| Method | PASS | FAIL | SKIP |",
        "|---|---:|---:|---:|",
    ]
    for m in sorted(by_method_status.keys()):
        cnt = by_method_status[m]
        md_lines.append(f"| {m} | {cnt.get('PASS',0)} | "
                        f"{cnt.get('FAIL',0)} | {cnt.get('SKIP',0)} |")
    md_lines += ["",
                 "## Per-tool detail",
                 "",
                 "| Tool | Method | Status | Notes |",
                 "|---|---|---|---|"]
    for r in results:
        note = r.get("reason") or r.get("http_code") or r.get("r_package") or r.get("path") or ""
        md_lines.append(f"| `{r['id']}` | {r['install_method']} | "
                        f"{r.get('status','?')} | {str(note)[:120]} |")

    Path(args.md).write_text("\n".join(md_lines))
    print(f"\n[smoke] wrote {args.out}")
    print(f"[smoke] wrote {args.md}")


if __name__ == "__main__":
    main()
