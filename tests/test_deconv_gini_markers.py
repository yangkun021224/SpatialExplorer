"""TDD — OPT-18 ①: deconv DWLS signature must use cell-type-specific Gini markers.

Bug (Run-1 seqFISH+, code-verified): run_spatialdwls_deconvolution_adapter fed ALL
variance-selected HVGs (deconvolution_adapters.py:1857 sign_genes <- rownames(ref_counts))
to makeSignMatrixDWLSfromMatrix, and _select_hvg (636-649) ranks by RAW variance — which is
mean-coupled, so it keeps high-count housekeeping genes, not type-specific markers. Result:
an over-smoothed signature -> proportions JSD 0.156 vs the 0.064 SpatialDWLS target (argmax
still 98.6% correct, so this is a sharpness/calibration miss, not a wrong call).

The Giotto SpatialDWLS protocol selects markers by the Gini index (gene concentrated in few
cell types = specific). This helper computes that deterministically in Python (no Giotto-API
version risk) and restricts the signature genes to the per-type marker union; the R side is
unchanged (it builds the signature from whatever genes the CSV carries). A safe fallback to
all genes guarantees the R min_shared_genes floor is never starved. (③ cluster-aware
runDWLSDeconv is deferred — it conflicts with max_spots=120 / hard-crash risk.)
"""
import numpy as np
import scipy.sparse as sp

from spatial_explorer.core5.deconvolution_adapters import (
    select_gini_markers,
    _gini_coefficient,
)


def test_gini_coefficient_specific_vs_uniform():
    assert _gini_coefficient([1, 0, 0]) > 0.5   # concentrated in one type -> specific
    assert _gini_coefficient([5, 5, 5]) == 0.0  # uniform across types -> not a marker
    assert _gini_coefficient([0, 0, 0]) == 0.0  # no expression -> 0


def test_selects_specific_excludes_ubiquitous():
    labels = ["A"] * 4 + ["B"] * 4 + ["C"] * 4
    X = np.zeros((12, 4))
    X[0:4, 0] = 10   # gene0 specific to A
    X[4:8, 1] = 10   # gene1 specific to B
    X[8:12, 2] = 10  # gene2 specific to C
    X[:, 3] = 5      # gene3 ubiquitous (housekeeping) -> must be dropped
    idx = select_gini_markers(X, labels, top_n_per_type=1, min_markers=1)
    assert 0 in idx and 1 in idx and 2 in idx
    assert 3 not in idx


def test_fallback_to_all_when_too_few_markers():
    labels = ["A"] * 3 + ["B"] * 3
    X = np.ones((6, 5))  # nothing is specific -> no Gini markers qualify
    idx = select_gini_markers(X, labels, top_n_per_type=2, min_markers=4)
    assert idx == list(range(5))  # never starve the R signature below min_shared_genes


def test_single_type_returns_all():
    X = np.random.default_rng(1).random((5, 7))
    assert select_gini_markers(X, ["A"] * 5, top_n_per_type=3, min_markers=1) == list(range(7))


def test_sparse_input_supported():
    labels = ["A"] * 4 + ["B"] * 4
    X = np.zeros((8, 3))
    X[0:4, 0] = 10
    X[4:8, 1] = 10
    X[:, 2] = 3
    idx = select_gini_markers(sp.csr_matrix(X), labels, top_n_per_type=1, min_markers=1)
    assert 0 in idx and 1 in idx and 2 not in idx
