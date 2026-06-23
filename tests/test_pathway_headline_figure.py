"""TDD — OPT-8③: the headline pathway figure must show the ORA-significant set, not
the (often 0-significant) prerank set, and must not call non-significant terms "enriched".

Bug (Run-1): ``if prerank:`` plotted prerank by |NES| even when prerank had 0
FDR-significant terms (the ``elif ora`` branch was dead because a prerank CSV always
exists). So the headline figure showed non-significant prerank bars titled "enriched"
while the real ORA-significant hits (incl. OXPHOS) were never plotted.
"""
import pandas as pd

from spatial_explorer.agent_runtime.core8_figures import _choose_pathway_headline


def test_headline_prefers_significant_ora_over_nonsig_prerank():
    ora = pd.DataFrame(
        {"Term": ["OXPHOS", "GLYCOLYSIS"], "Adjusted P-value": [1e-12, 1e-3], "Combined Score": [50.0, 30.0]}
    )
    prerank = pd.DataFrame({"Term": ["ADIPO", "ESTROGEN"], "NES": [1.1, -1.2], "FDR q-val": [1.0, 1.0]})
    h = _choose_pathway_headline(ora, prerank, top_n=12)
    assert h is not None
    assert "OXPHOS" in h["terms"]
    assert "significant" in h["title"].lower() and "ora" in h["title"].lower()


def test_headline_is_honest_when_nothing_significant():
    ora = pd.DataFrame({"Term": ["A", "B"], "Adjusted P-value": [0.9, 0.95], "Combined Score": [5.0, 4.0]})
    prerank = pd.DataFrame({"Term": ["C", "D"], "NES": [1.0, -1.0], "FDR q-val": [1.0, 1.0]})
    h = _choose_pathway_headline(ora, prerank, top_n=12)
    assert h is not None
    # must NOT claim "enriched" when nothing passed FDR
    assert "enriched" not in h["title"].lower()
    assert any(w in h["title"].lower() for w in ("not", "none", "non-sig", "no fdr"))
