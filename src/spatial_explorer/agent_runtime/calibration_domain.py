"""Where the frozen PAS threshold has authority, and where it has none.

``_SDD_PAS_CAP_MEDIUM_ABOVE`` is tau = 0.0226, picked offline on runs whose
ground truth is genuinely a partition of tissue into spatial domains: twelve
DLPFC sections, STARmap, her2st, MOSTA, and iSTBench MERFISH s7/s8/s9. The
calibration script that produced it
(``scripts/evolution/calibrate_sdd_pas_confidence.py``) tags every other dataset
``celltype`` or ``unclear`` and drops it before fitting, on the grounds that a
cell-type annotation is not a domain partition and scoring one against the other
measures the mismatch rather than the result.

Until now the runtime did not know that. The cap fired on every section it saw,
including the three the calibration had deliberately thrown out -- MERFISH
retina, MERFISH hypothalamus and IPMN. On MERFISH hypothalamus the chosen PAS is
0.254, an order of magnitude above a threshold fitted on Visium cortex, so the
cap fires every time, and whether it is right to fire has never been measured.
A threshold applied outside the data it was fitted on is not a calibrated
decision; it is an extrapolation wearing a calibrated decision's clothes.

So this module makes the boundary explicit and checkable. In domain, the cap
applies exactly as before and nothing changes.

Out of domain, tau is recorded but not applied, and the level is capped at
medium anyway. That second half is the part worth being careful about. It would
have been easy to let a withheld threshold mean a free pass, and an earlier
draft of this did exactly that: the two sections the fit discarded came out
*higher* than before, because the thing that had been capping them was now
silent. "We cannot calibrate here" is a reason for less confidence, not more,
and the pre-E5 state this codebase deliberately left behind was confidence that
reflected only that a step ran. So the answer out here is TRACE-ST's:
``not_calibrated`` is a refusal to endorse, not an endorsement.

None of that is a statement about the partition itself -- only about what this
report is entitled to say. What still judges the partition out there is the rank
veto, whose error rate is 1/(n_null+1) by exchangeability and therefore needs no
calibration set at all, which is the whole reason it was worth merging.
"""

from __future__ import annotations

from typing import Any

CALIBRATION_DOMAIN_SCHEMA = "spatial-explorer.sdd-pas-calibration-domain.v1"

# The record is data, taken verbatim from the calibration script's own GT_TAG
# map. It is kept here rather than re-derived so the boundary cannot drift away
# from the fit that defined it.
SDD_PAS_CALIBRATION_DOMAIN: dict[str, Any] = {
    "threshold": 0.0226,
    "fitted_on": {
        "dlpfc": "twelve Visium DLPFC sections; cortical layers",
        "starmap": "STARmap cortex; layers",
        "her2st": "Visium breast; annotated tumour regions",
        "mosta": "Stereo-seq E10.5 embryo; anatomical regions",
        "merfish_s7": "iSTBench MERFISH brain section 7; annotated regions",
        "merfish_s8": "iSTBench MERFISH brain section 8; annotated regions",
        "merfish_s9": "iSTBench MERFISH brain section 9; annotated regions",
    },
    # Excluded at fitting time, with the reason. A section matching one of these
    # is not merely unseen -- it was looked at and deliberately left out.
    "excluded_at_fitting": {
        "retina": "ground truth is a cell-type annotation, not a domain partition",
        "hypothalamic": "ground truth is a cell-type annotation, not a domain partition",
        "ipmn": "ground-truth semantics unclear; excluded rather than guessed",
    },
    "source": "scripts/evolution/calibrate_sdd_pas_confidence.py (GT_TAG)",
    "design_note": "docs/tier2/sdd_confidence_calibration_design.md",
}


def _match(key: str, table: dict[str, str]) -> str | None:
    key = (key or "").strip().lower()
    if not key:
        return None
    for name in table:
        if name in key:
            return name
    return None


def applicability(dataset_key: str, *, platform: str = "") -> dict[str, Any]:
    """Does the frozen PAS threshold cover this section?

    ``in_domain`` is only true for a positive match against the fitted set. An
    unrecognised section is out of domain, not in it: the burden is on the
    threshold to show it was fitted somewhere relevant, never on the section to
    prove it was not.
    """
    domain = SDD_PAS_CALIBRATION_DOMAIN
    excluded = _match(dataset_key, domain["excluded_at_fitting"])
    if excluded:
        return {
            "schema_version": CALIBRATION_DOMAIN_SCHEMA,
            "in_domain": False,
            "state": "excluded_at_fitting",
            "matched": excluded,
            "reason": domain["excluded_at_fitting"][excluded],
            "platform": platform,
        }
    fitted = _match(dataset_key, domain["fitted_on"])
    if fitted:
        return {
            "schema_version": CALIBRATION_DOMAIN_SCHEMA,
            "in_domain": True,
            "state": "in_domain",
            "matched": fitted,
            "reason": domain["fitted_on"][fitted],
            "platform": platform,
        }
    return {
        "schema_version": CALIBRATION_DOMAIN_SCHEMA,
        "in_domain": False,
        "state": "unseen",
        "matched": None,
        "reason": ("this section matches nothing in the calibration set, so the "
                   "threshold has not been shown to transfer to it"),
        "platform": platform,
    }


def findings_token(verdict: dict[str, Any] | None) -> str:
    """One line for the step findings, in the shape SDD_BLIND_PAS already uses."""
    if not verdict:
        return ""
    return (f"\nSDD_PAS_CALIBRATION={verdict['state']};"
            f"in_domain={'yes' if verdict['in_domain'] else 'no'};"
            f"matched={verdict['matched'] or '-'}\n")
