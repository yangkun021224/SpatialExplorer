"""Runtime environment guards for the CLI entrypoint."""
from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_run_agent_sets_headless_plotting_defaults():
    """run_agent should set defaults before importing plotting-heavy modules."""
    source = (PROJECT_ROOT / "run_agent.py").read_text(encoding="utf-8")

    qt_idx = source.find('os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")')
    mpl_idx = source.find('os.environ.setdefault("MPLBACKEND", "Agg")')
    path_setup_idx = source.find("# ── Path setup")

    assert qt_idx >= 0
    assert mpl_idx >= 0
    assert qt_idx < path_setup_idx
    assert mpl_idx < path_setup_idx
