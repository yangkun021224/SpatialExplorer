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


# --- OPT-19 round-2: LR-database awareness ---------------------------------------------------
# Pure top-N-by-expression systematically drops true ligand/receptor genes (they are
# low-expression, not housekeeping) when the gene budget cuts the matrix (IPMN 19730->10000,
# MOSTA 22385->10000 both trigger it). When var_names + lr_genes are supplied, known LR genes
# must be PROTECTED from the cut, then the rest of the budget filled by expression.
from spatial_explorer.core5.cci_adapters import load_cci_lr_gene_symbols


def test_lr_gene_protected_over_higher_expression_nonlr():
    # gene0 MIF (LR, frac .25) must beat higher-expression non-LR genes when LR-aware
    X = np.array([[1, 1, 1], [0, 1, 1], [0, 1, 0], [0, 1, 0]])  # frac: MIF .25, ACTB 1.0, GAPDH .5
    var_names = ["MIF", "ACTB", "GAPDH"]
    assert select_cci_gene_indices(X, max_genes=2, var_names=var_names, lr_genes={"MIF"}) == [0, 1]
    # contrast: without LR info, pure expression drops MIF
    assert select_cci_gene_indices(X, max_genes=2) == [1, 2]


def test_lr_protected_exceeding_budget_keeps_most_expressed_lr():
    X = np.array([[1, 1, 1, 1]])  # all expressed (frac 1.0)
    var_names = ["MIF", "TGFB1", "ACTB", "GAPDH"]
    idx = select_cci_gene_indices(X, max_genes=2, var_names=var_names, lr_genes={"MIF", "TGFB1", "ACTB"})
    assert len(idx) == 2 and set(idx).issubset({0, 1, 2}) and 3 not in idx  # only LR genes kept


def test_lr_match_is_case_insensitive_for_mouse_symbols():
    # mouse Title-case symbol Tgfb1 must match the upper-cased LR set
    X = np.array([[1, 1], [0, 1]])  # Tgfb1 frac .5 (lower), Actb frac 1.0
    assert select_cci_gene_indices(X, max_genes=1, var_names=["Tgfb1", "Actb"], lr_genes={"TGFB1"}) == [0]


def test_load_cci_lr_gene_symbols_nonempty_uppercased():
    syms = load_cci_lr_gene_symbols()
    assert "TGFB1" in syms and "TGFBR1" in syms
    assert all(s == s.upper() for s in syms)
    assert len(syms) > 500  # CellNEST (~1590) ∪ CellPhoneDB (~1354)
