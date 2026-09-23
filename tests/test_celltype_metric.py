"""cell_type real metric = Accuracy of predicted cell types vs GT labels.

compute_celltype_metric detects the annotation step's prediction column
(``celltype_*_labels``) and scores accuracy + macro-F1 vs the GT ``celltype`` column.
Benchmark datasets #5 (MERFISH hypothalamic) and #6 (MERFISH retina)."""
import numpy as np
import pandas as pd


def _toy(tmp_path, frac_correct=0.9):
    import anndata as ad
    rng = np.random.default_rng(0)
    n = 200
    types = np.array(["A", "B", "C", "D"])
    gt = rng.choice(types, n)
    pred = gt.copy()
    flip = rng.random(n) > frac_correct
    pred[flip] = rng.choice(types, int(flip.sum()))
    a = ad.AnnData(
        X=np.abs(rng.normal(size=(n, 5))).astype("float32"),
        obs=pd.DataFrame({"celltype": gt, "celltype_stamapper_labels": pred}),
    )
    (tmp_path / "data").mkdir()
    fp = tmp_path / "data" / "adata_cache.h5ad"
    a.write_h5ad(fp)
    return fp


def test_celltype_accuracy_record(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_celltype_metric
    p = _toy(tmp_path, frac_correct=0.9)
    figs, recs = compute_celltype_metric(p, tmp_path, "celltype")
    assert recs and recs[0]["function"] == "cell_type_annotation"
    assert recs[0]["metric"] == "Accuracy"
    assert 0.8 < recs[0]["agent_value"] <= 1.0    # 90% correct toy
    assert recs[0]["agent_method"] == "stamapper"
    assert recs[0]["n_classes"] == 4


def test_no_pred_col_returns_empty(tmp_path):
    import anndata as ad
    rng = np.random.default_rng(0)
    a = ad.AnnData(
        X=np.abs(rng.normal(size=(50, 3))).astype("float32"),
        obs=pd.DataFrame({"celltype": rng.choice(["A", "B"], 50)}),
    )
    (tmp_path / "data").mkdir()
    fp = tmp_path / "data" / "adata_cache.h5ad"
    a.write_h5ad(fp)
    from spatial_explorer.agent_runtime.core8_figures import compute_celltype_metric
    figs, recs = compute_celltype_metric(fp, tmp_path, "celltype")
    assert recs == []                              # no prediction column -> no metric


def test_missing_gt_returns_empty(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_celltype_metric
    p = _toy(tmp_path)
    figs, recs = compute_celltype_metric(p, tmp_path, "not_a_col")
    assert recs == []


def _bounded_run(tmp_path, own_unassigned: int = 0):
    """A bounded adapter run: it labelled the first half of the cells, all correctly
    except ``own_unassigned`` of them it called 'unassigned' itself; the template filled
    the half it never saw with 'unassigned'."""
    import anndata as ad

    n = 200
    rng = np.random.default_rng(1)
    gt = rng.choice(np.array(["A", "B", "C", "D"]), n)
    names = [f"cell{i}" for i in range(n)]
    labelled = gt[: n // 2].copy()
    labelled[:own_unassigned] = "unassigned"
    pred_csv = tmp_path / "stamapper_predictions.csv"
    pd.DataFrame({"cell_id": names[: n // 2], "predicted_celltype": labelled}).to_csv(pred_csv, index=False)
    obs_pred = np.array(list(labelled) + ["unassigned"] * (n - n // 2))
    a = ad.AnnData(
        X=np.ones((n, 3), dtype="float32"),
        obs=pd.DataFrame({"celltype": gt, "celltype_stamapper_labels": obs_pred}, index=names),
    )
    a.uns["cell_type_annotation_adapter"] = {"tool": "stamapper", "output_csv": str(pred_csv)}
    (tmp_path / "data").mkdir()
    fp = tmp_path / "data" / "adata_cache.h5ad"
    a.write_h5ad(fp)
    return fp


def test_cells_the_adapter_never_saw_are_coverage_not_errors(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_celltype_metric

    _, recs = compute_celltype_metric(_bounded_run(tmp_path), tmp_path, "celltype")
    assert recs[0]["agent_value"] == 1.0
    assert recs[0]["coverage"] == 0.5
    assert recs[0]["accuracy_all_cells"] == 0.5
    assert recs[0]["n_evaluated"] == 100


def test_the_adapters_own_unassigned_calls_still_count_as_wrong(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_celltype_metric

    _, recs = compute_celltype_metric(_bounded_run(tmp_path, own_unassigned=20), tmp_path, "celltype")
    assert recs[0]["agent_value"] == 0.8
    assert recs[0]["coverage"] == 0.5
