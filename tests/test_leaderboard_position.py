"""leaderboard_position.position: pairwise rank on shared datasets, median gain, oracle headroom captured."""
import importlib.util
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("leaderboard_position", ROOT / "scripts/optimization/leaderboard_position.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_rank_counts_only_methods_that_beat_the_agent_on_shared_datasets():
    m = _mod()
    table = pd.DataFrame({"A": [0.9, 0.7], "B": [0.5, 0.5], "C": [0.95, None]}, index=["d1", "d2"])
    r = m.position("x", {"d1": 0.92, "d2": 0.66}, table, higher=True)
    # A: 0.80 vs agent 0.79 -> beats; B: 0.50 -> no; C on d1 only: 0.95 vs 0.92 -> beats
    assert r["rank"] == 3 and r["n_methods"] == 3
    assert r["best_method"] == "C"


def test_lower_is_better_and_headroom_share():
    m = _mod()
    table = pd.DataFrame({"A": [0.30, 0.30], "B": [0.20, 0.40]}, index=["d1", "d2"])
    r = m.position("jsd", {"d1": 0.25, "d2": 0.27}, table, higher=False)
    # best single (lowest mean) A 0.30; oracle mean of per-dataset minima (0.20 + 0.30) / 2 = 0.25; agent 0.26
    assert r["rank"] == 1
    assert abs(r["headroom_captured"] - (0.30 - 0.26) / (0.30 - 0.25)) < 1e-9
