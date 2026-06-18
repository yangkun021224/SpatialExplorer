"""F2: the Cartographer must not draw panels for analyses that were never
computed (blocked), failed, produced a null result (low), and must mark a
fallback-proxy route as hypothetical — even if the planning LLM would draw them.
"""

import spatial_explorer.agent_runtime.core8_visualization as cv
from spatial_explorer.agent_runtime.core8_visualization import Cartographer, DEFAULT_VIEWS


def _report():
    # cell_type_annotation / deconvolution / gene_regulatory_network are BLOCKED
    # (absent from functions). pathway is a null (low) result. CCI fell back.
    return {
        "functions": [
            {"function": "spatial_domain_detection", "confidence": "high",
             "gating_status": "ready", "realized_route": "primary"},
            {"function": "spatial_variable_genes", "confidence": "high",
             "gating_status": "ready", "realized_route": "primary"},
            {"function": "pathway_enrichment", "confidence": "low",
             "gating_status": "ready", "realized_route": "primary"},
            {"function": "cell_communication", "confidence": "medium",
             "gating_status": "proxy", "realized_route": "fallback_proxy"},
        ],
    }


def _plan(monkeypatch, llm_says_draw_everything=False):
    if llm_says_draw_everything:
        # Even an over-eager LLM that votes draw=true for EVERY candidate must not
        # override the hard evidence gate.
        def _fake(prompt, **k):
            import re
            keys = re.findall(r"key=(\w+)", prompt)
            import json
            return json.dumps([{"key": k_, "draw": True, "tone": "confident"} for k_ in keys])
        monkeypatch.setattr(cv, "_llm_text", _fake)
    else:
        monkeypatch.setattr(cv, "_llm_text", lambda *a, **k: "")  # deterministic path
    c = Cartographer()
    findings = {"genes": list("ABCDEFG"), "comm": ["x-y", "y-z", "z-w"]}
    plan = c._plan_views(_report(), findings, DEFAULT_VIEWS)
    return plan


def test_blocked_and_null_functions_get_no_panel(monkeypatch):
    fns = {p["view"].function for p in _plan(monkeypatch)}
    assert "cell_type_annotation" not in fns   # blocked
    assert "deconvolution" not in fns          # blocked
    assert "gene_regulatory_network" not in fns
    assert "pathway_enrichment" not in fns      # null (low) result
    assert "spatial_domain_detection" in fns    # high -> kept


def test_gate_holds_even_when_llm_votes_draw_all(monkeypatch):
    fns = {p["view"].function for p in _plan(monkeypatch, llm_says_draw_everything=True)}
    assert "cell_type_annotation" not in fns
    assert "pathway_enrichment" not in fns


def test_fallback_route_is_hypothetical(monkeypatch):
    plan = _plan(monkeypatch)
    cci = [p for p in plan if p["view"].function == "cell_communication"]
    assert cci, "CCI (medium) should still get a cautious/hypothetical panel"
    assert all(p["tone"] == "hypothetical" for p in cci)
