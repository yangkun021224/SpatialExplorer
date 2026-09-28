"""GraphST runs under BenchmarkST's run_GraphST configuration (prereg sdd_v3_deploy_pool_20260925, correction 2):
every gene, the package's own PCA / mclust seeds (42 / 2020), and only the training seed following the restart.
The earlier wrapper settings stay reachable through SE_GRAPHST_MIN_CELLS=50 SE_GRAPHST_CLUSTER_SEEDS=restart.

Both the matrix runner and the agent's runtime template are executed here with GraphST, PCA and mclust stubbed,
and the test checks what they were called with.
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _toy_adata(n=30, g=12):
    import anndata as ad

    rng = np.random.default_rng(0)
    a = ad.AnnData(X=rng.poisson(2.0, size=(n, g)).astype(np.float32))
    a.obs_names = [f"s{i}" for i in range(n)]
    a.var_names = [f"g{j}" for j in range(g)]
    a.obsm["spatial"] = np.array([[i % 6, i // 6] for i in range(n)], dtype=float)
    return a


@pytest.fixture
def stubs(monkeypatch):
    """Stub GraphST (training, refine_label), sklearn's PCA, mclust and scanpy's gene filter; record the calls."""
    import scanpy as sc
    import sklearn.decomposition

    calls = {"filter_genes": [], "pca": [], "mclust": [], "train_seed": []}

    class _GraphST:
        def __init__(self, adata, device=None, random_seed=41, **_):
            calls["train_seed"].append(random_seed)
            self.adata = adata

        def train(self):
            self.adata.obsm["emb"] = np.random.default_rng(1).normal(size=(self.adata.n_obs, 8))
            return self.adata

    pkg = types.ModuleType("GraphST")
    pkg.GraphST = types.SimpleNamespace(GraphST=_GraphST)
    utils = types.ModuleType("GraphST.utils")
    utils.refine_label = lambda adata, radius=50, key="label": [str(x) for x in adata.obs[key]]
    utils.clustering = lambda *a, **k: (_ for _ in ()).throw(AssertionError("leiden fallback must not run"))
    pkg.utils = utils
    monkeypatch.setitem(sys.modules, "GraphST", pkg)
    monkeypatch.setitem(sys.modules, "GraphST.utils", utils)

    class _PCA:
        def __init__(self, n_components=None, random_state=None):
            calls["pca"].append(random_state)

        def fit_transform(self, x):
            return np.asarray(x)[:, :2]

    monkeypatch.setattr(sklearn.decomposition, "PCA", _PCA)
    monkeypatch.setattr(sc.pp, "filter_genes", lambda adata, **kw: calls["filter_genes"].append(kw))

    def _mclust(emb, obs_names, n_clusters, seed, model_name="EEE"):
        calls["mclust"].append(seed)
        return pd.Series(np.arange(len(obs_names)) % n_clusters + 1, index=list(obs_names))

    calls["mclust_fn"] = _mclust
    return calls


def _run_runner(monkeypatch, calls, seed=7):
    monkeypatch.syspath_prepend(str(ROOT / "baselines" / "runners"))
    import graphst_runner

    monkeypatch.setattr(graphst_runner, "mclust_via_subprocess", calls["mclust_fn"])
    a = _toy_adata()
    col, method = graphst_runner.run(a, 3, seed)
    assert col == "graphst_domains" and method == "GraphST+mclust"
    assert a.obs[col].nunique() == 3


def test_runner_defaults_follow_benchmarkst(monkeypatch, stubs):
    monkeypatch.delenv("SE_GRAPHST_MIN_CELLS", raising=False)
    monkeypatch.delenv("SE_GRAPHST_CLUSTER_SEEDS", raising=False)
    _run_runner(monkeypatch, stubs, seed=7)
    assert stubs["filter_genes"] == []          # every gene
    assert stubs["train_seed"] == [7]           # the restart seed drives training only
    assert stubs["pca"] == [42] and stubs["mclust"] == [2020]


def test_runner_old_wrapper_settings_via_env(monkeypatch, stubs):
    monkeypatch.setenv("SE_GRAPHST_MIN_CELLS", "50")
    monkeypatch.setenv("SE_GRAPHST_CLUSTER_SEEDS", "restart")
    _run_runner(monkeypatch, stubs, seed=7)
    assert stubs["filter_genes"] == [{"min_cells": 50}]
    assert stubs["train_seed"] == [7] and stubs["pca"] == [7] and stubs["mclust"] == [7]


def _run_template(monkeypatch, tmp_path, calls, seeds="3"):
    import torch
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    common = types.ModuleType("_common")
    common.mclust_via_subprocess = calls["mclust_fn"]
    monkeypatch.setitem(sys.modules, "_common", common)
    monkeypatch.setenv("SPATIAL_EXPLORER_GRAPHST_SEEDS", seeds)
    monkeypatch.setenv("CUBLAS_WORKSPACE_CONFIG", ":4096:8")   # the template only setdefault()s it
    fn = AnalystAgent._runtime_code_template_override
    code = getattr(fn, "__func__", fn)("graphst", "")
    det = (torch.are_deterministic_algorithms_enabled(), torch.is_deterministic_algorithms_warn_only_enabled())
    cudnn = (torch.backends.cudnn.deterministic, torch.backends.cudnn.benchmark)
    a = _toy_adata()
    try:
        exec(compile(code, "<graphst template>", "exec"), {"adata": a, "output_h5ad_path": str(tmp_path / "out.h5ad")})
    finally:
        torch.use_deterministic_algorithms(det[0], warn_only=det[1])
        torch.backends.cudnn.deterministic, torch.backends.cudnn.benchmark = cudnn
    assert a.obs["graphst_domains"].nunique() == 7   # the template's default K (the agent rewrites it per dataset)


def test_runtime_template_defaults_follow_benchmarkst(monkeypatch, tmp_path, stubs):
    monkeypatch.delenv("SE_GRAPHST_MIN_CELLS", raising=False)
    monkeypatch.delenv("SE_GRAPHST_CLUSTER_SEEDS", raising=False)
    _run_template(monkeypatch, tmp_path, stubs, seeds="3,4")
    assert stubs["filter_genes"] == []
    assert stubs["train_seed"] == [3, 4]
    assert stubs["pca"] == [42, 42] and stubs["mclust"] == [2020, 2020]


def test_runtime_template_old_wrapper_settings_via_env(monkeypatch, tmp_path, stubs):
    monkeypatch.setenv("SE_GRAPHST_MIN_CELLS", "50")
    monkeypatch.setenv("SE_GRAPHST_CLUSTER_SEEDS", "restart")
    _run_template(monkeypatch, tmp_path, stubs, seeds="3,4")
    assert stubs["filter_genes"] == [{"min_cells": 50}]
    assert stubs["train_seed"] == [3, 4] and stubs["pca"] == [3, 4] and stubs["mclust"] == [3, 4]


def test_graphst_bst_runner_is_the_same_run():
    sys.path.insert(0, str(ROOT / "baselines" / "runners"))
    try:
        import graphst_bst_runner
        import graphst_runner
    finally:
        sys.path.remove(str(ROOT / "baselines" / "runners"))
    assert graphst_bst_runner.run is graphst_runner.run
