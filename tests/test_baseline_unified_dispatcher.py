"""Tests for scripts/run_baseline_unified.py command dispatch details."""
from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO / "scripts"))


def test_bass_dispatch_does_not_pass_tool_flag(monkeypatch, tmp_path):
    """bass_runner.py is a dedicated runner and must not receive --tool."""
    import run_baseline_unified

    captured = {}

    def fake_exists(self):
        return True

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd
        captured["env"] = env

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.Path, "exists", fake_exists)
    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    rc = run_baseline_unified.dispatch(
        "bass", "dlpfc_151673", 42, tmp_path / "bass",
    )
    assert rc == 0
    assert "--tool" not in captured["cmd"]
    assert "bass_runner.py" in " ".join(map(str, captured["cmd"]))


def test_generic_r_dispatch_keeps_tool_flag(monkeypatch, tmp_path):
    """Generic R dispatcher needs --tool to choose BayesSpace/PRECAST/etc."""
    import run_baseline_unified

    captured = {}

    def fake_exists(self):
        return True

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.Path, "exists", fake_exists)
    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    rc = run_baseline_unified.dispatch(
        "spatialpca", "dlpfc_151673", 42, tmp_path / "spatialpca",
    )
    assert rc == 0
    assert "--tool" in captured["cmd"]
    assert "spatialpca" in captured["cmd"]


def test_dispatch_forwards_no_h5ad(monkeypatch, tmp_path):
    import run_baseline_unified

    captured = {}

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    rc = run_baseline_unified.dispatch(
        "novae",
        "xenium_v1_mouse_brain_section_1",
        42,
        tmp_path / "xenium_v1_mouse_brain_section_1" / "novae",
        no_h5ad=True,
    )

    assert rc == 0
    assert "--no-h5ad" in captured["cmd"]
