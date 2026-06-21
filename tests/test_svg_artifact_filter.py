"""C3: SVG ranking must exclude MT/MALAT1 technical-artifact genes.

On DLPFC 151508/151676 the top SVGs were dominated by mitochondrial genes,
which then contaminated the pathway input and predicted 'marker signatures'.
"""

import numpy as np
import pandas as pd
import anndata as ad

from spatial_explorer.core5.svg_adapters import (
    _drop_artifact_genes,
    _select_variance_input_genes,
)


def _adata(genes):
    X = np.random.RandomState(0).poisson(1, size=(30, len(genes))).astype(float)
    return ad.AnnData(X, var=pd.DataFrame(index=list(genes)))


def test_drops_mt_and_malat1_when_enough_genes_remain():
    genes = [f"GENE{i}" for i in range(60)] + ["MT-CO1", "MT-CO2", "MALAT1", "mt-Nd1"]
    out = _drop_artifact_genes(_adata(genes))
    names = set(out.var_names)
    assert {"MT-CO1", "MT-CO2", "MALAT1", "mt-Nd1"}.isdisjoint(names)
    assert "GENE0" in names and out.n_vars == 60


def test_filter_off_for_tiny_panel():
    # Fewer than 50 non-artifact genes would remain -> do NOT gut the panel.
    genes = ["MT-CO1", "MT-CO2"] + [f"G{i}" for i in range(10)]
    out = _drop_artifact_genes(_adata(genes))
    assert out.n_vars == 12  # unchanged


def test_selection_helper_excludes_mt():
    genes = [f"GENE{i}" for i in range(60)] + ["MT-ATP6", "MT-ND4"]
    out = _select_variance_input_genes(_adata(genes), max_genes=100)
    assert "MT-ATP6" not in set(out.var_names)


def test_no_variance_prefilter_keeps_low_variance_genes():
    """SVG input selection must NOT pre-rank by VARIANCE (audit-confirmed metric-suppressor).

    Variance pre-selection restricts the SVG tool to the HVG pool, so a low-variance-but-
    spatially-coherent marker can never be ranked -> the SVG selection collapses to a subset of
    HVG and cannot beat an HVG baseline (the benchmark's core comparison). After the fix the
    helper keeps ALL expressed genes and lets the SVG tool's own spatial statistic rank them.
    """
    rng = np.random.RandomState(0)
    X = (rng.poisson(5, size=(40, 80)).astype(float) * 10.0)   # 80 high-variance genes
    low_var = np.full((40, 1), 2.0)                            # expressed, ~zero variance
    low_var[0, 0] = 3.0
    X = np.hstack([X, low_var])
    genes = [f"HV{i}" for i in range(80)] + ["LOWVAR_SPATIAL"]
    a = ad.AnnData(X, var=pd.DataFrame(index=genes))
    out = _select_variance_input_genes(a, max_genes=20)   # legacy: would keep only top-20 by variance
    assert "LOWVAR_SPATIAL" in set(out.var_names), "low-variance gene was variance-pre-filtered (the bug)"
    assert out.n_vars == 81, "all expressed genes must be kept (no variance truncation)"
