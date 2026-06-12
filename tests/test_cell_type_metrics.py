from pathlib import Path

import pandas as pd
import pytest

from spatial_explorer.core5.cell_type_metrics import score_cell_type_predictions


def test_score_cell_type_predictions_computes_accuracy_and_f1(tmp_path):
    prediction_csv = tmp_path / "pred.csv"
    truth_csv = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "cell_id": ["c1", "c2", "c3", "c4"],
            "predicted_celltype": ["A", "B", "B", "C"],
        }
    ).to_csv(prediction_csv, index=False)
    pd.DataFrame(
        {
            "cell_id": ["c1", "c2", "c3", "c4"],
            "celltype": ["A", "B", "C", "C"],
        }
    ).to_csv(truth_csv, index=False)

    metrics = score_cell_type_predictions(prediction_csv=prediction_csv, truth_csv=truth_csv)

    assert metrics["n_joined_cells"] == 4
    assert metrics["accuracy"] == 0.75
    assert 0 < metrics["macro_f1"] < 1
    assert 0 < metrics["weighted_f1"] < 1


def test_score_cell_type_predictions_reports_per_class_median_accuracy(tmp_path):
    prediction_csv = tmp_path / "pred.csv"
    truth_csv = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "cell_id": ["a1", "a2", "b1", "b2", "c1", "c2"],
            "predicted_celltype": ["A", "A", "B", "A", "A", "A"],
        }
    ).to_csv(prediction_csv, index=False)
    pd.DataFrame(
        {
            "cell_id": ["a1", "a2", "b1", "b2", "c1", "c2"],
            "celltype": ["A", "A", "B", "B", "C", "C"],
        }
    ).to_csv(truth_csv, index=False)

    metrics = score_cell_type_predictions(prediction_csv=prediction_csv, truth_csv=truth_csv)

    assert metrics["accuracy"] == pytest.approx(3 / 6)
    assert metrics["per_class_accuracy"] == {"A": 1.0, "B": 0.5, "C": 0.0}
    assert metrics["median_accuracy"] == pytest.approx(0.5)
    assert metrics["median_accuracy_definition"] == "median_per_truth_cell_type_accuracy"


def test_score_cell_type_predictions_rejects_missing_required_columns(tmp_path):
    prediction_csv = tmp_path / "pred.csv"
    truth_csv = tmp_path / "truth.csv"
    pd.DataFrame({"cell_id": ["c1"], "wrong": ["A"]}).to_csv(prediction_csv, index=False)
    pd.DataFrame({"cell_id": ["c1"], "celltype": ["A"]}).to_csv(truth_csv, index=False)

    with pytest.raises(ValueError, match="predicted_celltype"):
        score_cell_type_predictions(prediction_csv=prediction_csv, truth_csv=truth_csv)
