"""Artifact validator declarations for Agent runtime outputs.

These declarations describe how future execution artifacts should be checked.
They do not execute tools and do not score leaderboards.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class ArtifactValidatorSpec:
    name: str
    artifact_type: str
    required_columns: tuple[str, ...] = field(default_factory=tuple)
    required_keys: tuple[str, ...] = field(default_factory=tuple)
    description: str = ""
    executes_tools: bool = False

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("ArtifactValidatorSpec.name is required")
        if not self.artifact_type:
            raise ValueError("ArtifactValidatorSpec.artifact_type is required")

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["required_columns"] = list(self.required_columns)
        payload["required_keys"] = list(self.required_keys)
        return payload


@dataclass(frozen=True)
class ArtifactValidationResult:
    validator: str
    artifact_path: str
    artifact_type: str
    status: str
    missing_columns: tuple[str, ...] = field(default_factory=tuple)
    missing_keys: tuple[str, ...] = field(default_factory=tuple)
    value_issues: tuple[str, ...] = field(default_factory=tuple)
    row_count: int | None = None
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["missing_columns"] = list(self.missing_columns)
        payload["missing_keys"] = list(self.missing_keys)
        payload["value_issues"] = list(self.value_issues)
        return payload


VALIDATOR_REGISTRY: dict[str, ArtifactValidatorSpec] = {
    "sdd_domain_labels": ArtifactValidatorSpec(
        name="sdd_domain_labels",
        artifact_type="prediction",
        required_columns=("spot_id", "domain"),
        description="Per-spot spatial-domain labels produced by a candidate SDD tool.",
    ),
    "sdd_metric_table": ArtifactValidatorSpec(
        name="sdd_metric_table",
        artifact_type="metrics",
        required_keys=("metrics", "tool", "dataset_id"),
        description="SDD metric JSON containing ARI/NMI/PAS/CHAOS-style values.",
    ),
    "svg_ranked_gene_table": ArtifactValidatorSpec(
        name="svg_ranked_gene_table",
        artifact_type="prediction",
        required_columns=("gene", "rank", "score"),
        description="Ranked spatially variable gene table.",
    ),
    "svg_leaderboard_metrics": ArtifactValidatorSpec(
        name="svg_leaderboard_metrics",
        artifact_type="metrics",
        required_keys=("Kendall", "auPRC", "tool"),
        description="SVG metric JSON after joining predictions to paper targets.",
    ),
    "cell_type_prediction_table": ArtifactValidatorSpec(
        name="cell_type_prediction_table",
        artifact_type="prediction",
        required_columns=("cell_id", "predicted_celltype"),
        description="Cell or spot label predictions with stable IDs.",
    ),
    "cell_type_accuracy_metrics": ArtifactValidatorSpec(
        name="cell_type_accuracy_metrics",
        artifact_type="metrics",
        required_keys=("accuracy", "tool"),
        description="Cell-type annotation accuracy/F1 metric JSON.",
    ),
    "deconvolution_composition_matrix": ArtifactValidatorSpec(
        name="deconvolution_composition_matrix",
        artifact_type="prediction",
        required_columns=("spot_id", "cell_type", "proportion"),
        description="Long-form spot-level cell-type composition matrix.",
    ),
    "deconvolution_jsd_rmse_metrics": ArtifactValidatorSpec(
        name="deconvolution_jsd_rmse_metrics",
        artifact_type="metrics",
        required_keys=("JSD", "RMSE", "tool"),
        description="Deconvolution JSD/RMSE metric JSON against composition ground truth.",
    ),
    "cci_interaction_table": ArtifactValidatorSpec(
        name="cci_interaction_table",
        artifact_type="prediction",
        required_columns=("source", "target", "interaction"),
        description="CCI ligand-receptor or pathway interaction prediction table.",
    ),
    "cci_pathway_prediction_table": ArtifactValidatorSpec(
        name="cci_pathway_prediction_table",
        artifact_type="prediction",
        required_columns=("pathway_id", "predicted_positive"),
        description="Pathway-level CCI predictions ready for Benchmarking-CCI F1 scoring.",
    ),
    "cci_f1_precision_recall_metrics": ArtifactValidatorSpec(
        name="cci_f1_precision_recall_metrics",
        artifact_type="metrics",
        required_keys=("F1", "Precision", "Recall"),
        description="CCI F1/precision/recall metric JSON against paper truth.",
    ),
}


def validator_spec(name: str) -> ArtifactValidatorSpec:
    """Return a validator declaration by name."""

    try:
        return VALIDATOR_REGISTRY[name]
    except KeyError as exc:
        raise ValueError(f"unknown artifact validator: {name!r}") from exc


def _finite_number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _metric_value_issues(*, validator: str, payload: dict[str, Any]) -> tuple[str, ...]:
    key_source = payload
    if isinstance(payload.get("metrics"), dict):
        key_source = {**payload["metrics"], **payload}
    if validator == "cci_f1_precision_recall_metrics":
        key_source = _normalized_cci_metric_key_source(key_source)

    ranges = {
        "ARI": (-1.0, 1.0),
        "NMI": (0.0, 1.0),
        "PAS": (0.0, None),
        "CHAOS": (0.0, None),
        "bASW": (-1.0, 1.0),
        "iLISI": (0.0, None),
        "GC": (0.0, 1.0),
        "Kendall": (-1.0, 1.0),
        "auPRC": (0.0, 1.0),
        "accuracy": (0.0, 1.0),
        "median_accuracy": (0.0, 1.0),
        "JSD": (0.0, None),
        "RMSE": (0.0, None),
        "Avg_F1": (0.0, 1.0),
        "F1": (0.0, 1.0),
        "Precision": (0.0, 1.0),
        "Recall": (0.0, 1.0),
    }
    issues: list[str] = []
    for metric, (lower, upper) in ranges.items():
        if metric not in key_source:
            continue
        if (
            validator == "cci_f1_precision_recall_metrics"
            and metric == "Avg_F1"
            and key_source.get(metric) is None
            and key_source.get("Avg_F1_status") == "not_computed_paper_definition"
        ):
            continue
        if (
            validator == "sdd_metric_table"
            and metric == "CHAOS"
            and key_source.get(metric) is None
            and key_source.get("CHAOS_status") == "not_computed_by_current_sdd_dispatch"
        ):
            continue
        number = _finite_number(key_source.get(metric))
        if number is None:
            issues.append(f"metric_not_finite:{metric}")
            continue
        if number < lower or (upper is not None and number > upper):
            issues.append(f"metric_out_of_range:{metric}")
    return tuple(issues)


def _normalized_cci_metric_key_source(payload: dict[str, Any]) -> dict[str, Any]:
    key_source = dict(payload)
    aliases = {
        "F1": "f1",
        "Precision": "precision",
        "Recall": "recall",
    }
    for canonical, alias in aliases.items():
        if canonical not in key_source and alias in key_source:
            key_source[canonical] = key_source[alias]
    return key_source


def _deconvolution_value_issues(table: pd.DataFrame) -> tuple[str, ...]:
    issues: list[str] = []
    if {"spot_id", "cell_type", "proportion"} <= set(table.columns):
        proportions = pd.to_numeric(table["proportion"], errors="coerce")
        if proportions.isna().any():
            issues.append("proportion_not_finite")
        if ((proportions < 0) | (proportions > 1)).any():
            issues.append("proportion_out_of_range")
        sums = proportions.groupby(table["spot_id"]).sum()
        if not sums.empty and (~sums.sub(1.0).abs().le(1e-3)).any():
            issues.append("spot_proportion_sum_not_one")
        return tuple(issues)

    if table.empty or len(table.columns) < 2:
        return ("missing_wide_composition_columns",)
    first_col = str(table.columns[0]).strip().lower()
    if not (
        first_col.startswith("unnamed")
        or first_col in {"spot", "spot_id", "cell_id", "barcode", "barcodes"}
    ):
        return ("missing_spot_identifier_column",)
    values = table.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
    if values.shape[1] == 0:
        issues.append("missing_cell_type_columns")
    if values.isna().any(axis=None):
        issues.append("proportion_not_finite")
    if ((values < 0) | (values > 1)).any(axis=None):
        issues.append("proportion_out_of_range")
    sums = values.sum(axis=1)
    if not sums.empty and (~sums.sub(1.0).abs().le(1e-3)).any():
        issues.append("spot_proportion_sum_not_one")
    return tuple(issues)


def _cci_value_issues(*, validator: str, table: pd.DataFrame) -> tuple[str, ...]:
    columns = set(table.columns)
    if validator == "cci_pathway_prediction_table":
        return ()
    if {"source", "target", "interaction"} <= columns:
        return ()
    if {"ligand", "receptor"} <= columns:
        return ()
    if {"pathway_id", "predicted_positive"} <= columns:
        return ()
    return ("missing_supported_cci_prediction_columns",)


def _csv_value_issues(*, validator: str, table: pd.DataFrame) -> tuple[str, ...]:
    issues: list[str] = []
    if validator == "deconvolution_composition_matrix":
        return _deconvolution_value_issues(table)
    if validator in {"cci_interaction_table", "cci_pathway_prediction_table"}:
        return _cci_value_issues(validator=validator, table=table)
    if validator == "svg_ranked_gene_table":
        ranks = pd.to_numeric(table["rank"], errors="coerce")
        if (
            ranks.isna().any()
            or (ranks <= 0).any()
            or (~ranks.eq(ranks.round())).any()
        ):
            issues.append("rank_not_positive_integer")
        if ranks.duplicated().any():
            issues.append("rank_not_unique")
        scores = pd.to_numeric(table["score"], errors="coerce")
        if scores.isna().all():
            issues.append("score_all_nan")
    return tuple(issues)


def validate_artifact_file(
    *,
    validator: str,
    artifact_path: str | Path,
) -> ArtifactValidationResult:
    """Validate one already-produced artifact file without executing tools."""

    spec = validator_spec(validator)
    path = Path(artifact_path)
    if not path.exists():
        return ArtifactValidationResult(
            validator=spec.name,
            artifact_path=path.as_posix(),
            artifact_type=spec.artifact_type,
            status="missing_file",
            missing_columns=spec.required_columns,
            missing_keys=spec.required_keys,
        )
    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        key_source = payload
        if isinstance(payload.get("metrics"), dict):
            key_source = {**payload["metrics"], **payload}
        if spec.name == "cci_f1_precision_recall_metrics":
            key_source = _normalized_cci_metric_key_source(key_source)
        missing_keys = tuple(
            key for key in spec.required_keys if key not in key_source
        )
        value_issues = _metric_value_issues(validator=spec.name, payload=payload)
        return ArtifactValidationResult(
            validator=spec.name,
            artifact_path=path.as_posix(),
            artifact_type=spec.artifact_type,
            status="passed" if not missing_keys and not value_issues else "failed",
            missing_keys=missing_keys,
            value_issues=value_issues,
        )

    table = pd.read_csv(path)
    missing_columns = (
        ()
        if spec.name in {"deconvolution_composition_matrix", "cci_interaction_table"}
        else tuple(column for column in spec.required_columns if column not in table.columns)
    )
    value_issues = (
        ()
        if missing_columns
        else _csv_value_issues(validator=spec.name, table=table)
    )
    return ArtifactValidationResult(
        validator=spec.name,
        artifact_path=path.as_posix(),
        artifact_type=spec.artifact_type,
        status="passed" if not missing_columns and not value_issues else "failed",
        missing_columns=missing_columns,
        value_issues=value_issues,
        row_count=int(len(table)),
    )


def validate_command_artifacts(
    *,
    artifact_paths_by_validator: dict[str, str | Path],
) -> dict[str, Any]:
    """Validate a set of already-produced artifacts by validator name."""

    if not artifact_paths_by_validator:
        return {
            "schema_version": "agent_runtime_artifact_validation.v1",
            "status": "failed",
            "results": [],
            "value_issues": ["no_artifacts_to_validate"],
            "executes_tools": False,
            "would_execute": False,
            "would_score": False,
        }

    results = [
        validate_artifact_file(validator=name, artifact_path=path)
        for name, path in sorted(artifact_paths_by_validator.items())
    ]
    return {
        "schema_version": "agent_runtime_artifact_validation.v1",
        "status": "passed"
        if all(result.status == "passed" for result in results)
        else "failed",
        "results": [result.to_dict() for result in results],
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }
