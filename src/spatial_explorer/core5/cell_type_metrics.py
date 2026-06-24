"""Cell type annotation metric helpers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score


def _normalize_celltype_label(label: Any) -> str:
    s = str(label).strip().lower()
    s = re.sub(r"[\s_\-/.]+", " ", s)                          # unify separators
    s = re.sub(r"\b(cells?|neurons?|positive|cell type)\b", " ", s)  # drop generic tokens
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > 3 and s.endswith("s"):                         # light plural-insensitivity
        s = s[:-1]
    return s


def harmonize_predicted_labels(y_pred: Any, truth_labels: Any) -> list[str]:
    """Map each predicted cell-type label to the GT label whose NORMALIZED form is equal.

    A tool whose predicted vocabulary differs only in spelling/formatting/plural ('Excitatory
    neurons' vs 'Excitatory', 'T-cell' vs 'T cell', 'Astrocytes' vs 'Astrocyte') must not be
    scored 0 purely on spelling -- mirrors the CCI pathway-name crosswalk fix. This is SAFE: a
    predicted label only maps to a GT label when their normalized forms are EQUAL, so it can
    never invent a correct call between two genuinely distinct cell types.
    """
    # Guard the empty normalized form: bare generic labels ("Neurons", "Cells", "positive") all
    # normalize to '' after dropping generic tokens. Keying/looking-up on '' would make genuinely
    # DISTINCT types interchangeable and credit a wrong call by peeking at the GT vocabulary
    # (a latent GT-leak). Never map when the normalized form is empty.
    truth_norm: dict[str, str] = {}
    for t in {str(x) for x in truth_labels}:
        n = _normalize_celltype_label(t)
        if n:
            truth_norm.setdefault(n, t)
    out: list[str] = []
    for p in y_pred:
        n = _normalize_celltype_label(p)
        out.append(truth_norm[n] if n and n in truth_norm else str(p))
    return out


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
    # harmonize predicted vocabulary to the GT vocabulary (spelling/format/plural only; safe)
    y_pred = pd.Series(harmonize_predicted_labels(y_pred.tolist(), y_true.tolist()), index=y_pred.index)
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
