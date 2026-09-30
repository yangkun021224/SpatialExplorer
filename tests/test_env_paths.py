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
    files = [*(ROOT / "src").rglob("*.py"), ROOT / "run_agent.py", *(ROOT / s for s in REPRO_SCRIPTS)]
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
