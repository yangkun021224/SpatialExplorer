"""Post-run scorer dispatch for Agent runtime candidate outputs."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from spatial_explorer.core5.cci_metrics import score_pathway_f1
from spatial_explorer.core5.cell_type_metrics import score_cell_type_predictions
from spatial_explorer.core5.deconvolution_metrics import score_deconvolution_composition
from spatial_explorer.core5.svg_trial import score_svg_adapter_against_truth
from spatial_explorer.istbench_metrics import _chaos_score


DISPATCH_PRODUCIBLE_OUTPUT_KEYS = {
    "spatial_variable_genes": {"Kendall", "auPRC"},
    "spatial_domain_detection": {"ARI", "NMI", "PAS", "CHAOS"},
    "cell_type_annotation": {
        "accuracy",
        "median_accuracy",
        "macro_f1",
        "weighted_f1",
    },
    "deconvolution": {"JSD", "RMSE"},
    "cell_communication": {"Avg_F1", "f1", "precision", "recall"},
}


def _unsupported_metric_targets(command: dict[str, Any]) -> list[str]:
    function = str(command.get("function") or "")
    supported = DISPATCH_PRODUCIBLE_OUTPUT_KEYS.get(function, set())
    unsupported: list[str] = []
    for target in command.get("metric_targets") or []:
        name = str(target.get("name") or "")
        target_id = str(target.get("target_id") or name)
        if name and name not in supported:
            unsupported.append(target_id)
    return unsupported


def _unsupported_metric_target_blockers(command: dict[str, Any]) -> list[str]:
    return [
        f"unsupported_metric_target:{str(target.get('name') or '')}"
        for target in command.get("metric_targets") or []
        if str(target.get("name") or "")
        and str(target.get("target_id") or target.get("name") or "")
        in _unsupported_metric_targets(command)
    ]


def _truth_method_from_path(path: Path) -> str:
    parts = [part for part in path.parts]
    for index, part in enumerate(parts):
        if part == "benchmark_outputs" and index + 1 < len(parts):
            return str(parts[index + 1])
    return ""


def _svg_truth_provenance_blockers(command: dict[str, Any], truth_csv: Path) -> tuple[dict[str, Any], list[str]]:
    truth_carrier_method = _truth_method_from_path(truth_csv)
    truth_columns: set[str] = set()
    try:
        truth_columns = set(pd.read_csv(truth_csv, nrows=0).columns)
    except Exception:
        truth_columns = set()
    truth_source_type = (
        "simulated_spatial_var"
        if "spatial_var" in truth_columns
        else "method_output_score_table"
    )
    paper_methods = sorted(
        {
            str(target.get("paper_best_method") or "")
            for target in command.get("metric_targets") or []
            if str(target.get("paper_best_method") or "")
        }
    )
    blockers: list[str] = []
    if (
        truth_source_type != "simulated_spatial_var"
        and truth_carrier_method
        and paper_methods
        and truth_carrier_method not in paper_methods
    ):
        blockers.extend(
            f"svg_truth_method_mismatch:{paper_method}!={truth_carrier_method}"
            for paper_method in paper_methods
        )
    return (
        {
            "truth_csv": truth_csv.as_posix(),
            "truth_source_type": truth_source_type,
            "truth_carrier_method": truth_carrier_method,
            "truth_method": "spatial_var" if truth_source_type == "simulated_spatial_var" else truth_carrier_method,
            "paper_target_methods": paper_methods,
            "paper_truth_method_aligned": not blockers,
        },
        blockers,
    )


@dataclass(frozen=True)
class ScorerDispatchResult:
    status: str
    metric_json: Path | None = None
    error: str = ""


def _metric_artifact_path(command: dict[str, Any], out_dir: Path) -> Path:
    for artifact in command.get("expected_artifacts") or []:
        artifact_type = str(artifact.get("artifact_type") or "")
        validator = str(artifact.get("validator") or "")
        relative_path = str(artifact.get("relative_path") or "")
        if relative_path and (artifact_type == "metrics" or "metric" in validator):
            return out_dir / relative_path
    return out_dir / "metrics" / "metrics.json"


def _prediction_artifact_path(command: dict[str, Any], out_dir: Path, validator: str) -> Path:
    for artifact in command.get("expected_artifacts") or []:
        if str(artifact.get("validator") or "") == validator:
            relative_path = str(artifact.get("relative_path") or "")
            if relative_path:
                return out_dir / relative_path
    defaults = {
        "sdd_domain_labels": out_dir / "csv" / "domains.csv",
        "cell_type_prediction_table": out_dir / "csv" / "cell_type_predictions.csv",
        "deconvolution_composition_matrix": out_dir / "csv" / "deconvolution_composition.csv",
        "cci_interaction_table": out_dir / "csv" / "pathway_predictions.csv",
        "cci_pathway_prediction_table": out_dir / "csv" / "pathway_predictions.csv",
    }
    return defaults[validator]


def _truth_path(command: dict[str, Any], key: str) -> Path | None:
    inputs = command.get("scorer_inputs") or {}
    value = str(inputs.get(key) or "")
    if not value:
        return None
    path = Path(value)
    return path if path.is_file() else None


def _write_metric_payload(command: dict[str, Any], out_dir: Path, payload: dict[str, Any]) -> ScorerDispatchResult:
    metric_json = _metric_artifact_path(command, out_dir)
    metric_json.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        **payload,
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }
    metric_json.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return ScorerDispatchResult(status="scored", metric_json=metric_json)


def _score_svg(command: dict[str, Any], out_dir: Path) -> ScorerDispatchResult:
    truth_csv = _truth_path(command, "truth_csv")
    if truth_csv is None:
        return ScorerDispatchResult(
            status="missing_scorer_input",
            error="missing SVG scorer_inputs.truth_csv",
        )
    prediction_csv = out_dir / "csv" / "spatial_variable_genes.csv"
    if not prediction_csv.exists():
        return ScorerDispatchResult(
            status="missing_prediction",
            error="missing csv/spatial_variable_genes.csv",
        )

    metrics = score_svg_adapter_against_truth(
        adapter_csv=prediction_csv,
        truth_csv=truth_csv,
        score_column="score",
    )
    prediction_rows = int(len(pd.read_csv(prediction_csv)))
    truth_rows = int(len(pd.read_csv(truth_csv)))
    joined_rows = int(metrics["n_joined_rows"])
    scope_blockers: list[str] = []
    if joined_rows < truth_rows:
        scope_blockers.append("svg_truth_scope_incomplete")
    if joined_rows < prediction_rows:
        scope_blockers.append("svg_prediction_truth_join_incomplete")
    truth_provenance, provenance_blockers = _svg_truth_provenance_blockers(
        command,
        truth_csv,
    )
    claim_blockers = [*scope_blockers, *provenance_blockers]
    payload = {
        "schema_version": "agent_runtime_svg_metrics.v1",
        "scorer_id": "svg_adapter_truth_scorer",
        "function": "spatial_variable_genes",
        "leaderboard_id": str(command.get("leaderboard_id") or ""),
        "tool": str(command.get("tool_id") or ""),
        "runtime_tool_id": str(command.get("runtime_tool_id") or command.get("tool_id") or ""),
        "Kendall": float(metrics["kendall"]),
        "auPRC": float(metrics["aupr"]),
        "n_joined_rows": joined_rows,
        "prediction_row_count": prediction_rows,
        "truth_row_count": truth_rows,
        "join_key": str(metrics["join_key"]),
        "benchmark_claim_ready": not claim_blockers,
        "metric_claim_gate": {
            "passed": not claim_blockers,
            "blockers": claim_blockers,
            "scope": "full_truth_gene_scope",
        },
        "truth_provenance": truth_provenance,
        "prediction_csv": prediction_csv.as_posix(),
        "truth_csv": truth_csv.as_posix(),
    }
    return _write_metric_payload(command, out_dir, payload)


def _score_sdd(command: dict[str, Any], out_dir: Path) -> ScorerDispatchResult:
    truth_csv = _truth_path(command, "truth_csv")
    if truth_csv is None:
        return ScorerDispatchResult(
            status="missing_scorer_input",
            error="missing SDD scorer_inputs.truth_csv",
        )
    prediction_csv = _prediction_artifact_path(command, out_dir, "sdd_domain_labels")
    if not prediction_csv.exists():
        return ScorerDispatchResult(
            status="missing_prediction",
            error=f"missing {prediction_csv.as_posix()}",
        )
    multislice_payload = _score_sdd_from_multislice_contract(
        command=command,
        out_dir=out_dir,
        truth_csv=truth_csv,
        prediction_csv=prediction_csv,
    )
    if multislice_payload is not None:
        return _write_metric_payload(command, out_dir, multislice_payload)
    pred = pd.read_csv(prediction_csv)
    truth = pd.read_csv(truth_csv)
    for frame_path, frame, column in [
        (prediction_csv, pred, "spot_id"),
        (prediction_csv, pred, "domain"),
        (truth_csv, truth, "spot_id"),
        (truth_csv, truth, "ground_truth"),
    ]:
        if column not in frame.columns:
            return ScorerDispatchResult(
                status="invalid_input",
                error=f"{frame_path} missing required column: {column}",
            )
    merged = pred[["spot_id", "domain"]].merge(
        truth[["spot_id", "ground_truth"]],
        on="spot_id",
        how="inner",
        validate="one_to_one",
    )
    if merged.empty:
        return ScorerDispatchResult(
            status="invalid_input",
            error="SDD prediction and truth had no overlapping spot_id values",
        )
    scope_blockers: list[str] = []
    if len(merged) != len(truth):
        scope_blockers.append("sdd_truth_scope_incomplete")
    if len(merged) != len(pred):
        scope_blockers.append("sdd_prediction_truth_join_incomplete")
    unsupported_targets = _unsupported_metric_targets(command)
    unsupported_blockers = _unsupported_metric_target_blockers(command)
    claim_blockers = [*scope_blockers, *unsupported_blockers]
    payload = {
        "schema_version": "agent_runtime_sdd_metrics.v1",
        "scorer_id": "sdd_domain_label_scorer",
        "function": "spatial_domain_detection",
        "leaderboard_id": str(command.get("leaderboard_id") or ""),
        "dataset_id": str(command.get("leaderboard_id") or ""),
        "tool": str(command.get("tool_id") or ""),
        "runtime_tool_id": str(command.get("runtime_tool_id") or command.get("tool_id") or ""),
        "ARI": float(adjusted_rand_score(merged["ground_truth"].astype(str), merged["domain"].astype(str))),
        "NMI": float(normalized_mutual_info_score(merged["ground_truth"].astype(str), merged["domain"].astype(str))),
        "PAS": None,
        "CHAOS": None,
        "PAS_status": "missing_coordinates",
        "CHAOS_status": "missing_coordinates",
        "PAS_definition": "",
        "CHAOS_definition": "",
        "n_joined_spots": int(len(merged)),
        "prediction_row_count": int(len(pred)),
        "truth_row_count": int(len(truth)),
        "benchmark_claim_ready": not claim_blockers,
        "metric_claim_gate": {
            "passed": not claim_blockers,
            "blockers": claim_blockers,
            "scope": "spot_id_matched_domain_labels",
            "unsupported_metric_targets_warning_only": unsupported_targets,
            "unsupported_metric_targets_blocking": unsupported_targets,
        },
        "prediction_csv": prediction_csv.as_posix(),
        "truth_csv": truth_csv.as_posix(),
        "warnings": [
            "PAS/CHAOS require spatial coordinates and are not computed by this CSV-only dispatch path."
        ],
    }
    payload["metrics"] = {
        "ARI": payload["ARI"],
        "NMI": payload["NMI"],
        "PAS": payload["PAS"],
        "CHAOS": payload["CHAOS"],
        "n_joined_spots": payload["n_joined_spots"],
    }
    return _write_metric_payload(command, out_dir, payload)


def _finite_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return float(sum(values) / len(values))


def _slice_chaos_from_multislice_subjob(
    *,
    subjob: dict[str, Any],
    candidate_dir: Path,
) -> float | None:
    h5ad_rel = str(subjob.get("h5ad_path") or "")
    result_csv_rel = str(subjob.get("result_domains_csv") or "")
    if not h5ad_rel or not result_csv_rel:
        return None

    h5ad_path = Path(h5ad_rel)
    if not h5ad_path.is_file():
        return None

    contract_rel = str(subjob.get("contract_path") or "")
    subjob_dir = candidate_dir
    if contract_rel:
        contract_path = Path(contract_rel)
        if contract_path.parent.exists():
            subjob_dir = contract_path.parent
    csv_path = subjob_dir / result_csv_rel
    if not csv_path.exists():
        return None

    try:
        import anndata as ad
        import numpy as np
    except Exception:
        return None

    try:
        adata = ad.read_h5ad(h5ad_path)
    except Exception:
        return None
    try:
        if "spatial" not in adata.obsm:
            return None
        pred = pd.read_csv(csv_path)
        if "spot_id" not in pred.columns or "domain" not in pred.columns:
            return None
        spatial = np.asarray(adata.obsm["spatial"], dtype=float)
        merged = pred[["spot_id", "domain"]].merge(
            pd.DataFrame(
                {
                    "spot_id": adata.obs_names.astype(str),
                    "x": spatial[:, 0],
                    "y": spatial[:, 1],
                }
            ),
            on="spot_id",
            how="inner",
            validate="one_to_one",
        )
        if merged.empty:
            return None
        coords = merged[["x", "y"]].to_numpy()
        labels = merged["domain"]
        chaos, _, _ = _chaos_score(coords, labels)
        return chaos
    except Exception:
        return None
    finally:
        try:
            adata.file.close()
        except Exception:
            pass


def _score_sdd_from_multislice_contract(
    *,
    command: dict[str, Any],
    out_dir: Path,
    truth_csv: Path,
    prediction_csv: Path,
) -> dict[str, Any] | None:
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    if not contract_path.exists():
        return None
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    if contract.get("evidence_type") != "agent_sdd_multislice_adapter":
        return None
    subjobs = []
    for subjob in contract.get("subjobs") or []:
        if subjob.get("status") != "passed":
            continue
        metrics = subjob.get("metrics") or {}
        ari = _finite_float(metrics.get("ari") if "ari" in metrics else metrics.get("ARI"))
        nmi = _finite_float(metrics.get("nmi") if "nmi" in metrics else metrics.get("NMI"))
        pas = _finite_float(metrics.get("pas") if "pas" in metrics else metrics.get("PAS"))
        item: dict[str, Any] = {
            "subjob_id": str(subjob.get("subjob_id") or ""),
            "sample_id": str(subjob.get("sample_id") or ""),
            "slice_id": str(subjob.get("slice_id") or ""),
        }
        if ari is not None:
            item["ARI"] = ari
        if nmi is not None:
            item["NMI"] = nmi
        if pas is not None:
            item["PAS"] = pas
        if any(key in item for key in ("ARI", "NMI", "PAS")):
            subjobs.append(item)
    if not subjobs:
        return None

    ari_values = [float(item["ARI"]) for item in subjobs if "ARI" in item]
    nmi_values = [float(item["NMI"]) for item in subjobs if "NMI" in item]
    pas_values = [float(item["PAS"]) for item in subjobs if "PAS" in item]
    ari = _mean(ari_values)
    nmi = _mean(nmi_values)
    pas = _mean(pas_values)
    chaos_values: list[float] = []
    for subjob in contract.get("subjobs") or []:
        if str(subjob.get("status") or "") != "passed":
            continue
        chaos = _slice_chaos_from_multislice_subjob(
            subjob=subjob,
            candidate_dir=out_dir,
        )
        if chaos is not None:
            chaos_values.append(float(chaos))
    chaos = _mean(chaos_values)
    expected = int(contract.get("subjob_count") or 0)
    scope_blockers: list[str] = []
    if expected <= 0:
        scope_blockers.append("sdd_multislice_subjob_count_missing")
    elif len(subjobs) != expected:
        scope_blockers.append("sdd_multislice_subjob_scope_incomplete")
    if ari is None:
        scope_blockers.append("sdd_multislice_missing_ari")
    if nmi is None:
        scope_blockers.append("sdd_multislice_missing_nmi")
    if any(str(target.get("name") or "") == "PAS" for target in command.get("metric_targets") or []) and pas is None:
        scope_blockers.append("sdd_multislice_missing_pas")
    if any(str(target.get("name") or "") == "CHAOS" for target in command.get("metric_targets") or []) and chaos is None:
        scope_blockers.append("sdd_multislice_missing_chaos")
    unsupported_targets = _unsupported_metric_targets(command)
    unsupported_blockers = _unsupported_metric_target_blockers(command)
    claim_blockers = [*scope_blockers, *unsupported_blockers]
    payload = {
        "schema_version": "agent_runtime_sdd_metrics.v1",
        "scorer_id": "sdd_multislice_contract_metric_scorer",
        "function": "spatial_domain_detection",
        "leaderboard_id": str(command.get("leaderboard_id") or ""),
        "dataset_id": str(command.get("leaderboard_id") or ""),
        "tool": str(command.get("tool_id") or ""),
        "runtime_tool_id": str(command.get("runtime_tool_id") or command.get("tool_id") or ""),
        "ARI": ari,
        "NMI": nmi,
        "PAS": pas,
        "CHAOS": chaos,
        "ARI_aggregation": "mean_per_passed_subjob",
        "NMI_aggregation": "mean_per_passed_subjob",
        "PAS_aggregation": "mean_per_passed_subjob",
        "CHAOS_aggregation": "mean_per_passed_subjob" if chaos is not None else None,
        "CHAOS_status": "computed_from_subjob_h5ad_spatial" if chaos is not None else "not_computed_by_current_sdd_dispatch",
        "CHAOS_definition": "Mean per-passed-subjob CHAOS computed from each subjob h5ad spatial coordinates and predicted domains." if chaos is not None else "",
        "n_scored_subjobs": int(len(subjobs)),
        "n_joined_spots": None,
        "benchmark_claim_ready": not claim_blockers,
        "metric_claim_gate": {
            "passed": not claim_blockers,
            "blockers": claim_blockers,
            "scope": "multislice_per_subjob_metric_aggregation",
            "unsupported_metric_targets_warning_only": unsupported_targets,
            "unsupported_metric_targets_blocking": unsupported_targets,
        },
        "prediction_csv": prediction_csv.as_posix(),
        "truth_csv": truth_csv.as_posix(),
        "contract_json": contract_path.as_posix(),
        "per_subjob_metrics": subjobs,
        "warnings": [
            "Multi-slice SDD metrics are aggregated from per-slice runner metrics to avoid invalid global relabeling across independent slices.",
            "CHAOS is computed only when each passed subjob exposes h5ad spatial coordinates and aligned domain CSV output.",
        ],
    }
    payload["metrics"] = {
        "ARI": payload["ARI"],
        "NMI": payload["NMI"],
        "PAS": payload["PAS"],
        "CHAOS": payload["CHAOS"],
        "n_scored_subjobs": payload["n_scored_subjobs"],
    }
    return payload


def _score_cell_type(command: dict[str, Any], out_dir: Path) -> ScorerDispatchResult:
    truth_csv = _truth_path(command, "truth_csv")
    if truth_csv is None:
        return ScorerDispatchResult(
            status="missing_scorer_input",
            error="missing Cell Type scorer_inputs.truth_csv",
        )
    prediction_csv = _prediction_artifact_path(
        command,
        out_dir,
        "cell_type_prediction_table",
    )
    if not prediction_csv.exists():
        return ScorerDispatchResult(
            status="missing_prediction",
            error=f"missing {prediction_csv.as_posix()}",
        )
    metrics = score_cell_type_predictions(
        prediction_csv=prediction_csv,
        truth_csv=truth_csv,
    )
    prediction_rows = int(len(pd.read_csv(prediction_csv)))
    truth_rows = int(len(pd.read_csv(truth_csv)))
    joined_rows = int(metrics["n_joined_cells"])
    scope_blockers: list[str] = []
    if joined_rows < truth_rows:
        scope_blockers.append("cell_type_truth_scope_incomplete")
    if joined_rows < prediction_rows:
        scope_blockers.append("cell_type_prediction_truth_join_incomplete")
    payload = {
        "schema_version": "agent_runtime_cell_type_metrics.v1",
        "scorer_id": "cell_type_accuracy_scorer",
        "function": "cell_type_annotation",
        "leaderboard_id": str(command.get("leaderboard_id") or ""),
        "tool": str(command.get("tool_id") or ""),
        "runtime_tool_id": str(command.get("runtime_tool_id") or command.get("tool_id") or ""),
        "accuracy": float(metrics["accuracy"]),
        "median_accuracy": float(metrics["median_accuracy"]),
        "median_accuracy_definition": str(metrics["median_accuracy_definition"]),
        "n_classes": int(metrics["n_classes"]),
        "macro_f1": float(metrics["macro_f1"]),
        "weighted_f1": float(metrics["weighted_f1"]),
        "n_joined_cells": int(metrics["n_joined_cells"]),
        "prediction_row_count": prediction_rows,
        "truth_row_count": truth_rows,
        "benchmark_claim_ready": not scope_blockers,
        "metric_claim_gate": {
            "passed": not scope_blockers,
            "blockers": scope_blockers,
            "scope": "cell_id_matched_cell_type_labels",
        },
        "prediction_csv": prediction_csv.as_posix(),
        "truth_csv": truth_csv.as_posix(),
    }
    return _write_metric_payload(command, out_dir, payload)


def _score_deconvolution(command: dict[str, Any], out_dir: Path) -> ScorerDispatchResult:
    truth_csv = _truth_path(command, "truth_csv")
    if truth_csv is None:
        return ScorerDispatchResult(
            status="missing_scorer_input",
            error="missing Deconvolution scorer_inputs.truth_csv",
        )
    row_alignment_csv = _truth_path(command, "row_alignment_csv")
    scorer_inputs = command.get("scorer_inputs") or {}
    prediction_csv = _prediction_artifact_path(
        command,
        out_dir,
        "deconvolution_composition_matrix",
    )
    if not prediction_csv.exists():
        return ScorerDispatchResult(
            status="missing_prediction",
            error=f"missing {prediction_csv.as_posix()}",
        )
    metrics = score_deconvolution_composition(
        prediction_csv=prediction_csv,
        truth_csv=truth_csv,
        row_alignment_csv=row_alignment_csv,
        prediction_row_id_column=str(
            scorer_inputs.get("prediction_row_id_column") or "rect_index"
        ),
        truth_row_id_column=str(
            scorer_inputs.get("truth_row_id_column") or "spatialdwls_spot_id"
        ),
    )
    alignment_mode = str(metrics.get("row_alignment_mode") or "")
    claim_blockers: list[str] = []
    if alignment_mode == "ordinal_loc_order_fallback":
        claim_blockers.append("deconvolution_ordinal_row_alignment_fallback")
    payload = {
        "schema_version": "agent_runtime_deconvolution_metrics.v1",
        "scorer_id": "deconvolution_composition_scorer",
        "function": "deconvolution",
        "leaderboard_id": str(command.get("leaderboard_id") or ""),
        "tool": str(command.get("tool_id") or ""),
        "runtime_tool_id": str(command.get("runtime_tool_id") or command.get("tool_id") or ""),
        "JSD": float(metrics["median_jsd"]),
        "RMSE": float(metrics["total_rmse"]),
        "n_spots": int(metrics["n_spots"]),
        "n_cell_types": int(metrics["n_cell_types"]),
        "benchmark_claim_ready": not claim_blockers,
        "metric_claim_gate": {
            "passed": not claim_blockers,
            "blockers": claim_blockers,
            "row_alignment_mode": alignment_mode,
        },
        "prediction_csv": prediction_csv.as_posix(),
        "truth_csv": truth_csv.as_posix(),
        "raw_metrics": metrics,
    }
    return _write_metric_payload(command, out_dir, payload)


def _score_cci(command: dict[str, Any], out_dir: Path) -> ScorerDispatchResult:
    truth_json = _truth_path(command, "truth_json")
    if truth_json is None:
        return ScorerDispatchResult(
            status="missing_scorer_input",
            error="missing CCI scorer_inputs.truth_json",
        )
    prediction_csv = _prediction_artifact_path(
        command,
        out_dir,
        "cci_pathway_prediction_table",
    )
    if not prediction_csv.exists():
        prediction_csv = _prediction_artifact_path(
            command,
            out_dir,
            "cci_interaction_table",
        )
    if not prediction_csv.exists():
        return ScorerDispatchResult(
            status="missing_prediction",
            error=f"missing {prediction_csv.as_posix()}",
        )
    try:
        metrics = score_pathway_f1(
            prediction_csv=prediction_csv,
            pathway_truth_json=truth_json,
        )
    except ValueError as exc:
        message = str(exc)
        if (
            "prediction CSV needs a pathway_id or pathway description/name column"
            in message
            or "prediction CSV needs a binary prediction column or score column"
            in message
        ):
            return ScorerDispatchResult(
                status="unsupported_prediction_schema",
                error=(
                    "CCI scorer requires pathway-level predictions; "
                    f"{message}"
                ),
            )
        raise
    payload = {
        "schema_version": "agent_runtime_cci_metrics.v1",
        "scorer_id": "cci_pathway_f1_scorer",
        "function": "cell_communication",
        "leaderboard_id": str(command.get("leaderboard_id") or ""),
        "tool": str(command.get("tool_id") or ""),
        "runtime_tool_id": str(command.get("runtime_tool_id") or command.get("tool_id") or ""),
        "f1": float(metrics["f1"]),
        "precision": float(metrics["precision"]),
        "recall": float(metrics["recall"]),
        "Avg_F1": None,
        "Avg_F1_status": "not_computed_paper_definition",
        "Avg_F1_definition": "",
        "Avg_F1_note": (
            "Global pathway F1 is reported as F1; paper Avg_F1 requires "
            "a verified averaging scope before claim."
        ),
        "benchmark_claim_ready": bool(metrics.get("benchmark_claim_ready")),
        "metric_claim_gate": dict(metrics.get("claim_gate") or {}),
        "prediction_csv": prediction_csv.as_posix(),
        "truth_json": truth_json.as_posix(),
        "raw_metrics": metrics,
    }
    return _write_metric_payload(command, out_dir, payload)


def score_command_outputs(
    *,
    command: dict[str, Any],
    out_dir: str | Path,
) -> ScorerDispatchResult:
    """Score already-produced candidate outputs when scorer inputs are explicit.

    This dispatch layer does not run tool adapters. It only computes metrics from
    existing predictions plus explicit scorer inputs.
    """

    out = Path(out_dir)
    function = str(command.get("function") or "")
    if function == "spatial_variable_genes":
        return _score_svg(command, out)
    if function == "spatial_domain_detection":
        return _score_sdd(command, out)
    if function == "cell_type_annotation":
        return _score_cell_type(command, out)
    if function == "deconvolution":
        return _score_deconvolution(command, out)
    if function == "cell_communication":
        return _score_cci(command, out)
    return ScorerDispatchResult(
        status="unsupported_function",
        error=f"no post-run scorer registered for function {function!r}",
    )
