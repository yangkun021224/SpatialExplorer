"""Metrics and evidence helpers for deconvolution contract trials."""

from __future__ import annotations

import json
import math
import re
import string
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


DECONVOLUTION_METRICS_SCHEMA = "deconvolution_metrics.v1"
DECONVOLUTION_METRICS_BATCH_SCHEMA = "deconvolution_metrics_batch.v1"
DECONVOLUTION_EVIDENCE_SCHEMA = "deconvolution_adapter_evidence.v1"


def _normalize_cell_type_name(name: object) -> str:
    text = str(name).strip()
    text = text.translate(str.maketrans({char: "." for char in string.punctuation}))
    text = re.sub(r"[\s_]+", ".", text)
    text = re.sub(r"\.+", ".", text)
    return text


def _read_composition_csv(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    if frame.empty:
        raise ValueError(f"composition CSV is empty: {path}")
    first_col = frame.columns[0]
    first_col_name = str(first_col).strip().lower()
    if first_col_name.startswith("unnamed") or first_col_name in {
        "spot",
        "spot_id",
        "cell_id",
        "barcode",
        "barcodes",
    }:
        frame = frame.set_index(first_col)
    else:
        remaining = frame.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
        first_values = pd.to_numeric(frame.iloc[:, 0], errors="coerce")
        if remaining.notna().any(axis=None) and first_values.isna().any():
            frame = frame.set_index(first_col)
    numeric = frame.apply(pd.to_numeric, errors="coerce")
    numeric.columns = [_normalize_cell_type_name(col) for col in numeric.columns]
    if numeric.isna().all(axis=None):
        raise ValueError(f"composition CSV has no numeric values: {path}")
    numeric = numeric.fillna(0.0)
    numeric.index = [str(index) for index in numeric.index]
    return numeric


def _apply_row_alignment(
    *,
    prediction: pd.DataFrame,
    truth: pd.DataFrame,
    row_alignment_csv: Path,
    prediction_row_id_column: str,
    truth_row_id_column: str,
    allow_ordinal_row_fallback: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    alignment = pd.read_csv(row_alignment_csv, dtype=str)
    missing = [
        column
        for column in (prediction_row_id_column, truth_row_id_column)
        if column not in alignment.columns
    ]
    if missing:
        raise ValueError(f"row alignment CSV missing required columns: {missing}")
    if alignment[prediction_row_id_column].duplicated().any():
        raise ValueError("row alignment CSV has duplicate prediction row IDs")
    mapping = dict(
        zip(
            alignment[prediction_row_id_column].astype(str),
            alignment[truth_row_id_column].astype(str),
            strict=True,
        )
    )
    missing_prediction_ids = [idx for idx in prediction.index.astype(str) if idx not in mapping]
    if missing_prediction_ids:
        if allow_ordinal_row_fallback and len(prediction) == len(alignment):
            aligned_prediction = prediction.copy()
            aligned_prediction.index = alignment[truth_row_id_column].astype(str).tolist()
            shared_rows = aligned_prediction.index.intersection(truth.index.astype(str))
            if len(shared_rows) == 0:
                raise ValueError("ordinal row alignment fallback produced no shared truth spot IDs")
            return aligned_prediction, truth, "ordinal_loc_order_fallback"
        preview = ", ".join(missing_prediction_ids[:5])
        raise ValueError(f"prediction rows missing from row alignment CSV: {preview}")
    aligned_prediction = prediction.copy()
    aligned_prediction.index = [mapping[str(idx)] for idx in prediction.index]
    shared_rows = aligned_prediction.index.intersection(truth.index.astype(str))
    if len(shared_rows) == 0:
        raise ValueError("row alignment CSV produced no shared truth spot IDs")
    return aligned_prediction, truth, "row_alignment_csv"


def _row_normalize(frame: pd.DataFrame) -> pd.DataFrame:
    values = frame.astype(float).clip(lower=0.0)
    sums = values.sum(axis=1)
    nonzero = sums > 0
    normalized = values.copy()
    normalized.loc[nonzero] = normalized.loc[nonzero].div(sums.loc[nonzero], axis=0)
    return normalized


def _jensen_shannon_divergence(p: np.ndarray, q: np.ndarray) -> float:
    p = np.asarray(p, dtype=float)
    q = np.asarray(q, dtype=float)
    if q.sum() <= 0:
        return 1.0
    if p.sum() <= 0:
        p = np.zeros_like(q)
    else:
        p = p / p.sum()
    q = q / q.sum()
    m = 0.5 * (p + q)

    def kld(a: np.ndarray, b: np.ndarray) -> float:
        mask = a > 0
        if not mask.any():
            return 0.0
        return float(np.sum(a[mask] * np.log2(a[mask] / b[mask])))

    return 0.5 * kld(p, m) + 0.5 * kld(q, m)


def score_deconvolution_composition(
    prediction_csv: Path,
    truth_csv: Path,
    *,
    normalize_rows: bool = True,
    row_alignment_csv: Path | None = None,
    prediction_row_id_column: str = "rect_index",
    truth_row_id_column: str = "spatialdwls_spot_id",
    allow_ordinal_row_fallback: bool = True,
) -> dict[str, Any]:
    """Score predicted cell-type proportions against known spot composition.

    The metric definitions mirror the STdeconv benchmark scripts: spot-level JSD
    summarized by median, per-cell-type RMSE, and global RMSE over the aligned
    composition matrix.
    """
    pred = _read_composition_csv(prediction_csv)
    truth = _read_composition_csv(truth_csv)
    row_alignment_mode = "shared_index"
    if row_alignment_csv is not None:
        pred, truth, row_alignment_mode = _apply_row_alignment(
            prediction=pred,
            truth=truth,
            row_alignment_csv=row_alignment_csv,
            prediction_row_id_column=prediction_row_id_column,
            truth_row_id_column=truth_row_id_column,
            allow_ordinal_row_fallback=allow_ordinal_row_fallback,
        )

    shared_rows = pred.index.intersection(truth.index)
    shared_cols = pred.columns.intersection(truth.columns)
    if len(shared_rows) == 0:
        raise ValueError("prediction and truth have no shared spot/cell indices")
    if len(shared_cols) == 0:
        raise ValueError("prediction and truth have no shared cell-type columns")

    pred = pred.loc[shared_rows, shared_cols]
    truth = truth.loc[shared_rows, shared_cols]
    if normalize_rows:
        pred = _row_normalize(pred)
        truth = _row_normalize(truth)

    jsd_by_spot = [
        _jensen_shannon_divergence(pred.iloc[i].to_numpy(), truth.iloc[i].to_numpy())
        for i in range(len(shared_rows))
    ]
    diff = pred.to_numpy(dtype=float) - truth.to_numpy(dtype=float)
    per_type_rmse = {
        col: float(math.sqrt(np.mean(np.square(diff[:, idx]))))
        for idx, col in enumerate(shared_cols)
    }
    total_rmse = float(math.sqrt(np.mean(np.square(diff))))
    jsd_quantiles = np.quantile(jsd_by_spot, [0.25, 0.5, 0.75])

    return {
        "schema_version": DECONVOLUTION_METRICS_SCHEMA,
        "prediction_csv": prediction_csv.as_posix(),
        "truth_csv": truth_csv.as_posix(),
        "n_spots": int(len(shared_rows)),
        "n_cell_types": int(len(shared_cols)),
        "cell_types": list(shared_cols),
        "row_alignment_mode": row_alignment_mode,
        "row_alignment_csv": row_alignment_csv.as_posix() if row_alignment_csv is not None else None,
        "median_jsd": float(round(jsd_quantiles[1], 5)),
        "jsd_q25": float(round(jsd_quantiles[0], 5)),
        "jsd_q75": float(round(jsd_quantiles[2], 5)),
        "total_rmse": total_rmse,
        "per_cell_type_rmse": per_type_rmse,
        "lower_is_better": ["median_jsd", "total_rmse"],
    }


def summarize_deconvolution_prediction_dir(result_dir: Path) -> dict[str, Any]:
    """Summarize available deconvolution prediction CSVs without claiming GT metrics."""
    rows: list[dict[str, Any]] = []
    for path in sorted(result_dir.glob("*.csv")):
        table = _read_composition_csv(path)
        row_sums = table.sum(axis=1)
        rows.append(
            {
                "tool": path.stem,
                "path": path.as_posix(),
                "n_spots": int(table.shape[0]),
                "n_cell_types": int(table.shape[1]),
                "cell_types": list(table.columns),
                "row_sum_min": float(row_sums.min()),
                "row_sum_median": float(row_sums.median()),
                "row_sum_max": float(row_sums.max()),
            }
        )
    return {
        "schema_version": DECONVOLUTION_EVIDENCE_SCHEMA,
        "source_dir": result_dir.as_posix(),
        "n_tools": len(rows),
        "tools": rows,
        "warnings": [
            "This summarizes retained prediction outputs only; JSD/RMSE require a verified ground-truth composition CSV."
        ],
    }


def score_deconvolution_prediction_dir(
    result_dir: Path,
    truth_csv: Path,
    *,
    normalize_rows: bool = True,
) -> dict[str, Any]:
    """Score every retained prediction CSV in a directory against one GT table."""
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for path in sorted(result_dir.glob("*.csv")):
        try:
            metrics = score_deconvolution_composition(
                prediction_csv=path,
                truth_csv=truth_csv,
                normalize_rows=normalize_rows,
            )
        except Exception as exc:  # keep batch evidence for other tools
            failures.append({"tool": path.stem, "path": path.as_posix(), "error": str(exc)})
            continue
        rows.append({"tool": path.stem, **metrics})

    return {
        "schema_version": DECONVOLUTION_METRICS_BATCH_SCHEMA,
        "result_dir": result_dir.as_posix(),
        "truth_csv": truth_csv.as_posix(),
        "n_scored": len(rows),
        "n_failed": len(failures),
        "results": rows,
        "failures": failures,
        "ranked_by": ["median_jsd", "total_rmse"],
    }


def write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


# ── SpatialBenchmarking (Li et al., Nature Methods 2022) official scoring ─────
# Ported from the benchmark's BLAST_CelltypeDeconvolution.ipynb `compare_results`:
# per cell type, clip predictions to [0, 1], NaN -> 0, SSIM on max-normalised
# vectors, JSD from scipy; the dataset score is the mean over cell types.


def spatialbenchmarking_label(name: object) -> str:
    """The benchmark's `str_remove_spe`: every non-alphanumeric character -> '_'."""
    return "".join(c if c.isalnum() else "_" for c in str(name))


def _spatialbenchmarking_ssim(im1: np.ndarray, im2: np.ndarray, M: float = 1) -> float:
    im1, im2 = im1 / im1.max(), im2 / im2.max()
    mu1, mu2 = im1.mean(), im2.mean()
    sigma1 = np.sqrt(((im1 - mu1) ** 2).mean())
    sigma2 = np.sqrt(((im2 - mu2) ** 2).mean())
    sigma12 = ((im1 - mu1) * (im2 - mu2)).mean()
    C1, C2 = (0.01 * M) ** 2, (0.03 * M) ** 2
    C3 = C2 / 2
    l12 = (2 * mu1 * mu2 + C1) / (mu1 ** 2 + mu2 ** 2 + C1)
    c12 = (2 * sigma1 * sigma2 + C2) / (sigma1 ** 2 + sigma2 ** 2 + C2)
    s12 = (sigma12 + C3) / (sigma1 * sigma2 + C3)
    return float(l12 * c12 * s12)


def spatialbenchmarking_compare_results(truth: pd.DataFrame, pred: pd.DataFrame) -> pd.DataFrame:
    """Per-cell-type PCC / SSIM / RMSE / JSD, as the benchmark computes them.

    ``truth`` and ``pred`` are spots x cell types with identical index and columns;
    ``truth`` rows are proportions (the benchmark row-normalises its cell counts).
    """
    from scipy.spatial.distance import jensenshannon
    from scipy.stats import pearsonr

    rows: dict[str, dict[str, float]] = {}
    for cell_type in truth.columns:
        g = truth[cell_type].to_numpy(dtype=float)
        p = np.nan_to_num(np.clip(pred[cell_type].to_numpy(dtype=float), 0, 1))
        rows[cell_type] = {
            "PCC": float(pearsonr(g, p)[0]) if g.std() > 0 and p.std() > 0 else float("nan"),
            "SSIM": _spatialbenchmarking_ssim(g, p) if g.max() > 0 and p.max() > 0 else float("nan"),
            "RMSE": float(np.sqrt(np.mean((g - p) ** 2))),
            "JSD": float(jensenshannon(g, p)) if g.sum() > 0 and p.sum() > 0 else float("nan"),
        }
    return pd.DataFrame(rows).T


def score_spatialbenchmarking_prediction(density: pd.DataFrame, pred: pd.DataFrame) -> dict[str, Any]:
    """Align a prediction to the benchmark's `uns['density']` counts and score it.

    Truth counts are row-normalised to proportions; both sides get the benchmark's
    label cleaning; a cell type the tool never predicted is scored as all-zero (the
    benchmark does the same). Only spots the tool returned are scored, and how many
    that was is reported, so a bounded run cannot pass for a full one.
    """
    truth = density.copy()
    truth.index = truth.index.astype(str)
    truth.columns = [spatialbenchmarking_label(c) for c in truth.columns]
    truth = truth.div(truth.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    pred = pred.copy()
    pred.index = pred.index.astype(str)
    pred.columns = [spatialbenchmarking_label(c) for c in pred.columns]
    missing_types = sorted(set(truth.columns) - set(pred.columns))
    for cell_type in missing_types:
        pred[cell_type] = 0.0
    spots = [s for s in truth.index if s in set(pred.index)]
    if not spots:
        raise ValueError("prediction shares no spot ids with the truth table")
    per_type = spatialbenchmarking_compare_results(truth.loc[spots], pred.loc[spots, truth.columns])
    means = per_type.mean(numeric_only=True)
    return {
        "PCC": float(means["PCC"]),
        "SSIM": float(means["SSIM"]),
        "RMSE": float(means["RMSE"]),
        "JSD": float(means["JSD"]),
        "n_spots_scored": int(len(spots)),
        "n_spots_total": int(len(truth)),
        "n_cell_types": int(truth.shape[1]),
        "cell_types_not_predicted": missing_types,
        "per_cell_type": per_type.to_dict(orient="index"),
    }
