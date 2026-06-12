import json
import subprocess
import zipfile

import pandas as pd
import pytest

from spatial_explorer.core5.deconvolution_metrics import (
    score_deconvolution_composition,
    score_deconvolution_prediction_dir,
    summarize_deconvolution_prediction_dir,
    write_json,
)


def test_score_deconvolution_composition_matches_expected_rmse_and_jsd(tmp_path):
    pred = tmp_path / "pred.csv"
    truth = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "A cell": [0.75, 0.25],
            "B_cell": [0.25, 0.75],
        }
    ).to_csv(pred, index=False)
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "A.cell": [1.0, 0.0],
            "B.cell": [0.0, 1.0],
        }
    ).to_csv(truth, index=False)

    metrics = score_deconvolution_composition(prediction_csv=pred, truth_csv=truth)

    assert metrics["schema_version"] == "deconvolution_metrics.v1"
    assert metrics["n_spots"] == 2
    assert metrics["n_cell_types"] == 2
    assert metrics["cell_types"] == ["A.cell", "B.cell"]
    assert metrics["total_rmse"] == pytest.approx(0.25)
    assert metrics["per_cell_type_rmse"]["A.cell"] == pytest.approx(0.25)
    assert 0.0 < metrics["median_jsd"] < 1.0


def test_score_deconvolution_composition_rejects_missing_overlap(tmp_path):
    pred = tmp_path / "pred.csv"
    truth = tmp_path / "truth.csv"
    pd.DataFrame({"spot": ["s1"], "A": [1.0]}).to_csv(pred, index=False)
    pd.DataFrame({"spot": ["s2"], "A": [1.0]}).to_csv(truth, index=False)

    with pytest.raises(ValueError, match="no shared"):
        score_deconvolution_composition(prediction_csv=pred, truth_csv=truth)


def test_summarize_deconvolution_prediction_dir_writes_schema(tmp_path):
    result_dir = tmp_path / "results"
    result_dir.mkdir()
    pd.DataFrame({"spot": ["s1", "s2"], "A": [0.2, 0.8], "B": [0.8, 0.2]}).to_csv(
        result_dir / "ToolA.csv", index=False
    )

    payload = summarize_deconvolution_prediction_dir(result_dir)

    assert payload["schema_version"] == "deconvolution_adapter_evidence.v1"
    assert payload["n_tools"] == 1
    assert payload["tools"][0]["tool"] == "ToolA"
    out = write_json(tmp_path / "evidence.json", payload)
    assert json.loads(out.read_text(encoding="utf-8"))["n_tools"] == 1


def test_summarize_deconvolution_prediction_dir_treats_barcode_as_index(tmp_path):
    result_dir = tmp_path / "results"
    result_dir.mkdir()
    pd.DataFrame(
        {
            "barcode": ["s1", "s2"],
            "A": [0.2, 0.8],
            "B": [0.8, 0.2],
        }
    ).to_csv(result_dir / "NMFreg.csv", index=False)

    payload = summarize_deconvolution_prediction_dir(result_dir)

    assert payload["tools"][0]["n_cell_types"] == 2
    assert payload["tools"][0]["cell_types"] == ["A", "B"]
    assert payload["tools"][0]["row_sum_median"] == pytest.approx(1.0)


def test_score_deconvolution_prediction_dir_records_batch_failures(tmp_path):
    result_dir = tmp_path / "results"
    result_dir.mkdir()
    truth = tmp_path / "truth.csv"
    pd.DataFrame({"spot": ["s1", "s2"], "A": [1.0, 0.0], "B": [0.0, 1.0]}).to_csv(
        truth, index=False
    )
    pd.DataFrame({"spot": ["s1", "s2"], "A": [0.9, 0.2], "B": [0.1, 0.8]}).to_csv(
        result_dir / "GoodTool.csv", index=False
    )
    pd.DataFrame({"spot": ["x1", "x2"], "A": [0.9, 0.2], "B": [0.1, 0.8]}).to_csv(
        result_dir / "BadTool.csv", index=False
    )

    payload = score_deconvolution_prediction_dir(result_dir, truth)

    assert payload["schema_version"] == "deconvolution_metrics_batch.v1"
    assert payload["n_scored"] == 1
    assert payload["n_failed"] == 1
    assert payload["results"][0]["tool"] == "GoodTool"
    assert payload["results"][0]["median_jsd"] >= 0.0
    assert payload["failures"][0]["tool"] == "BadTool"
    assert "no shared spot" in payload["failures"][0]["error"]


def test_score_deconvolution_predictions_cli_writes_batch_json(tmp_path):
    result_dir = tmp_path / "results"
    result_dir.mkdir()
    truth = tmp_path / "truth.csv"
    out_json = tmp_path / "metrics.json"
    pd.DataFrame({"spot": ["s1", "s2"], "A": [1.0, 0.0], "B": [0.0, 1.0]}).to_csv(
        truth, index=False
    )
    pd.DataFrame({"spot": ["s1", "s2"], "A": [0.9, 0.2], "B": [0.1, 0.8]}).to_csv(
        result_dir / "GoodTool.csv", index=False
    )

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/score_deconvolution_predictions.py",
            "--result-dir",
            result_dir.as_posix(),
            "--truth-csv",
            truth.as_posix(),
            "--out-json",
            out_json.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert "scored=1 failed=0" in completed.stdout
    assert payload["schema_version"] == "deconvolution_metrics_batch.v1"
    assert payload["results"][0]["tool"] == "GoodTool"


