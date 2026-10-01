"""The external environments are found relative to the user's home or through environment variables, never by the
baseline machine's absolute home path, so a reproduction can place them anywhere (2026-09-30 freeze)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VARS = ("SPATIAL_EXPLORER_ENVS_ROOT", "SPATIAL_EXPLORER_CONDA_ROOT", "SPATIAL_EXPLORER_CONDA",
        "SPATIAL_EXPLORER_HOST_PYTHON")


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    for v in VARS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


# The scripts REPRODUCE.md tells a reproducer to run. Other scripts are development tools and may still assume the
# baseline machine's layout.
REPRO_SCRIPTS = ["scripts/run19_driver.py", "scripts/verify_run19.py", "scripts/headline_table.py",
                 "scripts/generate_predicted_visuals.py", *(f"scripts/optimization/{n}.py" for n in (
                     "o1_deconv_ensemble", "o2_svg_ensemble", "o3_sdd_consensus_eval", "sdd_deployed_path",
                     "celltype_member_scores", "headline_statistics", "leaderboard_position", "blind_selection_audit",
                     "adjudicate_nonvisium_delivery"))]


def test_no_absolute_machine_path_is_left_on_the_reproduction_path():
    files = [*(ROOT / "src").rglob("*.py"), ROOT / "run_agent.py", *(ROOT / s for s in REPRO_SCRIPTS),
             *(ROOT / "baselines" / "runners").glob("*.py")]   # the cross-env runners the pipeline starts
    assert all(f.is_file() for f in files)
    offenders = [f"{p.relative_to(ROOT)}:{i}" for p in files
                 for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
                 if "/home/indulge" in line or "/mnt/f/" in line]
    assert offenders == []


def test_defaults_follow_the_current_home(clean_env):
    from spatial_explorer import env_paths as ep
    home = clean_env
    assert ep.host_python() == home / "envs" / "spatial-explorer" / "bin" / "python"
    assert ep.conda_exe() == home / "miniforge3" / "bin" / "conda"
    assert ep.env_path("celloracle_env", "bin", "python") == home / "envs" / "celloracle_env" / "bin" / "python"
    assert ep.conda_env_path("r_spatial", "lib") == home / "miniforge3" / "envs" / "r_spatial" / "lib"


def test_each_variable_overrides_its_default(clean_env, monkeypatch, tmp_path):
    from spatial_explorer import env_paths as ep
    monkeypatch.setenv("SPATIAL_EXPLORER_ENVS_ROOT", str(tmp_path / "e"))
    monkeypatch.setenv("SPATIAL_EXPLORER_CONDA_ROOT", str(tmp_path / "c"))
    assert ep.env_path("x") == tmp_path / "e" / "x"
    assert ep.host_python() == tmp_path / "e" / "spatial-explorer" / "bin" / "python"
    assert ep.conda_exe() == tmp_path / "c" / "bin" / "conda"
    monkeypatch.setenv("SPATIAL_EXPLORER_HOST_PYTHON", "/opt/py/bin/python")
    monkeypatch.setenv("SPATIAL_EXPLORER_CONDA", "/opt/conda/bin/conda")
    assert ep.host_python() == Path("/opt/py/bin/python") and ep.conda_exe() == Path("/opt/conda/bin/conda")


@pytest.mark.parametrize("setting, expected", [
    ({}, "{home}/miniforge3/bin/conda"),
    ({"SPATIAL_EXPLORER_CONDA_ROOT": "/opt/mf"}, "/opt/mf/bin/conda"),
    ({"SPATIAL_EXPLORER_CONDA": "/opt/conda/bin/conda"}, "/opt/conda/bin/conda"),
])
def test_the_emitted_adept_command_finds_conda_when_it_runs(clean_env, monkeypatch, setting, expected):
    """The ADEPT cell is generated code: its command is evaluated here the way the kernel evaluates it."""
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    for k, v in setting.items():
        monkeypatch.setenv(k, v)
    src = AnalystAgent._adept_direct_template()
    cmd_src = re.search(r"_cmd = (\[.*?\n\])", src, re.S).group(1)
    cmd = eval(cmd_src, {"__builtins__": __builtins__}, {"_worker_path": "w.py"})   # noqa: S307
    assert cmd[0] == expected.format(home=clean_env) and cmd[1:4] == ["run", "-n", "legacy_pyg"]


def test_isolate_user_site_sets_the_variable_once_and_can_be_opted_out(monkeypatch):
    from spatial_explorer.env_paths import isolate_user_site
    monkeypatch.delenv("PYTHONNOUSERSITE", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_ALLOW_USER_SITE", raising=False)
    isolate_user_site()
    assert __import__("os").environ["PYTHONNOUSERSITE"] == "1"
    monkeypatch.setenv("PYTHONNOUSERSITE", "keep")             # an explicit setting is left alone
    isolate_user_site()
    assert __import__("os").environ["PYTHONNOUSERSITE"] == "keep"
    monkeypatch.delenv("PYTHONNOUSERSITE")
    monkeypatch.setenv("SPATIAL_EXPLORER_ALLOW_USER_SITE", "1")
    isolate_user_site()
    assert "PYTHONNOUSERSITE" not in __import__("os").environ


def test_run_agent_isolates_the_user_site_for_everything_it_starts(tmp_path):
    """The kernel and every cross-env tool inherit run_agent's environment, so the variable must be set on import."""
    import os
    import subprocess
    import sys
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONNOUSERSITE", "SPATIAL_EXPLORER_ALLOW_USER_SITE")}
    code = ("import contextlib, io, os, subprocess, sys\n"
            "with contextlib.redirect_stdout(io.StringIO()):\n    import run_agent\n"
            "child = subprocess.run([sys.executable, '-c', 'import os; print(os.environ.get(\"PYTHONNOUSERSITE\"))'],\n"
            "                       capture_output=True, text=True).stdout.strip()\n"
            "print(os.environ.get('PYTHONNOUSERSITE'), child)")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
    assert out.stdout.strip().splitlines()[-1] == "1 1", out.stderr[-2000:]


def _load_runner(name):
    import importlib.util
    import sys
    sys.path.insert(0, str(ROOT / "baselines" / "runners"))
    try:
        spec = importlib.util.spec_from_file_location(f"_t_{name}", ROOT / "baselines" / "runners" / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(ROOT / "baselines" / "runners"))


def test_the_r_runners_find_the_r_spatial_env_from_home_or_the_conda_root(clean_env, monkeypatch, tmp_path):
    home = clean_env
    common = _load_runner("_common")
    lib = home / "miniforge3" / "envs" / "r_spatial" / "lib" / "R" / "library"
    assert common._CONDA_BASE == str(home / "miniforge3")
    assert common._R_ENV_OVERRIDE == {"R_ENVIRON_USER": "/dev/null", "R_LIBS_USER": str(lib), "R_LIBS_SITE": str(lib)}
    r_tool = _load_runner("r_tool_runner")
    assert r_tool._R_SPATIAL_PREFIX == home / "miniforge3" / "envs" / "r_spatial"
    monkeypatch.setenv("SPATIAL_EXPLORER_CONDA_ROOT", str(tmp_path / "mf"))
    assert _load_runner("_common")._CONDA_BASE == str(tmp_path / "mf")
    assert _load_runner("r_tool_runner")._R_SPATIAL_PREFIX == tmp_path / "mf" / "envs" / "r_spatial"
