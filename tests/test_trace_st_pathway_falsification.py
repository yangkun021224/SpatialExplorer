"""The pathway axis must refuse a list it cannot tell from a random one.

Layer 4 puts credence on an enrichment result only when the called terms beat
query lists of the same size drawn from the measured genes. These lock the two
directions that matter: a coherent list passes, a random list is vetoed. Without
the second the layer would pass anything.
"""
from __future__ import annotations

import numpy as np
import pytest

from trace_st.falsification import enrichment_excess, evaluate_pathway_enrichment


@pytest.fixture
def resource():
    """A small resource with disjoint terms over a universe of measured genes."""
    universe = [f"G{i:04d}" for i in range(2000)]
    gene_sets = {f"TERM{t}": universe[t * 40:(t + 1) * 40] for t in range(30)}
    return universe, gene_sets


def test_a_coherent_query_beats_the_random_control(resource):
    universe, gene_sets = resource
    # Eight whole terms: the kind of list enrichment is supposed to reward.
    query = [g for t in range(8) for g in gene_sets[f"TERM{t}"]]
    result = enrichment_excess(query, gene_sets, universe, n_null=20, seed=0)
    assert result["checked"]
    assert result["n_supported_terms"] >= 8
    assert result["count_exceeds_null"]


def test_a_query_hitting_too_few_terms_is_vetoed_however_clean_it_is(resource):
    """The count gate needs breadth, not just a clean hit -- a real limitation.

    Three whole terms out of a thirty-term resource are supported individually
    and still fail: the binomial on the count expects 30/21 = 1.4 by chance, and
    three is not enough above that. So a query that is genuinely enriched in a
    couple of terms is refused credence. The same shape refused three of ten
    real DLPFC clusters, whose supported counts were 19, 20 and 22 against an
    expectation of 16.3. Conservative in the safe direction, but it means an
    empty verdict is not evidence the query is incoherent.
    """
    universe, gene_sets = resource
    query = gene_sets["TERM0"] + gene_sets["TERM1"] + gene_sets["TERM2"]
    result = enrichment_excess(query, gene_sets, universe, n_null=20, seed=0)
    assert result["n_supported_terms"] >= 3      # each term does clear its own null
    assert not result["count_exceeds_null"]      # and the count still does not


def test_a_random_query_is_vetoed(resource):
    universe, gene_sets = resource
    rng = np.random.default_rng(0)
    vetoed = 0
    for trial in range(10):
        query = [universe[i] for i in rng.choice(len(universe), 120, replace=False)]
        verdict = evaluate_pathway_enrichment(query, gene_sets, universe,
                                              n_null=20, seed=trial)
        vetoed += bool(verdict.hard_veto)
    # Each term clears by chance at 1/(n_null+1); the binomial gate on the count
    # is what stops that adding up to a passing verdict.
    assert vetoed >= 8, f"only {vetoed}/10 random queries vetoed"


def test_the_universe_is_the_measured_genes_not_the_resource(resource):
    """Terms are cut to what the assay saw, so panel coverage cannot pass a term."""
    universe, gene_sets = resource
    measured = universe[:200]                       # a small panel
    result = enrichment_excess(gene_sets["TERM0"][:20], gene_sets, measured,
                               n_null=20, seed=0)
    assert result["checked"]
    assert result["n_universe"] == len(measured)
    assert result["n_terms"] <= 5                   # only terms with a measured member


def test_a_query_too_short_to_test_says_so(resource):
    universe, gene_sets = resource
    result = enrichment_excess(universe[:2], gene_sets, universe, n_null=20)
    assert result["checked"] is False
    assert "reason" in result


def test_no_truth_is_read(resource):
    universe, gene_sets = resource
    verdict = evaluate_pathway_enrichment(gene_sets["TERM0"], gene_sets, universe,
                                          n_null=20, seed=0)
    assert verdict.truth_used is False
    assert verdict.to_dict()["truth_used"] is False


# The producer that walks a run directory stayed behind: it reads the TRACE-ST
# artifact layout, and this project writes its own. The battery itself is what
# was imported, and its tests are above. The integration is written fresh
# against this project's outputs rather than carried over.