def test_score_deconvolution_predictions_cli_rejects_missing_truth(tmp_path):
    result_dir = tmp_path / "results"
    result_dir.mkdir()
    out_json = tmp_path / "metrics.json"
    pd.DataFrame({"spot": ["s1"], "A": [1.0]}).to_csv(result_dir / "Tool.csv", index=False)

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/score_deconvolution_predictions.py",
            "--result-dir",
            result_dir.as_posix(),
            "--truth-csv",
            (tmp_path / "missing_truth.csv").as_posix(),
            "--out-json",
            out_json.as_posix(),
        ],
        text=True,
        capture_output=True,
    )

    assert completed.returncode != 0
    assert "truth CSV does not exist" in completed.stderr
    assert not out_json.exists()


def test_score_seqfish_spatialdwls_gt_cli_uses_rect_index_coordinate_alignment(tmp_path):
    gt_zip = tmp_path / "spatialdwls.zip"
    gt_member = "spatialDWLS_dataset-main/datasets/simulate_data_seqFISH_plus/groudtruth_cell_percentage.txt"
    gt_text = "\n".join(
        [
            "celltype\tiNeuron\teNeuron\tOPC\tOlig\tastrocyte\tendo_mural\tmicroglia",
            "10_-20\t0.0\t0.0\t0.25\t0.25\t0.5\t0.0\t0.0",
            "20_-20\t1.0\t0.0\t0.0\t0.0\t0.0\t0.0\t0.0",
            "",
        ]
    )
    with zipfile.ZipFile(gt_zip, "w") as handle:
        handle.writestr(gt_member, gt_text)

    location_csv = tmp_path / "Out_rect_locations.csv"
    pd.DataFrame(
        {
            "Rect_code": ["0_0", "1_0"],
            "Rect_index": [5, 9],
            "X": [10, 20],
            "Y": [1980, 1980],
        },
        index=[5, 9],
    ).to_csv(location_csv)

    prediction_dir = tmp_path / "predictions"
    prediction_dir.mkdir()
    pd.DataFrame(
        {
            "iNeuron": [0.0, 1.0],
            "eNeuron": [0.0, 0.0],
            "Olig": [0.5, 0.0],
            "astrocytes": [0.5, 0.0],
            "endo_mural": [0.0, 0.0],
            "microglia": [0.0, 0.0],
        },
        index=[5, 9],
    ).to_csv(prediction_dir / "PerfectTool.csv")
    pd.DataFrame(
        {
            "iNeuron": [1.0, 0.0],
            "eNeuron": [0.0, 0.0],
            "Olig": [0.0, 0.5],
            "astrocytes": [0.0, 0.5],
            "endo_mural": [0.0, 0.0],
            "microglia": [0.0, 0.0],
        },
        index=[0, 1],
    ).to_csv(prediction_dir / "OrdinalTool.csv")

    out_json = tmp_path / "metrics.json"
    out_csv = tmp_path / "metrics.csv"
    out_truth = tmp_path / "truth.csv"
    out_alignment = tmp_path / "alignment.csv"
    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/score_deconvolution_seqfish_spatialdwls_gt.py",
            "--gt-zip",
            gt_zip.as_posix(),
            "--gt-member",
            gt_member,
            "--location-csv",
            location_csv.as_posix(),
            "--prediction-dir",
            prediction_dir.as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--out-csv",
            out_csv.as_posix(),
            "--out-truth-csv",
            out_truth.as_posix(),
            "--out-alignment-csv",
            out_alignment.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    table = pd.read_csv(out_csv)
    truth = pd.read_csv(out_truth, index_col=0)
    alignment = pd.read_csv(out_alignment)

    assert "scored=2 coordinate_aligned=1 ordinal_fallback=1 failed=0" in completed.stdout
    assert payload["schema_version"] == "deconvolution_seqfish_spatialdwls_gt_metrics.v1"
    assert payload["alignment_counts"] == {
        "rect_index_coordinate": 1,
        "ordinal_loc_order_fallback": 1,
    }
    assert payload["best_by_jsd_coordinate_aligned"]["method"] == "PerfectTool"
    assert table.loc[table["method"] == "PerfectTool", "JSD_median"].item() == pytest.approx(0.0)
    assert table.loc[table["method"] == "PerfectTool", "total_RMSE"].item() == pytest.approx(0.0)
    assert truth.loc["10_-20", "Olig"] == pytest.approx(0.5)
    assert list(alignment["spatialdwls_spot_id"]) == ["10_-20", "20_-20"]
