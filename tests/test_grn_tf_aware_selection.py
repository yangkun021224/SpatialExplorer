"""TDD — GRN OPT-10 regression fix: TF-aware gene selection.

run_arboreto_grnboost2_adapter selects top-variance genes BEFORE intersecting the TF list. OPT-10's
curated human TF list dropped the high-expression pseudo-TFs (ENO1/PKM/RPL6) that were the only TFs
surviving the top-variance cut on large-transcriptome data (dlpfc 33538 genes) -> empty overlap ->
'no TF names overlap selected expression genes' -> GRN fallback (regression: full_run_2/3 dlpfc GRN
worked edges=3588, full_run_4 failed). Fix: _select_variable_genes must retain data-present TF genes
through the variance cut (mirrors OPT-19's LR-gene protection for CCI).
"""
import numpy as np

from spatial_explorer.core5.grn_adapters import _select_variable_genes


def _toy_adata(genes):
    import anndata as ad
    # G_high1/2/3 high variance; TF_low / G_low low variance (would be cut by top-3)
    X = np.array([
        [10.0, 8.0, 6.0, 1.0, 1.0],
        [0.0,  0.0, 0.0, 1.0, 1.0],
        [10.0, 8.0, 6.0, 1.0, 1.0],
        [0.0,  0.0, 0.0, 1.0, 1.0],
    ])
    a = ad.AnnData(X)
    a.var_names = genes
    return a


def test_top_variance_cut_drops_low_variance_tf_without_protection():
    genes = ["G_high1", "G_high2", "G_high3", "TF_low", "G_low"]
    out = _select_variable_genes(_toy_adata(genes), max_genes=3)
    kept = set(map(str, out.var_names))
    assert out.n_vars == 3
    assert "TF_low" not in kept  # low-variance TF is cut -> this is the bug condition


def test_protect_genes_retains_tf_through_variance_cut():
    genes = ["G_high1", "G_high2", "G_high3", "TF_low", "G_low"]
    out = _select_variable_genes(_toy_adata(genes), max_genes=3, protect_genes={"TF_low"})
    kept = set(map(str, out.var_names))
    assert out.n_vars == 3
    assert "TF_low" in kept              # protected TF survives the cut (the fix)
    assert "G_high1" in kept             # highest-variance target still kept (budget filled by variance)


def test_protect_genes_ignored_when_absent_from_data():
    genes = ["G_high1", "G_high2", "G_high3", "TF_low", "G_low"]
    # protecting a gene not in the data must not crash and must not change the top-variance result
    out = _select_variable_genes(_toy_adata(genes), max_genes=3, protect_genes={"NOT_PRESENT"})
    assert out.n_vars == 3
    assert "TF_low" not in set(map(str, out.var_names))
