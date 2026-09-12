"""The frozen PAS threshold now has to show it was fitted somewhere relevant.

tau = 0.0226 was picked on sections whose ground truth is a domain partition,
and the calibration script threw out the rest by name. The runtime never knew
that, so the cap fired on the discarded sections too. These tests pin the
boundary and, most of all, pin the direction that is easy to get backwards: out
of domain the level must come DOWN, not up. An earlier draft simply withheld the
threshold, which handed the two discarded sections a higher confidence than they
had before -- "we cannot calibrate here" turned into a free pass.
"""

from __future__ import annotations

from spatial_explorer.agent_runtime.calibration_domain import (
    SDD_PAS_CALIBRATION_DOMAIN,
    applicability,
    findings_token,
)
from spatial_explorer.agent_runtime.core8_report import score_function_confidence

# Well above tau, so the cap fires wherever it is allowed to.
HIGH_PAS = 0.254  # the real chosen PAS on MERFISH hypothalamus


def _sdd_step(*fragments: str) -> dict:
    return {
        "skill_category": "spatial_domain_detection",
        "status": "completed",
        "validation": {"validated": True, "evidence_grounded": True},
        "findings": "".join(fragments),
    }


def _pas(value: float = HIGH_PAS) -> str:
    return f"\nSDD_BLIND_PAS={value:.4f}\n"


def test_the_fitted_set_is_recorded_with_a_reason_for_each_entry():
    for name, why in SDD_PAS_CALIBRATION_DOMAIN["fitted_on"].items():
        assert why.strip(), name
    for name, why in SDD_PAS_CALIBRATION_DOMAIN["excluded_at_fitting"].items():
        assert why.strip(), name
    # The two sets must not overlap, or the boundary means nothing.
    assert not (set(SDD_PAS_CALIBRATION_DOMAIN["fitted_on"])
                & set(SDD_PAS_CALIBRATION_DOMAIN["excluded_at_fitting"]))


def test_sections_the_threshold_was_fitted_on_are_in_domain():
    for key in ("dlpfc151507_visium", "starmap_benchmarkst", "her2st_f1",
                "mosta_e105_cci", "istbench_merfish_s7"):
        verdict = applicability(key)
        assert verdict["in_domain"] is True, key
        assert verdict["state"] == "in_domain"


def test_sections_the_fit_discarded_are_named_as_discarded():
    # Not merely unseen: the calibration looked at these and left them out.
    for key in ("celltype_merfish_retina", "celltype_merfish_hypothalamic",
                "ipmn_hg1_cci"):
        verdict = applicability(key)
        assert verdict["in_domain"] is False, key
        assert verdict["state"] == "excluded_at_fitting"
        assert verdict["reason"]


def test_an_unrecognised_section_is_out_of_domain_not_in_it():
    # The burden is on the threshold to show it transfers, never on the section
    # to prove it does not.
    verdict = applicability("some_tissue_nobody_has_run_before")
    assert verdict["in_domain"] is False
    assert verdict["state"] == "unseen"


def test_an_empty_key_does_not_quietly_pass_as_in_domain():
    assert applicability("")["in_domain"] is False


def test_in_domain_the_cap_fires_exactly_as_it_always_did():
    step = _sdd_step(_pas(), findings_token(applicability("dlpfc151507_visium")))
    scored = score_function_confidence(step)
    assert scored["level"] == "medium"
    assert any("capped at medium" in r for r in scored["reasons"])


def test_out_of_domain_confidence_is_capped_because_nothing_vouches_for_it():
    # Withholding tau must not read as a clean bill of health. "We cannot
    # calibrate here" is a reason for less confidence, not more.
    step = _sdd_step(_pas(), findings_token(applicability("celltype_merfish_hypothalamic")))
    scored = score_function_confidence(step)
    assert scored["level"] == "medium"
    assert any("nothing here has been calibrated to vouch for it" in r
               for r in scored["reasons"])


def test_out_of_domain_caps_even_when_the_signal_looks_good():
    # retina's chosen PAS sits BELOW tau, so today it passes the cap and scores
    # high on an extrapolated pass. The threshold was never fitted there, so that
    # pass means nothing and the level must come down.
    step = _sdd_step(_pas(0.0209), findings_token(applicability("celltype_merfish_retina")))
    scored = score_function_confidence(step)
    assert scored["level"] == "medium"
    assert any("not applied" in r for r in scored["reasons"])


def test_a_run_predating_the_token_keeps_its_old_behaviour():
    # Absence means "not established", and older reports must not change meaning
    # retroactively, so the cap behaves exactly as before when no token is there.
    scored = score_function_confidence(_sdd_step(_pas()))
    assert scored["level"] == "medium"
    assert any("capped at medium" in r for r in scored["reasons"])


def test_both_judges_report_and_neither_overreaches():
    # Out of domain tau says nothing, and the veto has not earned the right to
    # move a label either (its second axis runs the wrong way against ARI on the
    # twelve DLPFC sections). So both findings appear in the reasons and the
    # level is set by the calibration gate alone -- medium, because nothing here
    # has been shown to vouch for the result, not low, because nothing here has
    # been shown to condemn it.
    veto_fail = ("\nSDD_RANK_VETO=fail;n_domains=4;supported=0;n_null=20;"
                 "repeats=0/3;reasons=not_better_than_geometric_partition\n")
    step = _sdd_step(_pas(),
                     findings_token(applicability("celltype_merfish_hypothalamic")),
                     veto_fail)
    scored = score_function_confidence(step)
    assert scored["level"] == "medium"
    assert any("not applied" in r for r in scored["reasons"])
    assert any("did not survive its own controls" in r for r in scored["reasons"])
    assert any("NOT used to lower confidence" in r for r in scored["reasons"])
