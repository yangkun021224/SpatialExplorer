"""Cell type annotation metric helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score


def score_cell_type_predictions(
    *,
    prediction_csv: Path,
    truth_csv: Path,
    prediction_column: str = "predicted_celltype",
    truth_column: str = "celltype",
    cell_id_column: str = "cell_id",
) -> dict[str, Any]:
    predictions = pd.read_csv(prediction_csv)
    truth = pd.read_csv(truth_csv)
    for path, frame, column in [
        (prediction_csv, predictions, cell_id_column),
        (truth_csv, truth, cell_id_column),
        (prediction_csv, predictions, prediction_column),
        (truth_csv, truth, truth_column),
    ]:
        if column not in frame.columns:
            raise ValueError(f"{path} missing required column: {column}")
    merged = predictions[[cell_id_column, prediction_column]].merge(
        truth[[cell_id_column, truth_column]],
        on=cell_id_column,
        how="inner",
        validate="one_to_one",
    )
    if merged.empty:
        raise ValueError("prediction and truth CSVs had no overlapping cell IDs")
    y_true = merged[truth_column].astype(str)
    y_pred = merged[prediction_column].astype(str)
    per_class_accuracy_series = (
        pd.DataFrame({"truth": y_true, "correct": y_true == y_pred})
        .groupby("truth")["correct"]
        .mean()
        .sort_index()
    )
    per_class_accuracy = {
        str(label): float(value)
        for label, value in per_class_accuracy_series.items()
    }
    return {
        "n_joined_cells": int(len(merged)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "median_accuracy": float(per_class_accuracy_series.median()),
        "per_class_accuracy": per_class_accuracy,
        "n_classes": int(len(per_class_accuracy)),
        "median_accuracy_definition": "median_per_truth_cell_type_accuracy",
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
    }
