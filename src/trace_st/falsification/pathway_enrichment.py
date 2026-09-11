"""Falsification tests for pathway enrichment.

The signals this replaces did not test anything, in the same three ways the
spatial-variable-gene ones did. ``term_stability`` and
``activity_reproducibility`` were both the overlap between ORA and prerank term
lists computed from one gene list against one resource, so they were the same
number twice and neither was an independent check; ``resource_adequacy`` was
``1.0`` whenever the files existed.

A pathway called enriched has a logical zero point available: the query list
must overlap it more than a list of the same size drawn from the same universe
of measured genes. That control is built from the sample and needs no threshold
fitted on labelled data, and a term that fails it was never established.

**This null has no spatial component.** The domain and SVG batteries both
permute spot positions, so the evidence that the rank-veto method generalises
was confined to spatial statistics. Here the control shuffles which genes were
called, and the coordinates never enter -- which is what makes this function a
test of the method rather than another application of it.

As elsewhere, credence and resolution are reported apart (D-008). ``hard_veto``
says whether the term list survived tests it could have failed;
``n_supported_terms`` says how many terms individually did.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

import re

import numpy as np
from scipy.stats import binom

PATHWAY_FALSIFICATION_SCHEMA = "trace-st.pathway-falsification.v1"

MIN_TERMS = 3
MIN_QUERY = 5


# Ensembl gene identifiers across the species the framework has run on.
_ENSEMBL = re.compile(r"^ENS[A-Z]*G\d{6,}(\.\d+)?$")


def _clean(names: Iterable[str]) -> list[str]:
    """Upper-cased, de-duplicated, order preserved."""
    return list(dict.fromkeys(str(n).strip().upper() for n in names if str(n).strip()))


def enrichment_excess(
    query: Iterable[str],
    gene_sets: Mapping[str, Iterable[str]],
    universe: Iterable[str],
    *,
    n_null: int = 20,
    n_probe: int = 5,
    seed: int = 0,
) -> dict[str, Any]:
    """Do the called terms beat query lists of the same size drawn at random?

    The observed statistic is the plain overlap between the query and each
    term. The control draws a list of the same size from the same universe of
    measured genes, so a term that scores as highly against those was reached
    by its own size and the query's, not by what the query contains. A term is
    supported when its observed overlap exceeds every one of ``n_null`` draws,
    a rank comparison whose miss rate is ``1 / (n_null + 1)`` under the null by
    exchangeability -- known without any labelled data.

    The universe is the genes actually measured, not every gene in the
    resource: drawing controls from genes the assay never saw would make the
    null easier than reality and pass terms that are merely well covered by
    the panel.
    """
    universe_list = _clean(universe)
    universe_index = {gene: i for i, gene in enumerate(universe_list)}
    query_list = [g for g in _clean(query) if g in universe_index]
    terms = list(gene_sets)
    if len(query_list) < MIN_QUERY or len(terms) < MIN_TERMS or not universe_list:
        return {"checked": False, "n_terms": len(terms), "n_query": len(query_list),
                "reason": "too few query genes, terms, or measured genes to test"}

    # Terms are reduced to what the assay could have seen, for the same reason.
    membership = {}
    for term in terms:
        members = {g for g in _clean(gene_sets[term]) if g in universe_index}
        if members:
            membership[term] = members
    terms = list(membership)
    if len(terms) < MIN_TERMS:
        # "No term retains a member" has two very different causes, and a user
        # cannot act on the wrong one. A MERFISH panel of 374 Ensembl ids scored
        # against symbol collections retains nothing, which is an identifier
        # namespace mismatch and fixable by mapping; a small panel that genuinely
        # covers no term is not. Guessing between them is unnecessary -- the
        # shape of the identifiers says which.
        looks_like_ids = sum(bool(_ENSEMBL.match(g)) for g in universe_list)
        if looks_like_ids > 0.5 * len(universe_list):
            reason = ("the measured genes are Ensembl identifiers and the "
                      "collections carry symbols, so nothing can overlap: this "
                      "is an identifier namespace mismatch, not a coverage "
                      "finding, and needs a mapping step before enrichment "
                      "means anything here")
        else:
            reason = "no term retains a member among the measured genes"
        return {"checked": False, "n_terms": len(terms), "n_query": len(query_list),
                "identifier_mismatch": bool(looks_like_ids > 0.5 * len(universe_list)),
                "reason": reason}

    query_set = set(query_list)
    observed = np.array([len(membership[t] & query_set) for t in terms], dtype=float)

    rng = np.random.default_rng(seed)
    null_max = np.full(len(terms), -np.inf)
    for _ in range(n_null):
        draw = set(rng.choice(len(universe_list), size=len(query_list),
                              replace=False).tolist())
        drawn = {universe_list[i] for i in draw}
        counts = np.array([len(membership[t] & drawn) for t in terms], dtype=float)
        null_max = np.maximum(null_max, counts)

    supported = observed > null_max

    # A veto has to distinguish "this list failed" from "no list could pass
    # here". Measured across five platforms, the axis separates real cluster
    # markers from random lists on whole-transcriptome DLPFC -- 33.5 supported
    # against 8.2 -- and does not separate them at all on any targeted panel:
    # STARMap 0.5 against 0.7, BaristaSeq 0.4 against 0.3, TNBC 0.0 against
    # 0.1, because cutting the collection to 24 to 51 measured genes leaves too
    # little for any query to clear. Running the same battery on random lists
    # of the same size says which case a run is in, and it needs no labels.
    probe: list[int] = []
    for index in range(n_probe):
        draw = rng.choice(len(universe_list), size=len(query_list), replace=False)
        drawn = {universe_list[i] for i in draw.tolist()}
        counts = np.array([len(membership[t] & drawn) for t in terms], dtype=float)
        probe_null_max = np.full(len(terms), -np.inf)
        for _ in range(n_null):
            inner = rng.choice(len(universe_list), size=len(query_list), replace=False)
            inner_set = {universe_list[i] for i in inner.tolist()}
            probe_null_max = np.maximum(probe_null_max, np.array(
                [len(membership[t] & inner_set) for t in terms], dtype=float))
        probe.append(int((counts > probe_null_max).sum()))

    n_terms = len(terms)
    per_term_rate = 1.0 / (int(n_null) + 1)
    n_supported = int(supported.sum())
    # Each term clears by chance with probability 1/(n_null+1), so a resource of
    # fifty terms yields 2.4 false passes on average. Counting one pass as
    # evidence would pass almost any list, so the count is judged against the
    # binomial the miss rate implies -- the same correction the SVG battery makes.
    p_value = float(binom.sf(n_supported - 1, n_terms, per_term_rate)) if n_terms else 1.0
    return {
        "checked": True,
        "n_terms": n_terms,
        "n_query": len(query_list),
        "n_universe": len(universe_list),
        "n_supported_terms": n_supported,
        "supported_fraction": float(supported.mean()),
        "supported_terms": [t for t, flag in zip(terms, supported) if flag][:200],
        "median_observed_overlap": float(np.median(observed)),
        "median_null_max_overlap": float(np.median(null_max)),
        "n_null": int(n_null),
        "per_term_miss_rate": per_term_rate,
        "expected_supported_under_null": n_terms * per_term_rate,
        "supported_count_p_value": p_value,
        "count_exceeds_null": bool(p_value <= per_term_rate),
        "probe_supported_counts": probe,
        "probe_supported_max": int(max(probe)) if probe else 0,
        "discriminates": bool(probe and n_supported > max(probe)),
        "power_note": (
            "the observed count exceeds what random lists of this size reach on "
            "this data, so a veto here would be about this list"
            if probe and n_supported > max(probe) else
            "random lists of this size reach the same count on this data, so a "
            "veto here says the axis cannot separate any list at this panel "
            "size and collection coverage, not that this list is wrong"),
        "null": "a query list of the same size drawn from the measured genes",
    }


def term_agreement_excess(
    terms_a: Iterable[str],
    terms_b: Iterable[str],
    universe_size: int,
    *,
    top_n: int = 10,
    n_null: int = 20,
    seed: int = 0,
) -> dict[str, Any]:
    """Do two methods' term lists agree more than two random selections?

    The overlap between two Top-N term lists was being reported on its own,
    which says nothing when a resource holds fifty terms and each list takes
    ten. The control is that same draw from that same resource.
    """
    first = _clean(terms_a)[:top_n]
    second = _clean(terms_b)[:top_n]
    if not first or not second:
        return {"observed": 0.0, "null_max": 0.0, "exceeds_all_random_draws": False,
                "n_null": int(n_null), "top_n": int(top_n),
                "reason": "one of the term lists is empty"}
    observed = len(set(first) & set(second)) / len(set(first) | set(second))
    rng = np.random.default_rng(seed)
    size = max(int(universe_size), len(first), len(second))
    draws = []
    for _ in range(n_null):
        left = set(rng.choice(size, size=len(first), replace=False).tolist())
        right = set(rng.choice(size, size=len(second), replace=False).tolist())
        draws.append(len(left & right) / len(left | right))
    null_max = float(max(draws))
    return {
        "observed": round(float(observed), 6),
        "null_max": round(null_max, 6),
        "exceeds_all_random_draws": bool(observed > null_max),
        "n_null": int(n_null),
        "top_n": int(top_n),
    }


@dataclass(frozen=True)
class PathwayFalsification:
    """Credence and resolution for a pathway enrichment result."""

    enrichment: dict[str, Any]
    agreement: dict[str, Any] | None = None
    schema_version: str = PATHWAY_FALSIFICATION_SCHEMA
    truth_used: bool = field(default=False, init=False)

    @property
    def hard_veto(self) -> list[str]:
        """Tests the result could have failed and did."""
        failed: list[str] = []
        if self.enrichment.get("checked") and not self.enrichment.get("count_exceeds_null"):
            failed.append("enrichment_excess")
        if self.agreement is not None and self.agreement.get("observed") is not None:
            if not self.agreement.get("exceeds_all_random_draws", True):
                failed.append("term_agreement")
        return failed

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "task": "pathway_enrichment",
            "truth_used": False,
            "verdict": {
                "enrichment": self.enrichment,
                "term_agreement": self.agreement,
                "resolution": {
                    "n_supported_terms": self.enrichment.get("n_supported_terms", 0),
                    "supported_fraction": self.enrichment.get("supported_fraction", 0.0),
                },
                "hard_veto": self.hard_veto,
            },
            "control": "a query gene list of the same size drawn from the measured "
                       "genes; membership shuffled, no coordinates involved",
            "note": "credence and resolution are separate: hard_veto says whether the "
                    "result survived tests it could have failed, n_supported_terms says "
                    "how many terms individually did",
        }


def evaluate_pathway_enrichment(
    query,
    gene_sets,
    universe,
    *,
    terms_a=None,
    terms_b=None,
    n_null: int = 20,
    seed: int = 0,
) -> PathwayFalsification:
    """Run the battery. Reads no labels."""
    enrichment = enrichment_excess(query, gene_sets, universe, n_null=n_null, seed=seed)
    agreement = None
    if terms_a is not None and terms_b is not None:
        agreement = term_agreement_excess(terms_a, terms_b, enrichment.get("n_terms", 0),
                                          n_null=n_null, seed=seed)
    return PathwayFalsification(enrichment=enrichment, agreement=agreement)
