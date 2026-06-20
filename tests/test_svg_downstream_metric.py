"""SVG real-data validation = downstream clustering ARI (Genome Biology 2025 real-data track).

Direct SVG accuracy (Kendall/auPRC) needs simulation -- the paper states "obtaining ground
truth from real-world ST profiles is not feasible". On REAL DLPFC/HER2 the benchmark instead
clusters on each method's top genes and scores ARI vs the annotated layers. compute_svg_downstream_metric
reproduces that: top-N SVG genes -> KMeans(K=n_GT) on their PCA -> ARI vs the GT column.
This is the computable real metric for benchmark datasets #3 (DLPFC/HumanPilot) and #4 (her2st)."""
import numpy as np
import pandas as pd


def _toy(tmp_path):
    """120 cells, 3 'layers'; genes g0-g8 are layer markers (clusterable), rest noise."""
    import anndata as ad
    rng = np.random.default_rng(0)
    n, g = 120, 60
    layers = np.repeat(["L1", "L2", "L3"], n // 3)
    X = np.abs(rng.normal(0.0, 0.25, size=(n, g))).astype("float32")
    for i, lab in enumerate(["L1", "L2", "L3"]):
        X[layers == lab, i * 3:(i + 1) * 3] += 5.0          # 3 markers per layer
    a = ad.AnnData(X=X,
                   obs=pd.DataFrame({"layer_guess": layers}),
                   var=pd.DataFrame(index=[f"g{i}" for i in range(g)]))
    a.obsm["spatial"] = rng.normal(size=(n, 2))
    (tmp_path / "data").mkdir()
    fp = tmp_path / "data" / "adata_cache.h5ad"
    a.write_h5ad(fp)
    (tmp_path / "csv").mkdir()
    # SVG ranks the 9 marker genes at the top (high score)
    scores = [10.0 - min(i, 9) for i in range(g)]
    pd.DataFrame({"gene": [f"g{i}" for i in range(g)], "score": scores}).to_csv(
        tmp_path / "csv" / "spatial_variable_genes.csv", index=False)
    return fp


def test_returns_downstream_ari_record(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_svg_downstream_metric
    adata_p = _toy(tmp_path)
    figs, records = compute_svg_downstream_metric(adata_p, tmp_path, "layer_guess", top_n=12)
    assert records, "expected a downstream-ARI metric record"
    r = records[0]
    assert r["function"] == "spatial_variable_genes"
    assert "ARI" in r["metric"]                       # downstream_clustering_ARI
    assert isinstance(r["agent_value"], float)
    assert r["agent_value"] > 0.5                     # marker genes at top -> recovers layers
    assert r["n_genes_used"] >= 9 and r["k_clusters"] == 3


def test_missing_gt_col_returns_empty(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_svg_downstream_metric
    adata_p = _toy(tmp_path)
    figs, records = compute_svg_downstream_metric(adata_p, tmp_path, "not_a_col", top_n=12)
    assert records == []


def test_missing_svg_csv_returns_empty(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_svg_downstream_metric
    adata_p = _toy(tmp_path)
    (tmp_path / "csv" / "spatial_variable_genes.csv").unlink()
    figs, records = compute_svg_downstream_metric(adata_p, tmp_path, "layer_guess", top_n=12)
    assert records == []
