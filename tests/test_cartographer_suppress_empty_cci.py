"""TDD — OPT-2/6: the Cartographer must NOT draw a cell-cell communication panel when
CCI produced 0 interactions (the panel otherwise fabricates arrows + strengths).

Bug (Run-1, all CCI=0 slices): the ``communication`` ViewSpec had no condition, so it was
drawn whenever cell_communication merely *executed*; with 0 interactions ``f['comm']==[]``
the overview substituted a literal 'neighbouring domains' placeholder and the image model
drew invented arrows. Fix: gate the panel on data-emptiness (len(comm)>=1), like the
sibling comm_matrix panel — keyed on the DATA, not confidence/route.
"""
import spatial_explorer.agent_runtime.core8_visualization as cv
from spatial_explorer.agent_runtime.core8_visualization import (
    Cartographer, DEFAULT_VIEWS, build_overview_prompt,
)


def _report_cci_executed():
    # CCI ran (proxy/medium) — passes the confidence/blocked gate; the only thing that
    # should suppress it is having zero measured interactions.
    return {
        "functions": [
            {"function": "cell_communication", "confidence": "medium",
             "gating_status": "proxy", "realized_route": "fallback_proxy"},
        ],
    }


def test_no_communication_panel_when_zero_interactions(monkeypatch):
    monkeypatch.setattr(cv, "_llm_text", lambda *a, **k: "")
    c = Cartographer()
    findings = {"genes": list("ABCDEFG"), "comm": []}  # CCI executed but found 0 interactions
    plan = c._plan_views(_report_cci_executed(), findings, DEFAULT_VIEWS)
    comm = [p for p in plan if p["view"].function == "cell_communication"]
    assert not comm, "no communication panel should be drawn when CCI=0 (would fabricate arrows)"


def test_communication_panel_kept_when_interactions_present(monkeypatch):
    monkeypatch.setattr(cv, "_llm_text", lambda *a, **k: "")
    c = Cartographer()
    findings = {"genes": list("ABCDEFG"), "comm": ["D1->D2", "D2->D3"]}
    plan = c._plan_views(_report_cci_executed(), findings, DEFAULT_VIEWS)
    comm = [p for p in plan if p["view"].function == "cell_communication"]
    assert comm, "communication panel should be drawn when measured interactions exist"


def _ov_report():
    return {"functions": [{"function": "cell_communication", "confidence": "medium",
                           "gating_status": "proxy", "realized_route": "fallback_proxy"}],
            "dataset_name": "x", "platform_guess": "visium"}


def test_overview_omits_communication_when_zero_interactions():
    prompt = build_overview_prompt(_ov_report(), {"genes": list("ABC"), "comm": []},
                                   tissue="brain", views=DEFAULT_VIEWS)
    assert "communication" not in prompt.lower(), "overview must not depict CCI arrows when 0 interactions"


def test_overview_includes_communication_when_present():
    prompt = build_overview_prompt(_ov_report(), {"genes": list("ABC"), "comm": ["D1->D2", "D2->D3"]},
                                   tissue="brain", views=DEFAULT_VIEWS)
    assert "communication" in prompt.lower()
