"""scGCO and nnSVG on the --benchmark path run like SVG_Benchmarking's run_scGCO.py / run_nnSVG.R.

scGCO: identify_spatial_genes splits genes over processes; the split must not change any result.
nnSVG: scran computeLibraryFactors + logNormCounts on layers['counts'], n_threads = 10.
"""

import anndata as ad
import numpy as np
import pandas as pd
import pytest

import spatial_explorer.core5.svg_adapters as sa


def _grid_adata(n_side=12, n_genes=8, seed=0):
    rng = np.random.default_rng(seed)
    xx, yy = np.meshgrid(np.arange(n_side), np.arange(n_side))
    coords = np.c_[xx.ravel(), yy.ravel()].astype(float)
    n = len(coords)
    counts = rng.poisson(2.0, size=(n, n_genes)).astype(float)
    counts[coords[:, 0] < n_side / 2, :3] += rng.poisson(8.0, size=(int((coords[:, 0] < n_side / 2).sum()), 3))
    adata = ad.AnnData(counts.copy(), obs=pd.DataFrame(index=[f"s{i}" for i in range(n)]),
                       var=pd.DataFrame(index=[f"g{j}" for j in range(n_genes)]))
    adata.layers["counts"] = counts
    adata.obsm["spatial"] = coords
    return adata


def test_scgco_split_over_processes_gives_the_single_process_table(tmp_path, monkeypatch):
    pytest.importorskip("libpysal")
    adata = _grid_adata()
    h5ad = tmp_path / "d.h5ad"
    adata.write_h5ad(h5ad)

    tables = {}
    for processes in ("1", "3"):
        monkeypatch.setenv("SPATIAL_EXPLORER_SCGCO_PROCESSES", processes)
        res = sa.run_scgco_svg(h5ad, tmp_path / f"out{processes}", max_genes=0)
        tables[processes] = pd.read_csv(res["output_csv"])
    assert 0 < len(tables["1"]) <= adata.n_vars
    pd.testing.assert_frame_equal(tables["1"], tables["3"])


def test_scgco_optimize_actually_splits(monkeypatch):
    calls = []

    class FakePool:
        def __init__(self, n, mp_context=None):
            calls.append(n)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def map(self, fn, payloads):
            payloads = list(payloads)
            calls.append([list(p[1].columns) for p in payloads])
            return [([["n"]] * p[1].shape[1], [[0.5]] * p[1].shape[1], list(p[1].columns), [10] * p[1].shape[1],
                     [np.zeros(2)] * p[1].shape[1], [[0]] * p[1].shape[1]) for p in payloads]

    import concurrent.futures

    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", FakePool)
    data = pd.DataFrame(np.ones((2, 6)), columns=[f"g{i}" for i in range(6)])
    out = sa._scgco_optimize(np.zeros((2, 2)), data, None, {g: None for g in data.columns}, processes=3)
    assert calls[0] == 3 and calls[1] == [["g0", "g1"], ["g2", "g3"], ["g4", "g5"]]
    assert out[2] == [f"g{i}" for i in range(6)]          # genes come back in column order


def test_nnsvg_benchmark_normalisation_and_threads(tmp_path, monkeypatch):
    adata = _grid_adata(n_side=5, n_genes=4)
    adata.X = np.log1p(adata.layers["counts"])              # X is not counts; the protocol must read layers['counts']
    h5ad = tmp_path / "d.h5ad"
    adata.write_h5ad(h5ad)
    seen = {}

    def fake_run(cmd, check, timeout):
        seen["cmd"] = cmd
        expr = pd.read_csv(cmd[2], index_col=0)
        seen["expr"] = expr
        pd.DataFrame({"feature_name": expr.index, "LR_stat": np.arange(len(expr), dtype=float)}).to_csv(cmd[4], index=False)

    monkeypatch.setattr(sa, "_nnsvg_runtime", lambda: "native")
    monkeypatch.setattr(sa.subprocess, "run", fake_run)
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_NNSVG_NORMALIZATION", "scran_library")
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_NNSVG_THREADS", "10")
    res = sa.run_nnsvg_svg(h5ad, tmp_path / "out", max_genes=0)

    counts = adata.layers["counts"]
    lib = counts.sum(axis=1, keepdims=True)
    expected = np.log2(counts / (lib / lib.mean()) + 1.0)   # scuttle: log2(x / sf + 1), sf = lib / mean(lib)
    np.testing.assert_allclose(seen["expr"].to_numpy().T, expected, rtol=1e-6)
    assert seen["cmd"][-1] == "10"
    assert res["normalization"] == "scran_library" and res["n_threads"] == 10


