"""SVG adapters follow the Li & Pinello method scripts on the --benchmark path (prereg svg_ensemble_20260923, 22:4x).

Each test executes the adapter code and checks behaviour: the benchmark h5ads ship a log1p-normalized X
(with raw counts in layers['counts']) and include mt-/MTRNR base genes, the benchmark ranks every gene,
Moran's I runs on a Delaunay graph, SpatialDE2 regresses out the row sum of that log-normalized X, and
NA p-values from SPARK / SPARK-X rank last.
"""

import ast

import anndata as ad
import numpy as np
import pandas as pd
import pytest

from spatial_explorer.core5 import svg_adapters
from spatial_explorer.core5.svg_metrics import compute_svg_aupr, score_for_method


def _grid_adata(n_side=8, n_genes=60, seed=0):
    rng = np.random.RandomState(seed)
    xs, ys = np.meshgrid(np.arange(n_side), np.arange(n_side))
    coords = np.c_[xs.ravel(), ys.ravel()].astype(float)
    grad = coords[:, 0] / n_side
    lam = np.outer(1.0 + 4.0 * grad, np.linspace(0.2, 3.0, n_genes)) + 0.5
    counts = rng.poisson(lam).astype(float)
    genes = [f"G{i}" for i in range(n_genes - 3)] + ["MT-CO1", "MT-ND1", "MTRNR2L12"]
    a = ad.AnnData(counts.copy(), var=pd.DataFrame(index=genes), obs=pd.DataFrame(index=[f"s{i}" for i in range(len(coords))]))
    a.obsm["spatial"] = coords
    a.layers["counts"] = counts
    return a


def test_artifact_filter_off_keeps_mt_genes(monkeypatch):
    a = _grid_adata()
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_DROP_ARTIFACT_GENES", "0")
    assert svg_adapters._drop_artifact_genes(a).n_vars == a.n_vars
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_DROP_ARTIFACT_GENES", "1")
    assert "MT-CO1" not in set(svg_adapters._drop_artifact_genes(a).var_names)


def _moran_table(tmp_path, a, name):
    path = tmp_path / f"{name}.h5ad"
    a.write_h5ad(path)
    svg_adapters.run_moran_i_svg(path, tmp_path / name, n_perms=10)   # permutations only affect p-values
    return pd.read_csv(tmp_path / name / "moran_i.csv").set_index("feature_name")["I"]


def _squidpy_moran(a, delaunay):
    import squidpy as sq
    b = a.copy()
    sq.gr.spatial_neighbors(b, coord_type="generic", delaunay=delaunay)
    sq.gr.spatial_autocorr(b, mode="moran", genes=list(b.var_names), n_perms=None)
    return b.uns["moranI"]["I"]


def test_moran_uses_an_already_log_normalized_x_as_is(tmp_path, monkeypatch):
    import scanpy as sc
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_DROP_ARTIFACT_GENES", "0")
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_MORAN_DELAUNAY", "1")
    a = _grid_adata()
    sc.pp.normalize_total(a)
    sc.pp.log1p(a)                       # like the benchmark h5ads: uns['log1p'] present
    a.var["highly_variable"] = [True] * 10 + [False] * (a.n_vars - 10)   # must not restrict the gene set
    got = _moran_table(tmp_path, a, "logged")
    want = _squidpy_moran(a, delaunay=True)
    assert len(got) == a.n_vars
    np.testing.assert_allclose(got.loc[want.index].to_numpy(), want.to_numpy(), rtol=1e-6, atol=1e-9)
    # a kNN graph gives different values, so the Delaunay switch is really in effect
    assert not np.allclose(_squidpy_moran(a, delaunay=False).loc[want.index].to_numpy(), want.to_numpy())


def test_moran_still_normalizes_raw_counts(tmp_path, monkeypatch):
    import scanpy as sc
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_DROP_ARTIFACT_GENES", "0")
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_MORAN_DELAUNAY", "1")
    a = _grid_adata()                    # raw counts in X, no uns['log1p']
    got = _moran_table(tmp_path, a, "raw")
    b = a.copy()
    sc.pp.normalize_total(b, target_sum=1e4)
    sc.pp.log1p(b)
    want = _squidpy_moran(b, delaunay=True)
    np.testing.assert_allclose(got.loc[want.index].to_numpy(), want.to_numpy(), rtol=1e-6, atol=1e-9)


def _spatialde2_total_counts(tmp_path):
    script = tmp_path / "sd2.py"
    svg_adapters._write_spatialde2_python_script(script)
    fn = next(n for n in ast.parse(script.read_text()).body
              if isinstance(n, ast.FunctionDef) and n.name == "_total_counts")
    ns = {"np": np, "pd": pd}
    exec(compile(ast.Module([fn], []), str(script), "exec"), ns)
    return ns["_total_counts"]


def test_spatialde2_covariate_matches_the_benchmark_x_row_sum(tmp_path):
    import scanpy as sc
    total_counts = _spatialde2_total_counts(tmp_path)
    a = _grid_adata()
    counts = pd.DataFrame(a.layers["counts"], index=a.obs_names)
    b = a.copy()
    sc.pp.normalize_total(b)             # target_sum=None -> median library size, as the benchmark h5ads
    sc.pp.log1p(b)
    np.testing.assert_allclose(total_counts(counts, "x_rowsum").to_numpy(), np.asarray(b.X).sum(1), rtol=1e-6)
    np.testing.assert_allclose(total_counts(counts, "library_size").to_numpy(), counts.sum(1).to_numpy())


@pytest.mark.parametrize("method,column", [("SPARK", "adjusted_pvalue"), ("SPARK-X", "adjustedPval")])
def test_spark_na_pvalues_rank_last(method, column):
    df = pd.DataFrame({column: [1e-8, 0.2, np.nan, 0.9], "spatial_var": [1.0, 0.5, 0.0, 0.0],
                       "gene": ["a", "a", "a", "a"]})
    s = score_for_method(df, method)
    assert s.notna().all() and s.iloc[2] == s.min()
    assert np.isfinite(compute_svg_aupr(df, method))
