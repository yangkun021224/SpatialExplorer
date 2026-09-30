"""Where the external environments live.

The code used to name them by absolute path under the home directory of the machine that ran the baseline. Every default is
now the same location relative to the current user's home, so that machine resolves exactly as before, and each one
can be overridden by an environment variable, so a reproduction can put the environments anywhere:

  SPATIAL_EXPLORER_ENVS_ROOT    uv venvs and R libraries        (default ~/envs)
  SPATIAL_EXPLORER_CONDA_ROOT   miniforge install               (default ~/miniforge3)
  SPATIAL_EXPLORER_CONDA        conda executable                (default <conda root>/bin/conda)
  SPATIAL_EXPLORER_HOST_PYTHON  the main analysis interpreter   (default <envs root>/spatial-explorer/bin/python)
"""
from __future__ import annotations

import os
from pathlib import Path


def _override(var: str) -> Path | None:
    value = os.environ.get(var, "").strip()
    return Path(value).expanduser() if value else None


def envs_root() -> Path:
    return _override("SPATIAL_EXPLORER_ENVS_ROOT") or Path.home() / "envs"


def conda_root() -> Path:
    return _override("SPATIAL_EXPLORER_CONDA_ROOT") or Path.home() / "miniforge3"


def conda_exe() -> Path:
    return _override("SPATIAL_EXPLORER_CONDA") or conda_root() / "bin" / "conda"


def host_python() -> Path:
    return _override("SPATIAL_EXPLORER_HOST_PYTHON") or envs_root() / "spatial-explorer" / "bin" / "python"


def env_path(*parts: str) -> Path:
    """A path inside the uv venv / R library root, e.g. env_path("celloracle_env", "bin", "python")."""
    return envs_root().joinpath(*parts)


def conda_env_path(name: str, *parts: str) -> Path:
    """A path inside a conda env, e.g. conda_env_path("r_spatial", "lib", "R", "library")."""
    return conda_root().joinpath("envs", name, *parts)
