"""Unit tests for accuracy-aware SDD confidence (the E3->E5 calibration wiring).

The chosen domain column's blind PAS (GT-free) is emitted into the SDD step findings as
``SDD_BLIND_PAS=<v>``; ``score_function_confidence`` caps a cleanly-executed SDD result high->medium
when that PAS is above the offline-calibrated threshold. The cap is strictly additive: absent PAS,
non-SDD steps, and already-degraded steps are untouched, and it never raises confidence.

Deterministic: hand-built step dicts, no LLM / kernel / dataset.
"""

from __future__ import annotations

from spatial_explorer.agent_runtime.core8_report import (
    _SDD_PAS_CAP_MEDIUM_ABOVE,
    _sdd_blind_pas,
    score_function_confidence,
)


def _sdd_step(pas=None, *, cat="spatial_domain_detection", validated=True, evidence_grounded=True):
    findings = "SDD_ADAPTER_EVIDENCE: tool=graphst n_domains=7"
    if pas is not None:
        findings += f"\nSDD_BLIND_PAS={pas:.4f}\n"
    return {
        "skill_category": cat,
        "status": "completed",
        "selected_tools": ["graphst", "banksy"],
        "validation": {"validated": validated, "evidence_grounded": evidence_grounded},
        "consistency_issues": [],
        "fix_trigger_source": "",
        "interpretation": "ok",
        "findings": findings,
    }


# a PAS clearly above / below the frozen operating point, so the test is robust to small retunes.
_HIGH_PAS = _SDD_PAS_CAP_MEDIUM_ABOVE + 0.03
_LOW_PAS = _SDD_PAS_CAP_MEDIUM_ABOVE / 2.0


def test_sdd_blind_pas_parser():
    assert _sdd_blind_pas(_sdd_step(0.0412)) == 0.0412
    assert _sdd_blind_pas(_sdd_step(None)) is None
    assert _sdd_blind_pas({"findings": "no token here"}) is None


def test_high_pas_caps_high_to_medium():
    r = score_function_confidence(_sdd_step(_HIGH_PAS), "ready")
    assert r["level"] == "medium"
    assert any("low-reliability" in reason for reason in r["reasons"])


def test_low_pas_keeps_high():
    assert score_function_confidence(_sdd_step(_LOW_PAS), "ready")["level"] == "high"


def test_absent_pas_is_backward_compatible():
    # older runs (no SDD_BLIND_PAS token) must behave exactly as before -> high.
    assert score_function_confidence(_sdd_step(None), "ready")["level"] == "high"


def test_non_sdd_step_ignores_pas():
    # a PAS token on a non-SDD function must not affect its confidence.
    assert score_function_confidence(_sdd_step(_HIGH_PAS, cat="quality_control"), "ready")["level"] == "high"


def test_cap_never_raises_confidence():
    # a step already capped to medium (proxy) with a high PAS stays medium, never raised to high.
    assert score_function_confidence(_sdd_step(_HIGH_PAS), "proxy")["level"] == "medium"
    # a low-confidence (unvalidated) SDD step with high PAS stays low (cap only touches 'high').
    assert score_function_confidence(_sdd_step(_HIGH_PAS, validated=False), "ready")["level"] == "low"
