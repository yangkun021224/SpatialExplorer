"""Regression tests for the 2026-06-18 acceptance honesty fixes in core8_report.

- F3: do not imply a VLM/visual validation that never happened.
- C2: a pathway-enrichment step with 0 significant terms is not 'high' confidence.
- C10/C7: a function that fell back to a proxy route says so in tool_used / realized_route.
"""

from spatial_explorer.agent_runtime.core8_report import (
    score_function_confidence,
    build_core8_report,
    _pathway_significant_count,
)


def _base_step(**kw):
    s = {
        "skill_category": "spatial_domain_detection",
        "status": "completed",
        "validation": {"validated": True, "evidence_grounded": True},
        "findings": "SDD_EVIDENCE: tool=banksy",
        "visual_evidence": None,
        "fix_trigger_source": "",
    }
    s.update(kw)
    return s


# ── F3 ────────────────────────────────────────────────────────────────────
def test_f3_no_visual_evidence_is_stated_honestly():
    r = score_function_confidence(_base_step(visual_evidence=None))
    assert any("no visual/VLM validation performed" in x for x in r["reasons"])
    assert all("validator confirmed" not in x for x in r["reasons"])


def test_f3_real_visual_evidence_is_credited():
    r = score_function_confidence(_base_step(visual_evidence={"verdict": "consistent"}))
    assert any("visual (VLM) check" in x for x in r["reasons"])


# ── C2 ────────────────────────────────────────────────────────────────────
def test_c2_null_pathway_enrichment_is_low():
    step = _base_step(
        skill_category="pathway_enrichment",
        findings="PATHWAY_ADAPTER_EVIDENCE: tool=gseapy prerank=11 ora=37 prerank_sig=0 ora_sig=0",
    )
    r = score_function_confidence(step, gating_status="ready")
    assert r["level"] == "low"
    assert any("null enrichment" in x for x in r["reasons"])


def test_c2_significant_pathway_not_forced_low():
    step = _base_step(
        skill_category="pathway_enrichment",
        findings="PATHWAY_ADAPTER_EVIDENCE: tool=gseapy prerank_sig=4 ora_sig=2",
    )
    assert score_function_confidence(step, gating_status="ready")["level"] == "high"


def test_c2_significance_unmeasured_does_not_cap():
    # No *_sig token -> unknown, must NOT force low (returns None).
    step = _base_step(skill_category="pathway_enrichment",
                      findings="PATHWAY_ADAPTER_EVIDENCE: tool=gseapy prerank=11 ora=37")
    assert _pathway_significant_count(step) is None
    assert score_function_confidence(step, gating_status="ready")["level"] == "high"


# ── C10 / C7 ──────────────────────────────────────────────────────────────
def test_c10_fallback_route_is_surfaced():
    report = {
        "core8_evidence_summary": {
            "executed_functions": ["cell_communication"],
            "function_status": {"cell_communication": "proxy"},
        },
        "step_results": [
            _base_step(
                skill_category="cell_communication",
                selected_tools=["spacci"],
                findings=("CCI_ADAPTER_FALLBACK: ValueError: SpaCCI requires cell_type\n"
                          "COMMUNICATION_EVIDENCE: inter_domain contacts groupby=graphst_domains"),
                interpretation="contacts computed",
            ),
        ],
    }
    fr = build_core8_report(report)["functions"][0]
    assert fr["realized_route"] == "fallback_proxy"
    assert "fell back to proxy route" in fr["tool_used"]


# ── C5 ────────────────────────────────────────────────────────────────────
def test_c5_direct_repair_is_medium_and_flags_needed_repair():
    r = score_function_confidence(_base_step(fix_trigger_source="direct_repair"))
    assert r["level"] == "medium"
    assert any("repair" in x for x in r["reasons"])


def test_c5_needed_repair_surfaces_in_report():
    report = {
        "core8_evidence_summary": {
            "executed_functions": ["spatial_domain_detection"],
            "function_status": {"spatial_domain_detection": "ready"},
        },
        "step_results": [_base_step(fix_trigger_source="direct_repair",
                                    selected_tools=["banksy"], interpretation="ok")],
    }
    fr = build_core8_report(report)["functions"][0]
    assert fr["needed_repair"] is True
    assert fr["confidence"] == "medium"


def test_c10_primary_route_unannotated():
    report = {
        "core8_evidence_summary": {
            "executed_functions": ["spatial_domain_detection"],
            "function_status": {"spatial_domain_detection": "ready"},
        },
        "step_results": [_base_step(findings="SDD_ADAPTER_EVIDENCE: tool=banksy",
                                    selected_tools=["banksy"], interpretation="ok")],
    }
    fr = build_core8_report(report)["functions"][0]
    assert fr["realized_route"] == "primary"
    assert fr["tool_used"] == "banksy"
