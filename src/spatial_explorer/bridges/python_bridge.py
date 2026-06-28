"""Cross-env Python bridge.

Runs Python code in an isolated venv (e.g. celloracle_env, scenicplus_env,
deepcell_env) via subprocess, passing data through pickle/JSON tmp files.

Used when a tool requires a specific Python/torch version that conflicts
with the main `spatial-explorer` env.

Contract: never raises — returns {"status": ..., ...} dicts.
"""
from __future__ import annotations

import json
import os
import pickle
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

ENV_REGISTRY: dict[str, dict[str, str]] = {
    # Environment name -> {python_path: ..., activation: bash_snippet}
    # Populated by env_strategy during Stage 3e; reads SPATIAL_EXPLORER_ENV_ROOT
    # or defaults to ~/envs/<name>
}

ENV_ROOT_DEFAULT = Path(os.environ.get(
    "SPATIAL_EXPLORER_ENV_ROOT",
    str(Path.home() / "envs"),
))

BRIDGE_TIMEOUT_DEFAULT = 600  # 10 min


def _env_python(env_name: str) -> Path | None:
    """Resolve the python executable for a named isolated env."""
    # Check registry first
    spec = ENV_REGISTRY.get(env_name)
    if spec and "python_path" in spec:
        p = Path(spec["python_path"])
        if p.is_file():
            return p

    # Try default convention: ~/envs/<env_name>/bin/python
    candidate = ENV_ROOT_DEFAULT / env_name / "bin" / "python"
    if candidate.is_file():
        return candidate

    # Conda convention
    for conda_dir in ("/opt/conda/envs", str(Path.home() / "miniconda3/envs"),
                      str(Path.home() / "anaconda3/envs")):
        p = Path(conda_dir) / env_name / "bin" / "python"
        if p.is_file():
            return p

    return None


def run_in_env(
    env_name: str,
    script_body: str,
    inputs: dict[str, Any] | None = None,
    timeout_sec: int = BRIDGE_TIMEOUT_DEFAULT,
    use_pickle: bool = False,
) -> dict[str, Any]:
    """Run `script_body` in isolated env `env_name`.

    Args:
        env_name: Name of the isolated env (must resolve to a venv/conda env).
        script_body: Python code. Will be given access to:
            - SE_INPUT_JSON / SE_INPUT_PKL  (env var path)
            - SE_OUTPUT_JSON / SE_OUTPUT_PKL
        inputs: Passed as JSON (or pickle if use_pickle=True).
        timeout_sec: Kill subprocess after this many seconds.
        use_pickle: Use pickle for I/O (for AnnData objects).

    Returns:
        dict with status / result / error / stdout / stderr
    """
    python_bin = _env_python(env_name)
    if python_bin is None:
        return {
            "status": "skip",
            "error": f"Python env '{env_name}' not found on this host (checked ~/envs/ and /opt/conda/envs/). Tool unavailable.",
            "result": None,
        }

    tmp = Path(tempfile.mkdtemp(prefix=f"se_pybridge_{env_name}_"))
    script_path = tmp / "script.py"
    input_path = tmp / ("input.pkl" if use_pickle else "input.json")
    output_path = tmp / ("output.pkl" if use_pickle else "output.json")

    try:
        if use_pickle:
            input_path.write_bytes(pickle.dumps(inputs or {}))
        else:
            input_path.write_text(json.dumps(inputs or {}, default=str))
        script_path.write_text(script_body)

        env = os.environ.copy()
        if use_pickle:
            env["SE_INPUT_PKL"] = str(input_path)
            env["SE_OUTPUT_PKL"] = str(output_path)
        else:
            env["SE_INPUT_JSON"] = str(input_path)
            env["SE_OUTPUT_JSON"] = str(output_path)

        proc = subprocess.run(
            [str(python_bin), str(script_path)],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=env,
            cwd=str(tmp),
            check=False,
        )

        stdout, stderr = proc.stdout or "", proc.stderr or ""

        if proc.returncode != 0:
            return {
                "status": "fail",
                "error": f"Subprocess exit {proc.returncode}: {stderr[-500:]}",
                "result": None,
                "stdout": stdout[-2000:],
                "stderr": stderr[-2000:],
            }

        if output_path.exists():
            try:
                if use_pickle:
                    result = pickle.loads(output_path.read_bytes())
                else:
                    result = json.loads(output_path.read_text())
            except Exception as e:
                return {
                    "status": "fail",
                    "error": f"Failed to parse output: {e}",
                    "result": None,
                    "stdout": stdout[-1000:],
                    "stderr": stderr[-1000:],
                }
        else:
            result = {"_note": f"Script did not write output"}

        return {
            "status": "ok",
            "result": result,
            "stdout": stdout[-1000:],
            "stderr": stderr[-1000:],
        }

    except subprocess.TimeoutExpired:
        return {"status": "fail", "error": f"Timeout after {timeout_sec}s", "result": None}
    except Exception as e:
        return {"status": "fail", "error": f"{type(e).__name__}: {str(e)[:300]}", "result": None}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
