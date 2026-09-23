#!/usr/bin/env python3
"""Score seqFISH+ retained deconvolution predictions against supplemental GT."""

from __future__ import annotations

import argparse
import json
import math
import re
import string
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


SCHEMA_VERSION = "deconvolution_seqfish_spatialdwls_gt_metrics.v1"
DEFAULT_GT_ZIP = Path(
    "data/functions/deconv/raw/supplementary/spatialDWLS_dataset-main.zip"
)
DEFAULT_GT_MEMBER = (
    "spatialDWLS_dataset-main/datasets/simulate_data_seqFISH_plus/"
    "groudtruth_cell_percentage.txt"
)
DEFAULT_LOCATION_CSV = Path(
    "data/functions/deconv/raw/supplementary/seqFISH+/datasets/seqFISH+/"
    "Out_rect_locations.csv"
)
DEFAULT_PREDICTION_DIR = Path(
    "data/functions/deconv/tools/STdeconv_benchmark-main/STdeconv_benchmark-main/"
    "methods/seqFISH_10000_result"
)
DEFAULT_OUT_CSV = Path(
    "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.csv"
)
DEFAULT_OUT_JSON = Path(
    "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json"
)
DEFAULT_OUT_TRUTH_CSV = Path(
    "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv"
)
DEFAULT_OUT_ALIGNMENT_CSV = Path(
    "data/derived/_audits/deconvolution_trials/seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv"
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gt-zip", type=Path, default=DEFAULT_GT_ZIP)
    parser.add_argument("--gt-member", default=DEFAULT_GT_MEMBER)
    parser.add_argument("--location-csv", type=Path, default=DEFAULT_LOCATION_CSV)
    parser.add_argument("--prediction-dir", type=Path, default=DEFAULT_PREDICTION_DIR)
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-truth-csv", type=Path, default=DEFAULT_OUT_TRUTH_CSV)
    parser.add_argument("--out-alignment-csv", type=Path, default=DEFAULT_OUT_ALIGNMENT_CSV)
    args = parser.parse_args()

    payload = score_seqfish_spatialdwls_gt(
        gt_zip=args.gt_zip,
        gt_member=args.gt_member,
        location_csv=args.location_csv,
        prediction_dir=args.prediction_dir,
        out_csv=args.out_csv,
        out_json=args.out_json,
        out_truth_csv=args.out_truth_csv,
        out_alignment_csv=args.out_alignment_csv,
    )
    print(
        "wrote {json_path} scored={scored} coordinate_aligned={coordinate} "
        "ordinal_fallback={fallback} failed={failed}".format(
            json_path=args.out_json,
            scored=payload["n_scored"],
            coordinate=payload["alignment_counts"].get("rect_index_coordinate", 0),
            fallback=payload["alignment_counts"].get("ordinal_loc_order_fallback", 0),
            failed=payload["n_failed"],
        )
    )


def score_seqfish_spatialdwls_gt(
    *,
    gt_zip: Path,
    gt_member: str,
    location_csv: Path,
    prediction_dir: Path,
    out_csv: Path,
    out_json: Path,
    out_truth_csv: Path,
    out_alignment_csv: Path,
) -> dict[str, Any]:
    gt_raw = _read_spatialdwls_gt(gt_zip, gt_member)
    truth = _prepare_truth(gt_raw)
    alignment = _read_rect_index_alignment(location_csv)

    truth_by_rect_order = truth.loc[alignment["spatialdwls_spot_id"]]
    truth_by_rect_order.to_csv(_ensure_parent(out_truth_csv))
    alignment.to_csv(_ensure_parent(out_alignment_csv), index=False)

    results: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for prediction_csv in sorted(prediction_dir.glob("*.csv")):
        try:
            prediction = _read_prediction_csv(prediction_csv)
            aligned_prediction, aligned_truth, alignment_mode = _align_prediction_to_truth(
                prediction=prediction,
                truth=truth,
                alignment=alignment,
            )
            metrics = _score_aligned_compositions(aligned_prediction, aligned_truth)
            results.append(
                {
                    "method": prediction_csv.stem,
                    "prediction_csv": prediction_csv.as_posix(),
                    "alignment": alignment_mode,
                    **metrics,
                }
            )
        except Exception as exc:  # keep the batch auditable if one method is malformed
            failures.append(
                {
                    "method": prediction_csv.stem,
                    "prediction_csv": prediction_csv.as_posix(),
                    "error": str(exc),
                }
            )

    results = sorted(results, key=lambda row: (row["JSD_median"], row["total_RMSE"], row["method"]))
    result_table = _result_table(results)
    result_table.to_csv(_ensure_parent(out_csv), index=False)

    alignment_counts: dict[str, int] = {}
    for row in results:
        alignment_counts[row["alignment"]] = alignment_counts.get(row["alignment"], 0) + 1

    coordinate_results = [
        row for row in results if row["alignment"] == "rect_index_coordinate"
    ]
    payload = {
        "schema_version": SCHEMA_VERSION,
        "dataset": "seqFISH+ simulated 10000 genes",
        "sources": {
            "gt_zip": gt_zip.as_posix(),
            "gt_member": gt_member,
            "location_csv": location_csv.as_posix(),
            "prediction_dir": prediction_dir.as_posix(),
        },
        "outputs": {
            "metrics_csv": out_csv.as_posix(),
            "metrics_json": out_json.as_posix(),
            "derived_truth_csv": out_truth_csv.as_posix(),
            "rectindex_alignment_csv": out_alignment_csv.as_posix(),
        },
        "truth_summary": {
            "n_spots": int(truth.shape[0]),
            "original_cell_types": list(gt_raw.columns),
            "scored_cell_types": list(truth.columns),
            "transforms": [
                "rename astrocyte -> astrocytes",
                "merge OPC into Olig",
                "normalize cell-type punctuation to match benchmark prediction columns",
            ],
            "location_coordinate_transform": "spatialDWLS_spot_id = X || '_' || (Y - 2000)",
            "location_coordinate_set_matches_gt": bool(
                set(alignment["spatialdwls_spot_id"]) == set(truth.index)
            ),
        },
        "metric_definition": {
            "source": (
                "data/functions/deconv/tools/STdeconv_benchmark-main/"
                "STdeconv_benchmark-main/evaluation & visualization/metrics.R"
            ),
            "JSD_median": "per-spot Jensen-Shannon divergence with log2, median over spots",
            "total_RMSE": "sqrt(sum squared error / (n_spots * n_cell_types))",
            "per_cell_type_RMSE": "sqrt(mean squared error) per aligned cell type",
            "lower_is_better": ["JSD_median", "total_RMSE"],
        },
        "alignment_notes": {
            "rect_index_coordinate": (
                "Prediction row IDs are Rect_index values found in Out_rect_locations.csv; "
                "rows are mapped to spatialDWLS GT coordinates before scoring."
            ),
            "ordinal_loc_order_fallback": (
                "Prediction row IDs are consecutive 0..70 rather than Rect_index values; "
                "rows are aligned to the Out_rect_locations.csv order. Treat these rows as "
                "weaker evidence than coordinate-aligned rows."
            ),
        },
        "n_prediction_csvs": len(list(prediction_dir.glob("*.csv"))),
        "n_scored": len(results),
        "n_failed": len(failures),
        "alignment_counts": alignment_counts,
        "best_by_jsd_all": _best(results, "JSD_median"),
        "best_by_rmse_all": _best(results, "total_RMSE"),
        "best_by_jsd_coordinate_aligned": _best(coordinate_results, "JSD_median"),
        "best_by_rmse_coordinate_aligned": _best(coordinate_results, "total_RMSE"),
        "results": results,
        "failures": failures,
        "warnings": [
            "This is real seqFISH+ spot-level GT scoring from supplemental spatialDWLS GT, not MERFISH scoring.",
            "Rows with ordinal_loc_order_fallback lack Rect_index-preserving row IDs and should not be treated as equally strong as coordinate-aligned rows.",
            "MERFISH remains blocked without simMERFISH_20.RDS/gtSpotTopics and matching MERFISH method prediction tables.",
        ],
    }
    _ensure_parent(out_json).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def _read_spatialdwls_gt(gt_zip: Path, gt_member: str) -> pd.DataFrame:
    if not gt_zip.exists():
        raise FileNotFoundError(f"GT zip does not exist: {gt_zip}")
    with zipfile.ZipFile(gt_zip) as handle:
        if gt_member not in handle.namelist():
            raise FileNotFoundError(f"GT member not found in zip: {gt_member}")
        return pd.read_csv(handle.open(gt_member), sep="\t", index_col=0)


def _prepare_truth(gt_raw: pd.DataFrame) -> pd.DataFrame:
    required = {"iNeuron", "eNeuron", "OPC", "Olig", "astrocyte", "endo_mural", "microglia"}
    missing = sorted(required - set(gt_raw.columns))
    if missing:
        raise ValueError(f"spatialDWLS GT is missing required columns: {missing}")

    truth = gt_raw.copy()
    truth = truth.rename(columns={"astrocyte": "astrocytes"})
    truth["Olig"] = pd.to_numeric(truth["Olig"], errors="coerce").fillna(0.0) + pd.to_numeric(
        truth["OPC"], errors="coerce"
    ).fillna(0.0)
    truth = truth.drop(columns=["OPC"])
    truth = truth.apply(pd.to_numeric, errors="coerce").fillna(0.0)
    truth.columns = [_normalize_cell_type_name(col) for col in truth.columns]
    if truth.index.duplicated().any():
        raise ValueError("spatialDWLS GT has duplicate spot IDs")
    return truth


def _read_rect_index_alignment(location_csv: Path) -> pd.DataFrame:
    if not location_csv.exists():
        raise FileNotFoundError(f"seqFISH+ location CSV does not exist: {location_csv}")
    location = pd.read_csv(location_csv, index_col=0)
    missing = sorted({"X", "Y"} - set(location.columns))
    if missing:
        raise ValueError(f"location CSV is missing required columns: {missing}")
    rows = []
    for rect_index, row in location.iterrows():
        rows.append(
            {
                "rect_index": str(rect_index),
                "X": int(row["X"]),
                "Y": int(row["Y"]),
                "spatialdwls_spot_id": f"{int(row['X'])}_{int(row['Y']) - 2000}",
            }
        )
    alignment = pd.DataFrame(rows)
    if alignment["rect_index"].duplicated().any():
        raise ValueError("location CSV has duplicate Rect_index values")
    if alignment["spatialdwls_spot_id"].duplicated().any():
        raise ValueError("location CSV maps to duplicate spatialDWLS spot IDs")
    return alignment


def _read_prediction_csv(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, index_col=0)
    if frame.empty:
        raise ValueError(f"prediction CSV is empty: {path}")
    numeric = frame.apply(pd.to_numeric, errors="coerce").fillna(0.0)
    numeric.columns = [_normalize_cell_type_name(col) for col in numeric.columns]
    numeric.index = [str(idx) for idx in numeric.index]
    return numeric


def _align_prediction_to_truth(
    *,
    prediction: pd.DataFrame,
    truth: pd.DataFrame,
    alignment: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    rect_to_spot = dict(zip(alignment["rect_index"], alignment["spatialdwls_spot_id"], strict=True))
    prediction_indices = list(prediction.index)
    if set(prediction_indices).issubset(rect_to_spot):
        spot_ids = [rect_to_spot[idx] for idx in prediction_indices]
        aligned_prediction = prediction.copy()
        aligned_prediction.index = spot_ids
        aligned_truth = truth.loc[spot_ids]
        return aligned_prediction, aligned_truth, "rect_index_coordinate"

    if len(prediction) != len(alignment):
        raise ValueError(
            "prediction row IDs are not Rect_index values and row count does not match location table"
        )
    spot_ids = list(alignment["spatialdwls_spot_id"])
    aligned_prediction = prediction.copy()
    aligned_prediction.index = spot_ids
    aligned_truth = truth.loc[spot_ids]
    return aligned_prediction, aligned_truth, "ordinal_loc_order_fallback"


def _score_aligned_compositions(prediction: pd.DataFrame, truth: pd.DataFrame) -> dict[str, Any]:
    shared_cols = prediction.columns.intersection(truth.columns)
    if len(shared_cols) == 0:
        raise ValueError("prediction and truth have no shared cell-type columns")
    prediction = _row_normalize(prediction.loc[:, shared_cols])
    truth = _row_normalize(truth.loc[:, shared_cols])

    jsd_by_spot = [
        _jensen_shannon_divergence(prediction.iloc[idx].to_numpy(), truth.iloc[idx].to_numpy())
        for idx in range(len(prediction))
    ]
    diff = prediction.to_numpy(dtype=float) - truth.to_numpy(dtype=float)
    per_cell_type_rmse = {
        col: float(math.sqrt(np.mean(np.square(diff[:, idx]))))
        for idx, col in enumerate(shared_cols)
    }
    quantiles = np.quantile(jsd_by_spot, [0.25, 0.5, 0.75])
    return {
        "n_spots": int(len(prediction)),
        "n_cell_types": int(len(shared_cols)),
        "cell_types": list(shared_cols),
        "JSD_q25": float(quantiles[0]),
        "JSD_median": float(quantiles[1]),
        "JSD_q75": float(quantiles[2]),
        "total_RMSE": float(math.sqrt(np.mean(np.square(diff)))),
        "per_cell_type_RMSE": per_cell_type_rmse,
    }


def _result_table(results: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for result in results:
        row = {
            "method": result["method"],
            "alignment": result["alignment"],
            "JSD_median": result["JSD_median"],
            "total_RMSE": result["total_RMSE"],
            "JSD_q25": result["JSD_q25"],
            "JSD_q75": result["JSD_q75"],
            "n_spots": result["n_spots"],
            "n_cell_types": result["n_cell_types"],
        }
        for cell_type, rmse in result["per_cell_type_RMSE"].items():
            row[f"RMSE_{cell_type}"] = rmse
        rows.append(row)
    return pd.DataFrame(rows)


def _best(results: list[dict[str, Any]], metric: str) -> dict[str, Any] | None:
    if not results:
        return None
    best = min(results, key=lambda row: (row[metric], row["method"]))
    return {
        "method": best["method"],
        "alignment": best["alignment"],
        "JSD_median": best["JSD_median"],
        "total_RMSE": best["total_RMSE"],
    }


def _normalize_cell_type_name(name: object) -> str:
    text = str(name).strip()
    text = text.translate(str.maketrans({char: "." for char in string.punctuation}))
    text = re.sub(r"[\s_]+", ".", text)
    text = re.sub(r"\.+", ".", text)
    return text


def _row_normalize(frame: pd.DataFrame) -> pd.DataFrame:
    values = frame.astype(float).clip(lower=0.0)
    sums = values.sum(axis=1)
    normalized = values.copy()
    nonzero = sums > 0
    normalized.loc[nonzero] = normalized.loc[nonzero].div(sums.loc[nonzero], axis=0)
    return normalized


def _jensen_shannon_divergence(p: np.ndarray, q: np.ndarray) -> float:
    p = np.asarray(p, dtype=float)
    q = np.asarray(q, dtype=float)
    if q.sum() <= 0:
        return 1.0
    p = p / p.sum() if p.sum() > 0 else np.zeros_like(q)
    q = q / q.sum()
    m = 0.5 * (p + q)

    def kld(a: np.ndarray, b: np.ndarray) -> float:
        mask = a > 0
        if not mask.any():
            return 0.0
        return float(np.sum(a[mask] * np.log2(a[mask] / b[mask])))

    return 0.5 * kld(p, m) + 0.5 * kld(q, m)


def _ensure_parent(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


if __name__ == "__main__":
    main()
