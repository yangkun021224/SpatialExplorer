"""Tests for biology weak-supervision domain selection (Plan A, verdict B = gated).

The selection rule is blind (no GT): a literature marker panel -> per-spot argmax-layer
pseudo-labels -> ARI agreement with a candidate clustering. Higher agreement = more
consistent with known tissue biology. Gated ON only when the panel fits the data
(enough markers present AND candidate K consistent with the panel's expected domains);
otherwise the product falls back to the existing PAS behavior (no regression).
"""
import numpy as np

from spatial_explorer.agent_runtime.biology_markers import (
    MarkerPanel,
    compute_marker_agreement,
    biology_gate_ok,
    marker_agreement_for_columns,
    pas_biology_select,
)
from spatial_explorer.agents.orchestrator import Orchestrator


def _blocky_expression():
    """30 spots, 3 marker genes; block i (10 spots) expresses gene i strongly."""
    genes = ["GENE_A", "GENE_B", "GENE_C"]
    X = np.full((30, 3), 0.1, dtype=float)
    true = []
    for bi, lab in enumerate(["A", "B", "C"]):
        X[bi * 10:(bi + 1) * 10, bi] = 5.0
        true += [lab] * 10
    panel = {"A": ["GENE_A"], "B": ["GENE_B"], "C": ["GENE_C"]}
    return X, genes, np.array(true), panel


def test_marker_agreement_higher_for_biologically_aligned_labels():
    X, genes, true, panel = _blocky_expression()
    good = compute_marker_agreement(true, X, genes, panel)["marker_agreement"]

    shuffled = true.copy()
    np.random.RandomState(0).shuffle(shuffled)
    bad = compute_marker_agreement(shuffled, X, genes, panel)["marker_agreement"]

    assert good is not None and bad is not None
    assert good > 0.9            # clustering matching marker biology -> near-perfect
    assert good > bad            # and strictly better than a scrambled clustering


def test_marker_agreement_none_when_no_markers_present():
    X, genes, true, _ = _blocky_expression()
    # panel genes absent from the data -> cannot form a prior -> None
    out = compute_marker_agreement(true, X, genes, {"A": ["NOT_PRESENT"]})
    assert out["marker_agreement"] is None
    assert out["n_markers_found"] == 0


def test_gate_off_when_k_inconsistent_with_panel():
    panel = MarkerPanel(name="dlpfc", markers={"L1": ["AQP4"]}, expected_k=7, k_tolerance=1)
    # K=5 (sample-2, no L1/L2) is far from the panel's expected 7 -> gate OFF (the verdict trap)
    assert biology_gate_ok(panel, candidate_k=5, n_markers_found=6) is False
    # K=7 full cortex matches the panel -> gate ON
    assert biology_gate_ok(panel, candidate_k=7, n_markers_found=6) is True
    # too few markers found -> OFF even if K matches
    assert biology_gate_ok(panel, candidate_k=7, n_markers_found=1) is False


def test_select_biology_does_not_override_clear_pas_winner():
    # live DLPFC-151673 fix: graphst is the clear PAS winner (gap 0.04 >> tie margin), so biology
    # must NOT override it even though biology prefers stagate.
    cols = ["graphst_domains", "stagate_domains"]
    pas = {"graphst_domains": 0.01, "stagate_domains": 0.05}
    agree = {"graphst_domains": 0.30, "stagate_domains": 0.60}
    pick = Orchestrator._select_best_domain_col(
        cols, "", None, col_pas=pas, col_marker_agreement=agree)
    assert pick == "graphst_domains"


def test_select_biology_breaks_a_genuine_pas_tie():
    # PAS-indistinguishable (within tie margin) -> biology breaks the tie toward stagate
    cols = ["graphst_domains", "stagate_domains"]
    pas = {"graphst_domains": 0.010, "stagate_domains": 0.015}
    agree = {"graphst_domains": 0.30, "stagate_domains": 0.60}
    pick = Orchestrator._select_best_domain_col(
        cols, "", None, col_pas=pas, col_marker_agreement=agree)
    assert pick == "stagate_domains"


def test_select_unchanged_when_no_marker_agreement():
    # regression guard: without marker agreement, min-PAS behaviour is preserved
    cols = ["graphst_domains", "stagate_domains"]
    pas = {"graphst_domains": 0.01, "stagate_domains": 0.05}
    pick = Orchestrator._select_best_domain_col(cols, "", None, col_pas=pas)
    assert pick == "graphst_domains"


