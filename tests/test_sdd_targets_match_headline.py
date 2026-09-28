"""Each run's report scores the agent against the same paper numbers as the headline and the target table.

The DLPFC report's ARI target was a rounded 0.55 while the headline used GraphST's 12-slice mean, 0.557217, so
the per-slice deltas and the headline disagreed by 0.007; her2st_f1 carried no target at all, though the target
table has Hu2024's (both found in the 2026-09-28 baseline summary)."""
from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _run_agent():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    with contextlib.redirect_stdout(io.StringIO()):
        import run_agent
    return run_agent


def _headline_table():
    spec = importlib.util.spec_from_file_location("headline_table", ROOT / "scripts" / "headline_table.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_dlpfc_report_target_is_the_headline_value():
    target = _run_agent()._sdd_targets_for_dataset("dlpfc151673_visium")
    v1_row = _headline_table().sdd_rows()[0]
    assert target["ARI"] == (v1_row["best_value"], "GraphST (BenchmarkST DLPFC)")


def test_dlpfc_targets_match_the_target_csv():
    p = ROOT / "data" / "targets" / "sdd" / "sdd_target_to_beat.csv"
    if not p.is_file():
        pytest.skip("data/ is not part of a release checkout")
    rows = {r["target_id"]: r for r in csv.DictReader(p.open(encoding="utf-8"))}
    targets = _run_agent()._sdd_targets_for_dataset
    assert targets("dlpfc151507_visium")["ARI"][0] == float(rows["sdd_crossbenchmark_a_benchmarkst_ari"]["target_value"])
    assert targets("dlpfc151507_visium")["NMI"][0] == float(rows["sdd_crossbenchmark_b_benchmarkst_nmi"]["target_value"])
    her2st = rows["sdd_hu2024_her2tumorf1"]
    assert targets("her2st_f1") == {"ARI": (float(her2st["target_value"]), "ConGI (Hu2024 Her2tumorF1)")}
    assert her2st["best_method"] == "ConGI" and her2st["metric"] == "ARI"
