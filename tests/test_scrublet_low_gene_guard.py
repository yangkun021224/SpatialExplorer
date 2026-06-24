"""TDD — scrublet must skip CLEANLY on very-low-gene panels (e.g. 160-gene MERFISH).

run4 hypothalamic (160 genes): scrublet's PCA degenerated ("nonzero on 0d arrays") through every
candidate n_prin_comps, raising a scary RuntimeError each run (caught upstream, QC unaffected, but
recurs on every low-gene MERFISH slice in the 19-set). A pre-loop low-gene guard skips with a clear
reason instead of grinding. Guard fires BEFORE scrublet PCA, so no scrublet internals are exercised.
"""
import anndata as ad
import numpy as np
import pytest

from spatial_explorer.core5.qc_adapters import run_scrublet_qc_trial


def _low_gene_h5ad(tmp_path, n_genes):
    X = (np.arange(100 * n_genes, dtype=float) % 5).reshape(100, n_genes)
    a = ad.AnnData(X)
    a.var_names = [f"g{i}" for i in range(n_genes)]
    a.obs_names = [f"c{i}" for i in range(100)]
    h5 = tmp_path / f"low{n_genes}.h5ad"
    a.write_h5ad(h5)
    return h5


def test_low_gene_panel_skips_cleanly(tmp_path):
    h5 = _low_gene_h5ad(tmp_path, 50)   # 50 < default 200
    with pytest.raises(RuntimeError, match=r"scrublet doublet detection skipped: 50 genes"):
        run_scrublet_qc_trial(tmp_path / "out", h5ad_path=h5)


def test_threshold_is_env_overridable(tmp_path, monkeypatch):
    monkeypatch.setenv("SPATIAL_EXPLORER_QC_SCRUBLET_MIN_GENES", "300")
    h5 = _low_gene_h5ad(tmp_path, 50)
    with pytest.raises(RuntimeError, match=r"< SPATIAL_EXPLORER_QC_SCRUBLET_MIN_GENES=300"):
        run_scrublet_qc_trial(tmp_path / "out2", h5ad_path=h5)
