"""Generic R bridge for SpatialExplorer.

Provides a thin wrapper around `Rscript` subprocess invocation with
uniform input/output handling via TSV/JSON/RDS files.

Contract (never raises):
- Every public function returns a dict with `status` key ("ok" | "fail" | "skip").
- No function raises. Internal errors are caught and returned as status="fail".

Env assumptions:
- `Rscript` in PATH (from system R 4.4 or r_env conda)
- Needed R packages installed (BiocManager / devtools::install_github)
- r_env activation handled by caller via R_LIBS_USER env var or shell prelude

Bridge script pattern:
    1. Python side: write AnnData → h5ad/TSV + JSON params to tmp dir
    2. R side: Rscript runs a one-shot script, reads inputs, computes, writes output TSV/JSON
    3. Python side: read output, clean up, return as dict
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

R_BIN = os.environ.get("SPATIAL_EXPLORER_RSCRIPT", "Rscript")
R_LIBS_USER = os.environ.get("R_LIBS_USER", "")
BRIDGE_TIMEOUT_DEFAULT = 600  # 10 minutes per R call


def rscript_available() -> bool:
    """Quick check whether Rscript is on PATH."""
    return shutil.which(R_BIN) is not None


def run_rscript(
    script_body: str,
    inputs: dict[str, Any] | None = None,
    timeout_sec: int = BRIDGE_TIMEOUT_DEFAULT,
    cwd: str | Path | None = None,
) -> dict[str, Any]:
    """Run an R script with JSON input/output plumbing.

    Args:
        script_body: R code as string. The script can reference two special
            files set via env vars: `SE_INPUT_JSON` (reads dict of inputs) and
            `SE_OUTPUT_JSON` (writes dict of outputs).
        inputs: Dict to be serialized as JSON and passed to the R script.
        timeout_sec: Kill R process after this many seconds.
        cwd: Working directory for Rscript.

    Returns:
        dict with keys:
            - status: "ok" | "fail" | "skip"
            - result: output dict from R (if status == "ok")
            - error: error message (if status != "ok")
            - stdout / stderr: captured R output
    """
    if not rscript_available():
        return {
            "status": "skip",
            "error": f"Rscript not found in PATH (SPATIAL_EXPLORER_RSCRIPT={R_BIN}). R tool unavailable in this env.",
            "result": None,
        }

    tmp = Path(tempfile.mkdtemp(prefix="se_r_bridge_"))
    input_path = tmp / "input.json"
    output_path = tmp / "output.json"
    script_path = tmp / "script.R"

    try:
        input_path.write_text(json.dumps(inputs or {}, default=str))
        script_path.write_text(script_body)

        env = os.environ.copy()
        env["SE_INPUT_JSON"] = str(input_path)
        env["SE_OUTPUT_JSON"] = str(output_path)
        if R_LIBS_USER:
            env["R_LIBS_USER"] = R_LIBS_USER

        proc = subprocess.run(
            [R_BIN, "--no-save", "--no-restore", "--quiet", str(script_path)],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=env,
            cwd=str(cwd) if cwd else str(tmp),
            check=False,
        )

        stdout, stderr = proc.stdout or "", proc.stderr or ""

        if proc.returncode != 0:
            return {
                "status": "fail",
                "error": f"Rscript exit {proc.returncode}: {stderr[-500:]}",
                "result": None,
                "stdout": stdout[-2000:],
                "stderr": stderr[-2000:],
            }

        if output_path.exists():
            try:
                result = json.loads(output_path.read_text())
            except json.JSONDecodeError as e:
                return {
                    "status": "fail",
                    "error": f"R output not valid JSON: {e}",
                    "result": None,
                    "stdout": stdout[-1000:],
                    "stderr": stderr[-1000:],
                }
        else:
            result = {"_note": "R did not write SE_OUTPUT_JSON"}

        return {
            "status": "ok",
            "result": result,
            "stdout": stdout[-1000:],
            "stderr": stderr[-1000:],
        }

    except subprocess.TimeoutExpired:
        return {"status": "fail", "error": f"R timeout after {timeout_sec}s", "result": None}
    except Exception as e:
        return {"status": "fail", "error": f"{type(e).__name__}: {str(e)[:300]}", "result": None}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_r_package(pkg: str) -> dict[str, Any]:
    """Quick health check: does `library(pkg)` succeed inside R?"""
    return run_rscript(
        f'''
tryCatch({{
  suppressMessages(library({pkg}))
  ver <- tryCatch(as.character(packageVersion("{pkg}")), error=function(e) "unknown")
  out <- list(loaded=TRUE, version=ver)
}}, error=function(e) {{
  out <<- list(loaded=FALSE, error=conditionMessage(e))
}})
out_json <- jsonlite::toJSON(out, auto_unbox=TRUE, null="null")
writeLines(out_json, Sys.getenv("SE_OUTPUT_JSON"))
''',
        timeout_sec=30,
    )
