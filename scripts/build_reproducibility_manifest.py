#!/usr/bin/env python
"""Capture a reproducibility manifest for the entire baseline stack.

For each conda env on the host (and the spatial-explorer venv):
  - dump `conda list --explicit` to baselines/envs/locks/<env>.lock.txt
  - dump pip freeze to baselines/envs/locks/<env>.pip.txt
  - compute SHA256 of the env yml + lock files

Plus:
  - capture host OS / kernel / CUDA version / docker version
  - compute SHA256 of all Dockerfile.* and docker-compose.yml
  - write everything to baselines/docs/REPRODUCIBILITY_MANIFEST.json

This is what gets stored alongside the Pre-registration to prove
"the exact stack that produced these smoke results".
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ENVS_DIR = REPO / "baselines/envs"
LOCKS_DIR = ENVS_DIR / "locks"
LOCKS_DIR.mkdir(parents=True, exist_ok=True)
DOCKER_DIR = REPO / "baselines/docker"
OUT_DIR = REPO / "baselines/docs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CONDA_BASE = "/home/indulge/miniforge3"
HOST_VENV_PY = "/home/indulge/envs/spatial-explorer/bin/python"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def run(cmd: list[str], **kw) -> str:
    try:
        return subprocess.check_output(cmd, text=True, **kw).strip()
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        return f"<error: {e}>"


def lock_conda_env(env_name: str) -> dict:
    """Capture explicit + pip locks for a conda env."""
    info: dict = {"env": env_name}
    env_prefix = f"{CONDA_BASE}/envs/{env_name}"
    if not Path(env_prefix).exists():
        info["status"] = "missing"
        return info

    # conda explicit lock
    explicit_path = LOCKS_DIR / f"{env_name}.conda-explicit.txt"
    explicit = run([f"{CONDA_BASE}/bin/conda", "list", "-p", env_prefix, "--explicit"])
    explicit_path.write_text(explicit + "\n")
    info["conda_explicit_path"] = str(explicit_path.relative_to(REPO))
    info["conda_explicit_sha256"] = sha256_file(explicit_path)
    info["conda_pkg_count"] = sum(1 for l in explicit.splitlines() if l and not l.startswith("#"))

    # pip freeze
    pip_path = LOCKS_DIR / f"{env_name}.pip.txt"
    pip = run([f"{env_prefix}/bin/pip", "freeze"])
    pip_path.write_text(pip + "\n")
    info["pip_freeze_path"] = str(pip_path.relative_to(REPO))
    info["pip_freeze_sha256"] = sha256_file(pip_path)
    info["pip_pkg_count"] = sum(1 for l in pip.splitlines() if l.strip() and not l.startswith("#"))

    # yml hash (if exists)
    candidates = [ENVS_DIR / f"{env_name}.yml",
                  ENVS_DIR / f"{env_name.replace('_env', '')}.yml"]
    for c in candidates:
        if c.exists():
            info["yml_path"] = str(c.relative_to(REPO))
            info["yml_sha256"] = sha256_file(c)
            break

    info["status"] = "locked"
    return info


def lock_host_venv() -> dict:
    """Capture pip freeze of the spatial-explorer host venv."""
    if not Path(HOST_VENV_PY).exists():
        return {"env": "spatial-explorer", "status": "missing"}
    pip_path = LOCKS_DIR / "spatial-explorer.pip.txt"
    pip = run([HOST_VENV_PY, "-m", "pip", "freeze"])
    pip_path.write_text(pip + "\n")
    return {
        "env": "spatial-explorer",
        "status": "locked",
        "pip_freeze_path": str(pip_path.relative_to(REPO)),
        "pip_freeze_sha256": sha256_file(pip_path),
        "pip_pkg_count": sum(1 for l in pip.splitlines() if l.strip()),
    }


def hash_docker_files() -> dict:
    """Hash every Dockerfile + docker-compose.yml."""
    out = {}
    for f in sorted(DOCKER_DIR.glob("Dockerfile*")):
        out[f.name] = sha256_file(f)
    compose = DOCKER_DIR / "docker-compose.yml"
    if compose.exists():
        out["docker-compose.yml"] = sha256_file(compose)
    return out


def capture_host_info() -> dict:
    info = {
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "uname": run(["uname", "-a"]),
        "docker_version": run(["docker", "--version"]),
        "nvidia_smi_version": run(["bash", "-c",
                                   "nvidia-smi --query-gpu=driver_version --format=csv,noheader 2>/dev/null | head -1"]),
        "wsl_version": os.environ.get("WSL_DISTRO_NAME", "n/a"),
    }
    return info


def main() -> None:
    print("[manifest] capturing host info...")
    host_info = capture_host_info()

    # Detect git status (project root might be /mnt/f/SpatialExplorer not Standalone)
    git_sha = run(["git", "-C", str(REPO), "rev-parse", "HEAD"])
    git_branch = run(["git", "-C", str(REPO), "rev-parse", "--abbrev-ref", "HEAD"])
    git_dirty = bool(run(["git", "-C", str(REPO), "status", "--porcelain"]))

    print("[manifest] hashing docker files...")
    docker_hashes = hash_docker_files()

    print("[manifest] locking conda envs...")
    conda_envs = sorted([d.name for d in Path(f"{CONDA_BASE}/envs").iterdir() if d.is_dir()])
    env_locks = []
    for env in conda_envs:
        print(f"  - {env}")
        env_locks.append(lock_conda_env(env))

    print("[manifest] locking spatial-explorer venv...")
    venv_lock = lock_host_venv()

    # Tool count from registry
    tools = json.loads((REPO / "src/spatial_explorer/tool_registry/tools.json").read_text())["tools"]
    tools_sha = sha256_file(REPO / "src/spatial_explorer/tool_registry/tools.json")

    # Smoke status (latest)
    smoke_path = OUT_DIR / "SMOKE_TOOL_STATUS.json"
    smoke_summary = {}
    if smoke_path.exists():
        smoke = json.loads(smoke_path.read_text())
        results = smoke.get("results", [])
        counts: dict[str, int] = {"PASS": 0, "FAIL": 0, "SKIP": 0}
        for r in results:
            counts[r.get("status", "FAIL")] = counts.get(r.get("status", "FAIL"), 0) + 1
        smoke_summary = {
            "tested_at": smoke.get("tested_at"),
            "n_tested": smoke.get("n_tested"),
            "counts": counts,
        }

    manifest = {
        "generated_at": dt.datetime.now(dt.UTC).isoformat() + "Z",
        "git": {
            "sha": git_sha,
            "branch": git_branch,
            "dirty": git_dirty,
        },
        "host": host_info,
        "registry": {
            "tools_json_path": "src/spatial_explorer/tool_registry/tools.json",
            "tools_json_sha256": tools_sha,
            "tool_count": len(tools),
        },
        "docker_files": docker_hashes,
        "envs": [venv_lock] + env_locks,
        "smoke_summary": smoke_summary,
    }

    out_path = OUT_DIR / "REPRODUCIBILITY_MANIFEST.json"
    out_path.write_text(json.dumps(manifest, indent=2))
    print(f"[manifest] wrote {out_path}")
    print(f"[manifest] {len(env_locks) + 1} env locks, {len(docker_hashes)} docker files")


if __name__ == "__main__":
    main()
