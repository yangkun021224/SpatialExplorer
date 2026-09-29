"""The lambda-0.8 BANKSY runner keeps at most SE_BANKSY_MAX_GENES (default 2,000) genes: above the cap it builds its
matrix from the most variable ones (on mosta_e105_cci every one of 22,385 dense genes took 16.5 GB, 2026-09-28).
At or below the cap it must be the old runner exactly -- the same object goes in -- which covers every other
run19 dataset (STARmap 1,020 genes, retina 500, hypothalamus 160)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "baselines" / "runners"))


def _adata(n_obs=300, n_vars=120, seed=0):
    import anndata as ad

    rng = np.random.default_rng(seed)
    grid = np.array([(i % 20, i // 20) for i in range(n_obs)], dtype=float)
    region = (grid[:, 0] >= 10).astype(int)
    counts = rng.poisson(1.0 + 4.0 * np.outer(region, rng.random(n_vars) > 0.7), size=(n_obs, n_vars))
    a = ad.AnnData(np.log1p(counts / counts.sum(1, keepdims=True).clip(1) * 1e4).astype(np.float32))
    a.obs_names = [f"c{i}" for i in range(n_obs)]
    a.var_names = [f"g{j}" for j in range(n_vars)]
    a.obsm["spatial"] = grid
    return a


def test_within_the_cap_the_same_object_goes_to_banksy(monkeypatch):
    import banksy_runner

    monkeypatch.delenv("SE_BANKSY_MAX_GENES", raising=False)
    a = _adata(n_vars=120)
    assert banksy_runner._banksy_gene_cap() == 2000
    assert banksy_runner._banksy_input(a) is a


def test_above_the_cap_the_most_variable_genes_go_and_the_input_is_untouched(monkeypatch):
    import banksy_runner
    import scanpy as sc

    monkeypatch.setenv("SE_BANKSY_MAX_GENES", "50")
    a = _adata(n_vars=120)
    before = a.var.columns.tolist()
    sub = banksy_runner._banksy_input(a)
    expected = sc.pp.highly_variable_genes(a, n_top_genes=50, flavor="seurat", inplace=False)["highly_variable"]
    assert sub is not a and sub.n_vars == 50 and sub.n_obs == a.n_obs
    assert list(sub.var_names) == list(a.var_names[expected.to_numpy()])
    assert list(sub.obs_names) == list(a.obs_names)
    assert a.n_vars == 120 and a.var.columns.tolist() == before


def test_zero_turns_the_cap_off(monkeypatch):
    import banksy_runner

    monkeypatch.setenv("SE_BANKSY_MAX_GENES", "0")
    a = _adata(n_vars=120)
    assert banksy_runner._banksy_gene_cap() is None
    assert banksy_runner._banksy_input(a) is a


@pytest.mark.parametrize("cap, expect_cols", [("50", 150), ("2000", 360)])
def test_run_builds_banksy_on_the_capped_genes_and_labels_the_input(monkeypatch, capsys, cap, expect_cols):
    from threadpoolctl import threadpool_limits

    import banksy_runner

    monkeypatch.setenv("SE_BANKSY_MAX_GENES", cap)
    a = _adata(n_vars=120)
    with threadpool_limits(limits=1):
        col, method = banksy_runner.run(a, n_clusters=2, seed=0)
    out = capsys.readouterr().out
    assert f"feature matrix shape: ({a.n_obs}, {expect_cols})" in out     # [X, neighbour mean, AGF] per gene
    assert col == "banksy_domains" and a.obs[col].notna().all() and len(a.obs[col]) == a.n_obs
    assert ("HVGs" in method) == (cap == "50")
