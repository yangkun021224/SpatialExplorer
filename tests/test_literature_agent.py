"""Unit tests for the multi-source literature agent (no network).

Honesty/robustness contract: references come only from real source responses
(tagged ``retrieved_from``), the source fallback returns the first non-empty set,
and report attachment builds method-anchored queries and never raises.
"""

from __future__ import annotations

import spatial_explorer.agents.literature_agent as lit


def test_paper_shape():
    p = lit._paper("T", 2024, "EuropePMC", "http://x", doi="10.1/x", pid="123")
    assert p["title"] == "T" and p["year"] == "2024"   # year normalised to str
    assert p["source"] == "EuropePMC" and p["url"] == "http://x"
    assert p["doi"] == "10.1/x" and p["id"] == "123"


def test_search_literature_returns_first_nonempty_source(monkeypatch):
    calls: list[str] = []

    def mk(name, papers):
        def f(q, n, cfg):
            calls.append(name)
            return papers
        return f

    monkeypatch.setattr(lit, "_SEARCHERS", {
        "europepmc": mk("europepmc", []),                                  # empty -> skip
        "crossref": mk("crossref", [lit._paper("Hit", 2025, "Crossref", "u")]),
        "pubmed": mk("pubmed", [lit._paper("X", 2020, "PubMed", "u")]),
    })
    res = lit.search_literature(
        "q", max_results=2, cfg={"preferred_sources": ["europepmc", "crossref", "pubmed"]})
    assert len(res) == 1 and res[0]["title"] == "Hit"
    assert res[0]["retrieved_from"] == "crossref"      # tagged with the real source
    assert calls == ["europepmc", "crossref"]          # stopped at first non-empty


def test_search_literature_all_empty_returns_empty(monkeypatch):
    monkeypatch.setattr(lit, "_SEARCHERS", {"europepmc": lambda q, n, cfg: []})
    assert lit.search_literature("q", cfg={"preferred_sources": ["europepmc"]}) == []


def test_references_for_report_builds_per_function(monkeypatch):
    monkeypatch.setattr(lit.time, "sleep", lambda *_a, **_k: None)
    seen: list[str] = []

    def fake_search(query, *, max_results=3, cfg=None):
        seen.append(query)
        return [lit._paper(f"paper for {query}", 2025, "EuropePMC", "u")]

    monkeypatch.setattr(lit, "search_literature", fake_search)
    report = {
        "dataset_name": "istbench_dlpfc_brain",
        "functions": [
            {"function": "spatial_domain_detection"},
            {"function": "cell_communication"},
            {"function": "unknown_function"},          # no topic template -> skipped
        ],
    }
    out = lit.references_for_report(report, per_function=2)
    assert "spatial_domain_detection" in out
    assert "cell_communication" in out
    assert "unknown_function" not in out
    # method-anchored query + tissue keyword pulled from the dataset name
    assert any("spatial domain" in q and "brain" in q for q in seen)


def test_references_for_report_never_raises(monkeypatch):
    monkeypatch.setattr(lit.time, "sleep", lambda *_a, **_k: None)
    monkeypatch.setattr(lit, "search_literature", lambda *a, **k: [])
    assert lit.references_for_report({}) == {}
    assert lit.references_for_report({"functions": []}) == {}
