"""TDD — wire deconv composition-JSD into the benchmark_metrics pipeline (parallel to CCI/#24).

deconv runs and writes a prediction but JSD was never in benchmark_metrics (empty in full_run_1/2/4).
compute_deconv_metric adds it: score the deconv prediction (cell-type proportions) against the
composition silver standard via score_deconvolution_composition, using the rect_index->coordinate
row-alignment file (prediction is rect-index-keyed with gaps; truth is coordinate-keyed — positional
alignment is wrong). Only datasets with a matching truth (seqFISH+) are scored; others return [].
"""
import pandas as pd

from spatial_explorer.agent_runtime.core8_figures import compute_deconv_metric

TRUTH_F = "seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv"
ALIGN_F = "seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv"


def _setup(tmp_path, ds="seqfish_plus_deconv"):
    out = tmp_path / ds
    d = out / "csv" / "deconvolution_adapter_bridge" / "spatialdwls"
    d.mkdir(parents=True)
    # prediction: rect-index-keyed (unnamed first col), cell-type proportions
    pd.DataFrame({"ctA": [0.7, 0.2, 0.5], "ctB": [0.3, 0.8, 0.5]}, index=[0, 1, 2]).to_csv(
        d / "deconvolution_result.v1.csv")  # index -> unnamed first col (the rect_index)
    truth_dir = tmp_path / "truth"
    truth_dir.mkdir()
    # alignment: rect_index -> spatialdwls_spot_id (coordinate)
    pd.DataFrame({"rect_index": [0, 1, 2], "X": [1, 2, 3], "Y": [1, 2, 3],
                  "spatialdwls_spot_id": ["s0", "s1", "s2"]}).to_csv(truth_dir / ALIGN_F, index=False)
    # truth: coordinate-keyed, SAME proportions as pred -> JSD ~0
    pd.DataFrame({"celltype": ["s0", "s1", "s2"], "ctA": [0.7, 0.2, 0.5],
                  "ctB": [0.3, 0.8, 0.5]}).to_csv(truth_dir / TRUTH_F, index=False)
    return out, truth_dir


def test_deconv_metric_scores_jsd(tmp_path):
    out, truth_dir = _setup(tmp_path)
    figs, recs = compute_deconv_metric(out, truth_dir=truth_dir)
    assert len(recs) == 1
    r = recs[0]
    assert r["function"] == "deconvolution" and r["metric"] == "JSD"
    assert r["lower_is_better"] is True
    assert 0.0 <= float(r["agent_value"]) <= 0.01   # identical proportions after alignment -> JSD ~0
    assert r["n_spots"] == 3 and r["n_cell_types"] == 2
    assert r["agent_method"] == "spatialdwls"


def test_no_metric_for_non_deconv_dataset(tmp_path):
    # mosta has no composition silver standard -> no metric (honest), even though a prediction exists
    out, truth_dir = _setup(tmp_path, ds="mosta_e105_cci")
    figs, recs = compute_deconv_metric(out, truth_dir=truth_dir)
    assert recs == []


def test_no_metric_when_no_prediction(tmp_path):
    out = tmp_path / "seqfish_plus_deconv"
    (out / "csv").mkdir(parents=True)
    truth_dir = tmp_path / "truth"
    truth_dir.mkdir()
    pd.DataFrame({"celltype": ["s0"], "ctA": [1.0]}).to_csv(truth_dir / TRUTH_F, index=False)
    figs, recs = compute_deconv_metric(out, truth_dir=truth_dir)
    assert recs == []


def test_never_raises_on_bad_prediction(tmp_path):
    out, truth_dir = _setup(tmp_path)
    (out / "csv" / "deconvolution_adapter_bridge" / "spatialdwls" / "deconvolution_result.v1.csv"
     ).write_text("not,a,valid,composition\n", encoding="utf-8")
    figs, recs = compute_deconv_metric(out, truth_dir=truth_dir)
    assert figs == [] and recs == []  # degrades cleanly, never raises