def test_nnsvg_deploy_default_is_unchanged(tmp_path, monkeypatch):
    adata = _grid_adata(n_side=4, n_genes=3)
    h5ad = tmp_path / "d.h5ad"
    adata.write_h5ad(h5ad)
    seen = {}

    def fake_run(cmd, check, timeout):
        seen["cmd"] = cmd
        expr = pd.read_csv(cmd[2], index_col=0)
        seen["expr"] = expr
        pd.DataFrame({"feature_name": expr.index, "LR_stat": 1.0}).to_csv(cmd[4], index=False)

    monkeypatch.setattr(sa, "_nnsvg_runtime", lambda: "native")
    monkeypatch.setattr(sa.subprocess, "run", fake_run)
    monkeypatch.delenv("SPATIAL_EXPLORER_SVG_NNSVG_NORMALIZATION", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_SVG_NNSVG_THREADS", raising=False)
    sa.run_nnsvg_svg(h5ad, tmp_path / "out", max_genes=0)
    x = adata.X
    expected = np.log1p(x / x.sum(axis=1, keepdims=True) * 1e4)
    np.testing.assert_allclose(seen["expr"].to_numpy().T, expected, rtol=1e-6)
    assert seen["cmd"][-1] == "1"


def test_benchmark_env_sets_scgco_and_nnsvg(monkeypatch):
    import run_agent

    keys = ("SPATIAL_EXPLORER_SCGCO_PROCESSES", "SPATIAL_EXPLORER_SVG_NNSVG_NORMALIZATION",
            "SPATIAL_EXPLORER_SVG_NNSVG_THREADS")
    for key in keys:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(run_agent.os, "environ", dict(run_agent.os.environ))
    run_agent.apply_benchmark_env()
    assert [run_agent.os.environ[k] for k in keys] == ["8", "scran_library", "10"]


class _GraphCaptured(Exception):
    pass


def _capture_scgco_graph_input(monkeypatch, tmp_path, adata):
    import sys

    root = str(sa.DEFAULT_SCGCO_SOURCE_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    pytest.importorskip("libpysal")
    import scGCO_source.Graph_cut as graph_cut

    seen = {}

    def fake_create_graph_with_weight(points, norm_count):
        seen["weights_from"] = norm_count
        raise _GraphCaptured

    monkeypatch.setattr(graph_cut, "create_graph_with_weight", fake_create_graph_with_weight)
    h5ad = tmp_path / "d.h5ad"
    adata.write_h5ad(h5ad)
    with pytest.raises(_GraphCaptured):
        sa.run_scgco_svg(h5ad, tmp_path / "out", max_genes=0)
    return seen["weights_from"]


def test_scgco_benchmark_graph_weights_are_the_raw_unfiltered_first_gene(tmp_path, monkeypatch):
    adata = _grid_adata(n_side=6, n_genes=5)
    adata.layers["counts"][:, 0] = 0.0                     # the adapter filters an all-zero gene; run_scGCO.py does not
    adata.X = adata.layers["counts"].copy()
    monkeypatch.setenv("SPATIAL_EXPLORER_SCGCO_GRAPH_WEIGHTS", "raw_first_gene")
    weights_from = _capture_scgco_graph_input(monkeypatch, tmp_path, adata)
    assert isinstance(weights_from, pd.Series)              # .var() with ddof=1, as the script's Series
    np.testing.assert_array_equal(weights_from.to_numpy(), adata.layers["counts"][:, 0])


def test_scgco_default_graph_weights_follow_the_tutorial(tmp_path, monkeypatch):
    adata = _grid_adata(n_side=6, n_genes=5)
    monkeypatch.delenv("SPATIAL_EXPLORER_SCGCO_GRAPH_WEIGHTS", raising=False)
    weights_from = _capture_scgco_graph_input(monkeypatch, tmp_path, adata)
    counts = adata.layers["counts"]
    lib = counts.sum(axis=1)
    expected = np.log1p(counts[:, 0] / (lib / np.median(lib)))   # normalize_count_cellranger, first gene
    assert isinstance(weights_from, pd.Series)
    np.testing.assert_allclose(weights_from.to_numpy(), expected, rtol=1e-9)


def test_benchmark_env_sets_scgco_graph_weights(monkeypatch):
    import run_agent

    monkeypatch.delenv("SPATIAL_EXPLORER_SCGCO_GRAPH_WEIGHTS", raising=False)
    monkeypatch.setattr(run_agent.os, "environ", dict(run_agent.os.environ))
    run_agent.apply_benchmark_env()
    assert run_agent.os.environ["SPATIAL_EXPLORER_SCGCO_GRAPH_WEIGHTS"] == "raw_first_gene"
