"""Regression tests for GT-free PAS-based spatial-domain column selection.

Covers the 2026-06-18 acceptance finding (Run A / DLPFC 151508): the in-run
`_select_best_domain_col` dropped to a STATIC platform priority (visium ->
graphst first) and picked the spatially-incoherent column (graphst PAS=0.148)
over the clearly better one (stagate PAS=0.022). When per-column PAS is
available it must prefer the most spatially coherent column.
"""

from types import SimpleNamespace

from spatial_explorer.agents.orchestrator import Orchestrator

_select = Orchestrator._select_best_domain_col


def _visium():
    return SimpleNamespace(platform="visium", n_vars=33538)


def test_pas_picks_more_coherent_column_over_platform_priority():
    # The exact DLPFC 151508 scenario: platform priority would pick graphst,
    # but stagate is far more spatially coherent (lower PAS) -> pick stagate.
    cols = ["graphst_domains", "stagate_domains"]
    pas = {"graphst_domains": 0.148, "stagate_domains": 0.022}
    assert _select(cols, "", platform_context=_visium(), col_pas=pas) == "stagate_domains"


def test_without_pas_preserves_platform_priority():
    # No PAS supplied -> old behaviour (visium prefers graphst first) is unchanged.
    cols = ["graphst_domains", "stagate_domains"]
    assert _select(cols, "", platform_context=_visium()) == "graphst_domains"


def test_pas_near_tie_breaks_by_platform_priority():
    # When PAS values are within the 0.02 margin, the columns are "tied" and the
    # platform priority breaks the tie (graphst first on visium).
    cols = ["stagate_domains", "graphst_domains"]
    pas = {"graphst_domains": 0.050, "stagate_domains": 0.045}
    assert _select(cols, "", platform_context=_visium(), col_pas=pas) == "graphst_domains"


def test_ari_in_findings_ignored_by_default_blind(monkeypatch):
    # Red-line: a stray ARI in findings must NOT drive selection in a blind benchmark run.
    # Without the leakage flag, PAS decides (stagate far more coherent) — ARI is ignored.
    monkeypatch.delenv("SE_ALLOW_SELECTION_LEAKAGE", raising=False)
    cols = ["graphst_domains", "stagate_domains"]
    findings = "graphst_domains ARI=0.61\nstagate_domains ARI=0.40"
    pas = {"graphst_domains": 0.148, "stagate_domains": 0.022}
    assert _select(cols, findings, platform_context=_visium(), col_pas=pas) == "stagate_domains"


def test_ari_wins_only_when_leakage_explicitly_allowed(monkeypatch):
    # The legacy ARI-dominates path still works, but ONLY behind SE_ALLOW_SELECTION_LEAKAGE=1.
    monkeypatch.setenv("SE_ALLOW_SELECTION_LEAKAGE", "1")
    cols = ["graphst_domains", "stagate_domains"]
    findings = "graphst_domains ARI=0.61\nstagate_domains ARI=0.40"
    pas = {"graphst_domains": 0.148, "stagate_domains": 0.022}
    assert _select(cols, findings, platform_context=_visium(), col_pas=pas) == "graphst_domains"


def test_pas_ignored_when_no_overlap_with_cols():
    # PAS dict that doesn't cover the produced cols -> fall back to platform order.
    cols = ["graphst_domains", "stagate_domains"]
    pas = {"banksy_domains": 0.01}
    assert _select(cols, "", platform_context=_visium(), col_pas=pas) == "graphst_domains"
