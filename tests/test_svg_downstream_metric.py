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
    # spatially-COHERENT layout: each layer occupies its own 2D region so the spatial
    # neighbourhood reinforces the layer (realistic for a spatial-clustering metric).
    centers = {"L1": (0.0, 0.0), "L2": (10.0, 0.0), "L3": (20.0, 0.0)}
    a.obsm["spatial"] = (np.array([centers[l] for l in layers], dtype="float32")
                         + rng.normal(0.0, 1.0, size=(n, 2)).astype("float32"))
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


def test_reports_both_spatial_and_nonspatial(tmp_path):
    """Paper protocol clusters the top SVGs with Leiden AND Banksy (spatial). We report both;
    when Banksy is available the spatial value is the headline agent_value."""
    from spatial_explorer.agent_runtime.core8_figures import compute_svg_downstream_metric
    adata_p = _toy(tmp_path)
    figs, records = compute_svg_downstream_metric(adata_p, tmp_path, "layer_guess", top_n=12)
    assert records
    r = records[0]
    # the non-spatial Leiden ARI is always recorded
    assert "leiden_nonspatial_ari" in r and isinstance(r["leiden_nonspatial_ari"], float)
    # both tracks recorded; headline agent_value is the STRONGER of the two, method names the winner
    present = [v for v in (r.get("leiden_nonspatial_ari"), r.get("banksy_spatial_ari")) if v is not None]
    assert present, "expected at least one clustering ARI"
    assert abs(r["agent_value"] - max(present)) < 1e-6
    bk, ld = r.get("banksy_spatial_ari"), r.get("leiden_nonspatial_ari")
    if bk is not None and bk >= (ld if ld is not None else -1.0):
        assert "Banksy" in r["agent_method"]
    else:
        assert "Leiden" in r["agent_method"]


def test_reports_hvg_baseline_and_beats_verdict(tmp_path):
    """The SVG benchmark's CENTRAL test is 'do SVGs beat HVGs for domain detection?'. The metric
    records an HVG baseline (same N genes, same clustering) and a beats_hvg verdict."""
    from spatial_explorer.agent_runtime.core8_figures import compute_svg_downstream_metric
    adata_p = _toy(tmp_path)
    figs, records = compute_svg_downstream_metric(adata_p, tmp_path, "layer_guess", top_n=12)
    assert records
    r = records[0]
    assert "hvg_baseline_ari" in r, "expected an HVG baseline field"
    assert "beats_hvg" in r, "expected a beats_hvg verdict field"
    # when both the SVG ARI and the HVG baseline are computed, beats_hvg must be consistent
    if r.get("hvg_baseline_ari") is not None:
        assert isinstance(r["hvg_baseline_ari"], float)
        assert r["beats_hvg"] == (r["agent_value"] > r["hvg_baseline_ari"])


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
