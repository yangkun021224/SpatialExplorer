"""TDD — OPT-19: CCI gene export must pick genes by expression, not a positional head-slice.

Bug (Run-1, code-verified): the CCI template exported adata.X[:, :2000] + var_names[:2000]
(CellRanger chr1 file order, NOT HVG/expression). Ligand-receptor genes beyond index 2000
that pass the downstream %-expression filter (MIF/CD74/TGFBR...) were dropped -> few LR
pairs -> 0 significant -> F1=0. Fix: select the top-N genes by fraction-of-cells-expressing
(matches the downstream %-filter), so the biologically active LR genes survive.
"""
import numpy as np

from spatial_explorer.core5.cci_adapters import select_cci_gene_indices


def test_selects_high_expression_genes_not_positional():
    # 3 cells x 3 genes; fraction expressing: g0=1/3, g1=0, g2=3/3 -> top-1 must be g2 (not g0)
    X = np.array([[1, 0, 5], [0, 0, 3], [0, 0, 2]])
    assert select_cci_gene_indices(X, max_genes=1) == [2]


def test_returns_all_when_max_exceeds_n_genes():
    X = np.zeros((2, 3))
    assert select_cci_gene_indices(X, max_genes=10) == [0, 1, 2]


def test_indices_sorted_count_capped_and_zero_genes_excluded():
    X = np.array([[1, 1, 1, 0, 1]])  # genes 0,1,2,4 expressed; gene 3 never
    idx = select_cci_gene_indices(X, max_genes=3)
    assert idx == sorted(idx)
    assert len(idx) == 3
    assert 3 not in idx  # the never-expressed gene must not be chosen over expressed ones


def test_handles_sparse_matrix():
    import scipy.sparse as sp
    X = sp.csr_matrix(np.array([[0, 0, 7], [0, 0, 4], [1, 0, 9]]))  # g2 most expressed
    assert select_cci_gene_indices(X, max_genes=1) == [2]
