"""BANKSY's paper configuration for Visium DLPFC (prereg sdd_v3_deploy_pool_20260925, correction 3), executed for real
on a small striped tissue: the calls BANKSY receives are recorded by pass-through spies."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
pytest.importorskip("banksy")


def _striped(n_side=18, n_genes=2200, seed=0):
    import anndata as ad

    rng = np.random.default_rng(seed)
    xs, ys = np.meshgrid(np.arange(n_side), np.arange(n_side))
    xy = np.column_stack([xs.ravel() * 100.0 + (ys.ravel() % 2) * 50.0, ys.ravel() * 86.6])
    domain = np.minimum(xs.ravel() * 3 // n_side, 2)                 # three vertical stripes
    lam = rng.gamma(2.0, 0.5, size=(3, n_genes))
    lam[:, :30] *= np.array([[8.0], [1.0], [0.2]])                   # a few domain markers
    lam[:, 30:60] *= np.array([[0.2], [8.0], [1.0]])
    X = rng.poisson(lam[domain]).astype(np.float32)
    a = ad.AnnData(X=X)
    a.obs_names = [f"s{i}" for i in range(a.n_obs)]
    a.var_names = [f"g{j}" for j in range(n_genes)]
    a.obsm["spatial"] = xy
    return a, domain


def test_run_paper_calls_banksy_with_the_papers_settings(monkeypatch):
    import banksy.embed_banksy as emb
    import banksy.initialize_banksy as ini

    seen: dict = {}
    real_init, real_gen = ini.initialize_banksy, emb.generate_banksy_matrix

    def spy_init(adata, **kw):
        seen["n_vars"], seen["max_x"] = adata.n_vars, float(np.asarray(adata.X.max()))
        seen["num_neighbours"], seen["max_m"] = kw.get("num_neighbours"), kw.get("max_m")
        return real_init(adata, **kw)

    def spy_gen(adata, banksy_dict, **kw):
        seen["lambda_list"] = kw.get("lambda_list")
        return real_gen(adata, banksy_dict, **kw)

    monkeypatch.setattr(ini, "initialize_banksy", spy_init)
    monkeypatch.setattr(emb, "generate_banksy_matrix", spy_gen)
    monkeypatch.syspath_prepend(str(ROOT / "baselines" / "runners"))
    import banksy_runner

    from threadpoolctl import threadpool_limits

    a, _ = _striped()
    # One BLAS thread: late in the full suite, with other native thread pools already started in this process,
    # BANKSY's randomized-SVD PCA deadlocked inside scipy.linalg.lu (2026-09-28). Matrix and runtime calls run
    # in fresh processes and are unaffected.
    with threadpool_limits(limits=1):
        col, method = banksy_runner.run_paper(a, 3, 0)
    assert col == "banksy_domains" and "paper" in method
    assert seen["num_neighbours"] == 18 and seen["max_m"] == 1 and seen["lambda_list"] == [0.2]
    assert seen["n_vars"] == 2000                                     # 2,000 highly variable genes
    assert seen["max_x"] > 20                                         # median-library scaled counts, not log1p
    assert a.obs[col].nunique() == 3


def test_banksy_paper_runner_is_run_paper():
    sys.path.insert(0, str(ROOT / "baselines" / "runners"))
    try:
        import banksy_paper_runner
        import banksy_runner
    finally:
        sys.path.remove(str(ROOT / "baselines" / "runners"))
    assert banksy_paper_runner.run is banksy_runner.run_paper


def _exec_banksy_template(monkeypatch, tmp_path, platform):
    """Execute the runtime BANKSY template with a stub runner module; return which entry point it called."""
    import types
    from types import SimpleNamespace

    import pandas as pd
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    called = []

    def _fake(name):
        def _run(adata, n_clusters, seed):
            called.append(name)
            adata.obs["banksy_domains"] = pd.Series(
                (np.arange(adata.n_obs) % n_clusters).astype(str), index=adata.obs_names).astype("category")
            return "banksy_domains", f"stub-{name}"
        return _run

    stub = types.ModuleType("baselines.runners.banksy_runner")
    stub.run, stub.run_paper = _fake("run"), _fake("run_paper")
    monkeypatch.setitem(sys.modules, "baselines.runners.banksy_runner", stub)
    monkeypatch.setenv("SPATIAL_EXPLORER_GRAPHST_SEEDS", "0")
    fn = AnalystAgent._baseline_runner_direct_template
    code = getattr(fn, "__func__", fn)("banksy", platform_context=SimpleNamespace(platform=platform))
    a, _ = _striped(n_side=8, n_genes=50)
    monkeypatch.chdir(ROOT)
    exec(compile(code, "<banksy template>", "exec"), {"adata": a, "output_h5ad_path": str(tmp_path / "o.h5ad")})
    return called


def test_runtime_banksy_uses_the_paper_configuration_on_visium_only(monkeypatch, tmp_path):
    assert set(_exec_banksy_template(monkeypatch, tmp_path, "visium")) == {"run_paper"}
    assert set(_exec_banksy_template(monkeypatch, tmp_path, "merfish")) == {"run"}