# ── the gated glue: marker_agreement_for_columns (resolve panel + per-col agreement + gate) ──

def _panel3():
    return MarkerPanel(
        name="test3", markers={"A": ["GENE_A"], "B": ["GENE_B"], "C": ["GENE_C"]},
        expected_k=3, k_tolerance=1,
    )


def test_glue_returns_per_column_agreement_when_gated_on():
    X, genes, true, _ = _blocky_expression()
    bad = true.copy(); np.random.RandomState(0).shuffle(bad)
    label_by_col = {"good_domains": true, "bad_domains": bad}
    out = marker_agreement_for_columns(label_by_col, X, genes, _panel3(), candidate_k=3)
    assert out is not None
    assert out["good_domains"] > out["bad_domains"]
    assert out["good_domains"] > 0.9


def test_glue_gated_off_returns_none_on_k_mismatch():
    X, genes, true, _ = _blocky_expression()
    label_by_col = {"good_domains": true}
    # candidate K=10 is far from the panel's expected 3 -> gate OFF -> None (caller uses PAS)
    out = marker_agreement_for_columns(label_by_col, X, genes, _panel3(), candidate_k=10)
    assert out is None


def test_glue_returns_none_when_no_panel():
    X, genes, true, _ = _blocky_expression()
    out = marker_agreement_for_columns({"c": true}, X, genes, None, candidate_k=3)
    assert out is None


# ── edge-case regression guards (harden the shipped Plan A code) ──

def test_marker_agreement_handles_sparse_expression():
    from scipy.sparse import csr_matrix
    X, genes, true, panel = _blocky_expression()
    dense = compute_marker_agreement(true, X, genes, panel)["marker_agreement"]
    sparse = compute_marker_agreement(true, csr_matrix(X), genes, panel)["marker_agreement"]
    assert dense is not None and sparse is not None
    assert abs(dense - sparse) < 1e-9          # toarray path matches dense


def test_marker_agreement_with_partially_present_panel():
    X, genes, true, _ = _blocky_expression()
    # one layer's markers present, another layer's absent -> prior formed from present layers only
    panel = {"A": ["GENE_A"], "B": ["GENE_B"], "Z": ["MISSING_GENE"]}
    out = compute_marker_agreement(true, X, genes, panel)
    assert out["marker_agreement"] is not None
    assert out["n_markers_found"] == 2         # GENE_A + GENE_B present, MISSING_GENE absent


def test_gate_k_boundary_is_inclusive_of_tolerance():
    panel = MarkerPanel(name="x", markers={"L": ["G"]}, expected_k=7, k_tolerance=1)
    assert biology_gate_ok(panel, candidate_k=6, n_markers_found=5) is True   # |6-7|=1 == tol
    assert biology_gate_ok(panel, candidate_k=8, n_markers_found=5) is True   # |8-7|=1 == tol
    assert biology_gate_ok(panel, candidate_k=9, n_markers_found=5) is False  # |9-7|=2 > tol


# ── pas_biology_select: biology only BREAKS TIES, never overrides a clear PAS winner ──

def test_pas_biology_defers_to_clear_pas_winner():
    # real tool case (151673): graphst PAS clearly < stagate (gap 0.018 > margin) -> use graphst,
    # even though biology prefers stagate. This is the bug the live run exposed.
    col, basis = pas_biology_select(
        ["graphst", "stagate"],
        col_pas={"graphst": 0.015, "stagate": 0.033},
        col_marker_agreement={"graphst": 0.30, "stagate": 0.60},
        tie_margin=0.012,
    )
    assert col == "graphst" and basis == "blind_pas"


def test_pas_biology_breaks_a_genuine_pas_tie():
    # seed-like case: PAS indistinguishable (within margin) -> biology breaks the tie
    col, basis = pas_biology_select(
        ["a", "b"],
        col_pas={"a": 0.010, "b": 0.015},
        col_marker_agreement={"a": 0.20, "b": 0.55},
        tie_margin=0.012,
    )
    assert col == "b" and basis == "blind_biology"


def test_pas_biology_uses_pas_when_no_biology():
    col, basis = pas_biology_select(
        ["a", "b"], col_pas={"a": 0.010, "b": 0.015}, col_marker_agreement=None, tie_margin=0.012)
    assert col == "a" and basis == "blind_pas"


def test_pas_biology_none_without_pas():
    col, basis = pas_biology_select(["a"], col_pas=None, col_marker_agreement={"a": 0.5})
    assert col is None and basis is None
