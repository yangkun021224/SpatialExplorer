"""Extract deconvolution paper baseline metrics from supplementary Excel files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


SCHEMA_VERSION = "deconvolution_paper_metrics.v1"


def extract_deconvolution_paper_metrics(xlsx_path: Path) -> dict[str, Any]:
    """Extract key STdeconv benchmark JSD/RMSE baseline tables.

    The supplementary workbook contains paper-reported metrics. These values can
    be used for baseline comparison, but they are not a replacement for the
    ground-truth composition matrix needed to rescore newly generated outputs.
    """
    workbook = load_workbook(xlsx_path, read_only=False, data_only=True)
    figure_3a = _read_simple_metric_sheet(workbook["Figure 3A"])
    figure_3b = _read_simple_metric_sheet(workbook["Figure 3B"])

    return {
        "schema_version": SCHEMA_VERSION,
        "xlsx_path": xlsx_path.as_posix(),
        "figure_3a_seqfish": figure_3a,
        "figure_3b_merfish": figure_3b,
        "best": {
            "figure_3a_seqfish_by_jsd": _best_lower(figure_3a, "JSD"),
            "figure_3a_seqfish_by_rmse": _best_lower(figure_3a, "RMSE"),
            "figure_3b_merfish_by_jsd": _best_lower(figure_3b, "JSD"),
            "figure_3b_merfish_by_rmse": _best_lower(figure_3b, "RMSE"),
        },
        "notes": [
            "These are paper-reported baseline metrics from the supplementary workbook.",
            "Rescoring new Agent outputs still requires the matching spot-level ground-truth composition matrix.",
        ],
    }


def write_deconvolution_paper_metrics(xlsx_path: Path, out_json: Path) -> dict[str, Any]:
    payload = extract_deconvolution_paper_metrics(xlsx_path)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def _read_simple_metric_sheet(sheet) -> dict[str, dict[str, float]]:
    headers = [sheet.cell(row=1, column=col).value for col in range(1, sheet.max_column + 1)]
    metric_cols: dict[str, int] = {}
    for idx, header in enumerate(headers, start=1):
        if isinstance(header, str) and header.strip() in {"JSD", "RMSE", "total_RMSE"}:
            metric_cols[header.strip()] = idx
    if "JSD" not in metric_cols:
        metric_cols["JSD"] = 2
    if "RMSE" not in metric_cols and "total_RMSE" not in metric_cols:
        metric_cols["RMSE"] = 3

    rows: dict[str, dict[str, float]] = {}
    for row_idx in range(2, sheet.max_row + 1):
        method = sheet.cell(row=row_idx, column=1).value
        if not method:
            continue
        metrics: dict[str, float] = {}
        for metric, col_idx in metric_cols.items():
            value = sheet.cell(row=row_idx, column=col_idx).value
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                key = "RMSE" if metric == "total_RMSE" else metric
                metrics[key] = float(value)
        if metrics:
            rows[str(method)] = metrics
    return rows


def _best_lower(rows: dict[str, dict[str, float]], metric: str) -> dict[str, Any]:
    best_method: str | None = None
    best_value: float | None = None
    for method, metrics in rows.items():
        value = metrics.get(metric)
        if value is None:
            continue
        if best_value is None or value < best_value:
            best_method = method
            best_value = value
    return {"method": best_method, "metric": metric, "value": best_value}
