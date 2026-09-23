"""Validate candidate deconvolution ground-truth resources before scoring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from .deconvolution_metrics import _read_composition_csv


SCHEMA_VERSION = "deconvolution_gt_candidate_validation.v1"
DEFAULT_SEQFISH_RESULT_DIR = Path(
    "data/functions/deconv/tools/STdeconv_benchmark-main/STdeconv_benchmark-main/"
    "methods/seqFISH_10000_result"
)


def validate_deconvolution_gt_candidate(
    root: Path,
    *,
    truth_csv: Path | None = None,
    prediction_dir: Path | None = None,
    location_csv: Path | None = None,
    merfish_rds: Path | None = None,
) -> dict[str, Any]:
    """Validate whether candidate GT resources can unlock JSD/RMSE scoring."""
    root = Path(root)
    prediction_dir = _resolve(root, prediction_dir or DEFAULT_SEQFISH_RESULT_DIR)
    truth_csv_resolved = _resolve(root, truth_csv) if truth_csv is not None else None
    location_csv_resolved = _resolve(root, location_csv) if location_csv is not None else None
    merfish_rds_resolved = _resolve(root, merfish_rds) if merfish_rds is not None else None

    prediction_summary = _summarize_predictions(prediction_dir)
    truth_summary = _summarize_truth(truth_csv_resolved)
    location_summary = _summarize_location(location_csv_resolved, truth_summary)
    merfish_summary = _summarize_merfish_rds(merfish_rds_resolved)

    warnings: list[str] = []
    status = "blocked_missing_truth_csv"
    if truth_summary["exists"] and not truth_summary.get("readable"):
        status = "blocked_truth_csv_unreadable"
        warnings.append(str(truth_summary.get("error")))
    elif truth_summary["exists"]:
        overlap = _prediction_overlap(prediction_dir, truth_summary)
        prediction_summary["overlap_with_truth"] = overlap
        if not overlap["has_scoring_candidate"]:
            status = "blocked_truth_prediction_schema_mismatch"
            warnings.append("Candidate truth CSV does not share both spot rows and cell-type columns with any retained prediction CSV.")
        elif truth_summary.get("row_sum_zero_count", 0) > 0:
            status = "blocked_truth_zero_rows"
            warnings.append("Candidate truth CSV has zero-sum rows; inspect before scoring.")
        elif truth_summary.get("negative_value_count", 0) > 0:
            status = "blocked_truth_negative_values"
            warnings.append("Candidate truth CSV has negative values; inspect before scoring.")
        else:
            status = "ready_for_seqfish_jsd_rmse_scoring"
    else:
        warnings.append("No candidate Out_cell_ratio_1x.csv truth CSV was provided or found.")

    if merfish_summary.get("exists") and not merfish_summary.get("validated_gtSpotTopics"):
        warnings.append("MERFISH RDS candidate exists but still needs R-side gtSpotTopics validation before MERFISH JSD/RMSE.")

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": "exact_Out_cell_ratio_1x_candidate_gate",
        "current_supplemental_seqfish_rescoring": {
            "available": (root / "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json").exists(),
            "audit_doc": "docs/DECONVOLUTION_GT_AUDIT.md",
            "metrics_json": "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json",
            "note": (
                "This validator gates an exact Out_cell_ratio_1x.csv candidate. "
                "Supplemental spatialDWLS seqFISH+ rescoring is tracked separately."
            ),
        },
        "status": status,
        "root": root.as_posix(),
        "truth_csv": truth_csv_resolved.as_posix() if truth_csv_resolved else None,
        "prediction_dir": prediction_dir.as_posix(),
        "location_csv": location_csv_resolved.as_posix() if location_csv_resolved else None,
        "merfish_rds": merfish_rds_resolved.as_posix() if merfish_rds_resolved else None,
        "truth_summary": truth_summary,
        "prediction_summary": prediction_summary,
        "location_summary": location_summary,
        "merfish_rds_summary": merfish_summary,
        "scoring_gate": {
            "seqfish_jsd_rmse_ready": status == "ready_for_seqfish_jsd_rmse_scoring",
            "merfish_jsd_rmse_ready": bool(merfish_summary.get("validated_gtSpotTopics")),
            "allowed_next_command_if_ready": (
                "scripts/score_deconvolution_predictions.py --truth-csv <verified Out_cell_ratio_1x.csv>"
            ),
            "must_not_score_if_status": [
                "blocked_missing_truth_csv",
                "blocked_truth_csv_unreadable",
                "blocked_truth_prediction_schema_mismatch",
                "blocked_truth_zero_rows",
                "blocked_truth_negative_values",
            ],
        },
        "warnings": warnings,
    }


def write_deconvolution_gt_candidate_validation(
    root: Path,
    *,
    truth_csv: Path | None = None,
    prediction_dir: Path | None = None,
    location_csv: Path | None = None,
    merfish_rds: Path | None = None,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> dict[str, Any]:
    payload = validate_deconvolution_gt_candidate(
        root,
        truth_csv=truth_csv,
        prediction_dir=prediction_dir,
        location_csv=location_csv,
        merfish_rds=merfish_rds,
    )
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_deconvolution_gt_candidate_markdown(payload), encoding="utf-8")
    return payload


def render_deconvolution_gt_candidate_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Deconvolution GT Candidate Validation",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- scope: `{payload.get('scope')}`",
        f"- status: `{payload['status']}`",
        f"- truth CSV: `{payload.get('truth_csv')}`",
        f"- prediction dir: `{payload.get('prediction_dir')}`",
        "",
        "## Current Supplemental seqFISH+ Rescoring",
        "",
    ]
    supplemental = payload.get("current_supplemental_seqfish_rescoring") or {}
    for key in ("available", "audit_doc", "metrics_json", "note"):
        if key in supplemental:
            lines.append(f"- {key}: `{supplemental[key]}`")
    lines.extend(
        [
            "",
        "## Truth Summary",
        "",
        ]
    )
    truth = payload.get("truth_summary") or {}
    for key in (
        "exists",
        "readable",
        "n_spots",
        "n_cell_types",
        "row_sum_min",
        "row_sum_median",
        "row_sum_max",
        "row_sum_zero_count",
        "negative_value_count",
    ):
        if key in truth:
            lines.append(f"- {key}: `{truth[key]}`")

    pred = payload.get("prediction_summary") or {}
    lines.extend(
        [
            "",
            "## Prediction Overlap",
            "",
            f"- prediction CSV count: `{pred.get('prediction_csv_count')}`",
        ]
    )
    overlap = pred.get("overlap_with_truth") or {}
    if overlap:
        lines.append(f"- has scoring candidate: `{overlap.get('has_scoring_candidate')}`")
        lines.append(f"- best shared spots: `{overlap.get('best_shared_spots')}`")
        lines.append(f"- best shared cell types: `{overlap.get('best_shared_cell_types')}`")
        lines.append("")
        lines.append("| tool | shared spots | shared cell types | scoreable |")
        lines.append("|---|---:|---:|---|")
        for row in overlap.get("tools", []):
            lines.append(
                f"| {row['tool']} | {row['shared_spots']} | {row['shared_cell_types']} | {row['scoreable']} |"
            )

    gate = payload.get("scoring_gate") or {}
    lines.extend(
        [
            "",
            "## Scoring Gate",
            "",
            f"- exact Out_cell_ratio_1x seqFISH JSD/RMSE ready: `{gate.get('seqfish_jsd_rmse_ready')}`",
            f"- MERFISH JSD/RMSE ready: `{gate.get('merfish_jsd_rmse_ready')}`",
        ]
    )

    if payload.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        for warning in payload["warnings"]:
            lines.append(f"- {warning}")
    return "\n".join(lines) + "\n"


def _resolve(root: Path, path: Path | None) -> Path:
    if path is None:
        return path
    path = Path(path)
    return path if path.is_absolute() else root / path


def _summarize_truth(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"exists": False, "readable": False}
    if not path.exists():
        return {"exists": False, "readable": False, "path": path.as_posix()}
    try:
        table = _read_composition_csv(path)
    except Exception as exc:
        return {"exists": True, "readable": False, "path": path.as_posix(), "error": str(exc)}
    row_sums = table.sum(axis=1)
    return {
        "exists": True,
        "readable": True,
        "path": path.as_posix(),
        "n_spots": int(table.shape[0]),
        "n_cell_types": int(table.shape[1]),
        "cell_types": list(table.columns),
        "spot_ids_preview": [str(item) for item in list(table.index[:5])],
        "row_sum_min": float(row_sums.min()),
        "row_sum_median": float(row_sums.median()),
        "row_sum_max": float(row_sums.max()),
        "row_sum_zero_count": int((row_sums <= 0).sum()),
        "negative_value_count": int((table < 0).sum().sum()),
    }


def _summarize_predictions(prediction_dir: Path) -> dict[str, Any]:
    paths = sorted(prediction_dir.glob("*.csv")) if prediction_dir.exists() else []
    return {
        "exists": prediction_dir.exists(),
        "prediction_csv_count": len(paths),
        "prediction_csvs": [path.as_posix() for path in paths],
    }


def _prediction_overlap(prediction_dir: Path, truth_summary: dict[str, Any]) -> dict[str, Any]:
    truth_path = Path(truth_summary["path"])
    truth = _read_composition_csv(truth_path)
    rows = []
    for path in sorted(prediction_dir.glob("*.csv")):
        try:
            pred = _read_composition_csv(path)
        except Exception as exc:
            rows.append(
                {
                    "tool": path.stem,
                    "path": path.as_posix(),
                    "readable": False,
                    "error": str(exc),
                    "shared_spots": 0,
                    "shared_cell_types": 0,
                    "scoreable": False,
                }
            )
            continue
        shared_spots = pred.index.intersection(truth.index)
        shared_cell_types = pred.columns.intersection(truth.columns)
        rows.append(
            {
                "tool": path.stem,
                "path": path.as_posix(),
                "readable": True,
                "n_prediction_spots": int(pred.shape[0]),
                "n_prediction_cell_types": int(pred.shape[1]),
                "shared_spots": int(len(shared_spots)),
                "shared_cell_types": int(len(shared_cell_types)),
                "shared_cell_type_names": list(shared_cell_types),
                "scoreable": bool(len(shared_spots) > 0 and len(shared_cell_types) > 0),
            }
        )
    return {
        "has_scoring_candidate": any(row["scoreable"] for row in rows),
        "best_shared_spots": max((row["shared_spots"] for row in rows), default=0),
        "best_shared_cell_types": max((row["shared_cell_types"] for row in rows), default=0),
        "tools": rows,
    }


def _summarize_location(path: Path | None, truth_summary: dict[str, Any]) -> dict[str, Any]:
    if path is None:
        return {"provided": False, "exists": False}
    if not path.exists():
        return {"provided": True, "exists": False, "path": path.as_posix()}
    try:
        frame = pd.read_csv(path)
    except Exception as exc:
        return {"provided": True, "exists": True, "readable": False, "path": path.as_posix(), "error": str(exc)}
    summary = {
        "provided": True,
        "exists": True,
        "readable": True,
        "path": path.as_posix(),
        "n_rows": int(len(frame)),
        "columns": list(frame.columns),
    }
    if truth_summary.get("readable") and len(frame.columns) > 0:
        truth = _read_composition_csv(Path(truth_summary["path"]))
        candidate_ids = set(frame.iloc[:, 0].astype(str))
        truth_ids = set(str(item) for item in truth.index)
        summary["shared_spots_with_truth"] = len(candidate_ids.intersection(truth_ids))
    return summary


def _summarize_merfish_rds(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"provided": False, "exists": False, "validated_gtSpotTopics": False}
    return {
        "provided": True,
        "exists": path.exists(),
        "path": path.as_posix(),
        "validated_gtSpotTopics": False,
        "required_followup": "Validate in R that the RDS contains gtSpotTopics with spot-level composition truth.",
    }
