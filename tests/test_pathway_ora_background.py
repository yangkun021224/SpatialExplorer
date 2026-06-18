"""Deeper ORA fix (2026-06-18): the ORA statistical background must be the FULL
measured gene universe, not the pre-filtered SVG genes.

Using only the ~500 SVG genes as background made every hypergeometric test
underpowered (all adj-p -> 1.0, a spurious null). Verified on DLPFC 151669:
background=500 SVG -> 0 significant; background=full 33538 -> 5-8 significant.
This test pins the wiring deterministically (no real enrichment needed).
"""

import sys
import types
import pandas as pd
import pytest

from spatial_explorer.core5 import pathway_adapters as pa


class _FakePrerank:
    res2d = pd.DataFrame({"Term": ["A", "B"], "FDR q-val": [0.2, 0.3], "NES": [1.0, -1.0]})


class _FakeEnrichr:
    results = pd.DataFrame({"Term": ["A"], "Adjusted P-value": [0.9]})


def _install_fake_gseapy(monkeypatch, capture: dict):
    fake = types.ModuleType("gseapy")

    def prerank(**kw):
        return _FakePrerank()

    def enrichr(**kw):
        capture["background"] = kw.get("background")
        return _FakeEnrichr()

    fake.prerank = prerank
    fake.enrichr = enrichr
    monkeypatch.setitem(sys.modules, "gseapy", fake)


def _write_svg(tmp_path):
    csv = tmp_path / "svg.csv"
    pd.DataFrame({"gene": [f"GENE{i}" for i in range(40)],
                  "score": list(range(40, 0, -1))}).to_csv(csv, index=False)
    return csv


def test_full_universe_is_used_as_ora_background(tmp_path, monkeypatch):
    cap = {}
    _install_fake_gseapy(monkeypatch, cap)
    universe = [f"GENE{i}" for i in range(40)] + [f"BG{i}" for i in range(20000)]
    out = pa.run_gseapy_dual_pathway_trial(
        svg_csv=_write_svg(tmp_path), out_dir=tmp_path / "out",
        background_genes=universe,
    )
    import json
    payload = json.loads(out.read_text())
    # background passed to enrichr must be the FULL universe, not the 40 SVG genes
    assert len(cap["background"]) > 19000
    assert payload["ora_background_size"] > 19000


def test_falls_back_to_ranking_when_no_universe(tmp_path, monkeypatch):
    cap = {}
    _install_fake_gseapy(monkeypatch, cap)
    out = pa.run_gseapy_dual_pathway_trial(
        svg_csv=_write_svg(tmp_path), out_dir=tmp_path / "out",
    )
    import json
    payload = json.loads(out.read_text())
    # backward-compatible: background is just the ranking genes (<=40)
    assert payload["ora_background_size"] <= 40
