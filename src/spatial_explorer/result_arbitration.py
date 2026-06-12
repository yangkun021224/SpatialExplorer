"""Result arbitration for completed SpatialExplorer runs.

The arbiter is intentionally post-hoc: it reads completed run artifacts and
selects a primary result without changing tool execution behavior.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "result_arbitration_report.v1"
CORE8_SCHEMA_VERSION = "core8_result_arbitration_report.v1"
SDD_TASK = "spatial_domain_detection"
EVIDENCE_LABELS = ("benchmark", "bounded_benchmark", "bridge_smoke", "proxy", "blocked")


def arbitrate_result_json(path: str | Path) -> dict[str, Any]:
    """Load a completed ``result.json`` and arbitrate its SDD candidates."""

    result_path = Path(path)
    data = json.loads(result_path.read_text(encoding="utf-8"))
    return arbitrate_sdd_results(data, source_result_path=str(result_path))


def arbitrate_sdd_results(
    result_json: dict[str, Any],
    *,
    source_result_path: str | None = None,
) -> dict[str, Any]:
    """Build a ``result_arbitration_report.v1`` for spatial-domain results.

    Ground truth metrics are used only when they are already present in the
    completed run artifact. For unknown datasets without GT metrics, the
    arbiter falls back to non-GT execution evidence such as persistence and
    PAS-like spatial smoothness.
    """

    metadata = _as_dict(result_json.get("metadata"))
    accuracy = _as_dict(result_json.get("accuracy"))
    run_report = _as_dict(result_json.get("report"))
    raw_results = [_as_dict(item) for item in accuracy.get("results", []) if isinstance(item, dict)]
    persisted_columns = _persisted_columns(run_report)
    audit_warnings = _audit_warnings(run_report)
    gt_col = accuracy.get("ground_truth_col")
    ground_truth_available = bool(gt_col) and any(
        _is_number(item.get("ari")) or _is_number(item.get("nmi")) for item in raw_results
    )

    candidates: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for raw in raw_results:
        candidate = _candidate_from_raw(raw, persisted_columns)
        if candidate["persisted"] is False:
            candidate["status"] = "rejected"
            candidate["rejection_reason"] = "candidate_column_not_persisted"
            rejected.append(candidate)
            continue
        candidates.append(candidate)

    strategy = "ground_truth_metrics" if ground_truth_available else "non_gt_evidence"
    ranked = sorted(
        candidates,
        key=lambda item: _sort_key(item, ground_truth_available=ground_truth_available),
        reverse=True,
    )

    primary: dict[str, Any] | None = None
    secondary: list[dict[str, Any]] = []
    for idx, candidate in enumerate(ranked, start=1):
        candidate["rank"] = idx
        candidate["arbitration_score"] = _arbitration_score(
            candidate,
            ground_truth_available=ground_truth_available,
        )
        candidate["evidence_label"] = (
            "bounded_benchmark" if ground_truth_available else "bridge_smoke"
        )
        if idx == 1:
            candidate["status"] = "primary"
            primary = candidate
        else:
            candidate["status"] = "secondary"
            secondary.append(candidate)

    for item in rejected:
        item["rank"] = None
        item["arbitration_score"] = _arbitration_score(
            item,
            ground_truth_available=ground_truth_available,
        )
        item["evidence_label"] = "blocked"

    warnings = list(audit_warnings)
    if not raw_results:
        warnings.append("no_accuracy_results_found")
    if primary is None:
        warnings.append("no_persisted_candidate_selected")

    dataset_id = metadata.get("dataset") or metadata.get("dataset_id") or "unknown_dataset"
    output_dir = metadata.get("output_dir")
    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "dataset_id": dataset_id,
        "task": SDD_TASK,
        "source_result_path": source_result_path,
        "output_dir": output_dir,
        "ground_truth_available": ground_truth_available,
        "ground_truth_col": gt_col,
        "selected_primary": primary,
        "secondary_results": secondary,
        "rejected_results": rejected,
        "candidates": ranked + rejected,
        "decision_basis": {
            "strategy": strategy,
            "metric_priority": ["ari", "nmi", "pas"] if ground_truth_available else ["persisted", "pas", "n_domains"],
            "evidence_labels": list(EVIDENCE_LABELS),
            "notes": _decision_notes(ground_truth_available),
        },
        "warnings": warnings,
    }
    return report


def arbitrate_core8_result_contract(path: str | Path) -> dict[str, Any]:
    """Arbitrate a completed ``core8_result_contract.v1`` artifact.

    This arbiter is deliberately conservative. It selects one current evidence
    object per Core8 function only when the contract result passed and contains
    enough result evidence. Because the retained Core8 artifact is a bounded
    bridge smoke, selected results are marked ``primary_limited`` rather than
    benchmark winners.
    """

    contract_path = Path(path)
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    if not isinstance(contract, dict):
        raise ValueError(f"Core8 result contract must be an object: {contract_path}")
    schema = contract.get("schema_version")
    if schema != "core8_result_contract.v1":
        raise ValueError(f"expected core8_result_contract.v1, got {schema!r}")

    selected: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    results = contract.get("results") or []
    if not isinstance(results, list):
        raise ValueError("Core8 result contract results must be a list")

    for result in results:
        if not isinstance(result, dict):
            continue
        item = _core8_arbitration_item(result)
        if item["arbitration_status"] == "primary_limited":
            selected.append(item)
        else:
            blocked.append(item)

    warnings = [str(item) for item in contract.get("warnings") or []]
    if blocked:
        warnings.append("one_or_more_core8_functions_blocked_by_contract_arbitration")
    evidence_label_counts = _evidence_label_counts(selected + blocked)

    return {
        "schema_version": CORE8_SCHEMA_VERSION,
        "contract_path": contract_path.as_posix(),
        "contract_status": contract.get("status"),
        "source_dir": contract.get("source_dir"),
        "selected_count": len(selected),
        "blocked_count": len(blocked),
        "evidence_label_counts": evidence_label_counts,
        "selected_results": selected,
        "blocked_results": blocked,
        "decision_basis": {
            "strategy": "contract_evidence_completeness",
            "metric_priority": ["status", "metrics_present", "result_artifact_present"],
            "evidence_labels": list(EVIDENCE_LABELS),
            "notes": [
                "Core8 arbitration reads completed contract artifacts only; it does not rerun tools.",
                "Selected results are primary_limited because current Core8 evidence is a bounded bridge smoke, not full benchmark evidence.",
                "Each function result is explicitly labeled as benchmark, bounded_benchmark, bridge_smoke, proxy, or blocked.",
                "Function-specific benchmark ranking still requires validated per-function ground truth metrics.",
            ],
        },
        "warnings": warnings,
    }


def _core8_arbitration_item(result: dict[str, Any]) -> dict[str, Any]:
    function = str(result.get("function") or "")
    metrics = _as_dict(result.get("metrics"))
    reasons: list[str] = []
    if result.get("status") != "passed":
        reasons.append("status_not_passed")
    if not metrics:
        reasons.append("missing_metrics")

    result_json = result.get("result_json")
    result_csv = result.get("result_csv")
    if function == SDD_TASK:
        artifact_present = bool(result_json) or bool(metrics.get("domain_columns"))
    else:
        artifact_present = bool(result_json) and bool(result_csv)
    if not artifact_present:
        reasons.append("missing_result_artifact")

    status = "blocked" if reasons else "primary_limited"
    evidence_label = _core8_evidence_label(result, reasons)
    return {
        "function": function,
        "tool": result.get("tool"),
        "source_schema_version": result.get("schema_version"),
        "source_status": result.get("status"),
        "arbitration_status": status,
        "evidence_label": evidence_label,
        "evidence_complete": not reasons,
        "blocked_reasons": reasons,
        "metrics": metrics,
        "result_json": result_json,
        "result_csv": result_csv,
        "warnings": [str(item) for item in result.get("warnings") or []],
    }


def _core8_evidence_label(result: dict[str, Any], blocked_reasons: list[str]) -> str:
    if blocked_reasons:
        return "blocked"
    tool = str(result.get("tool") or "").lower()
    schema = str(result.get("schema_version") or "").lower()
    warnings = " ".join(str(item).lower() for item in result.get("warnings") or [])
    proxy_terms = (
        "proxy",
        "fallback",
        "no_reference",
        "not_benchmark_method_output",
        "spatial-contact",
    )
    if any(term in tool or term in schema or term in warnings for term in proxy_terms):
        return "proxy"
    return "bridge_smoke"


def _evidence_label_counts(items: list[dict[str, Any]]) -> dict[str, int]:
    counts = {label: 0 for label in EVIDENCE_LABELS}
    for item in items:
        label = item.get("evidence_label")
        if label in counts:
            counts[label] += 1
    return {label: count for label, count in counts.items() if count}


def _candidate_from_raw(raw: dict[str, Any], persisted_columns: set[str]) -> dict[str, Any]:
    column = raw.get("column")
    persisted = column in persisted_columns if persisted_columns else None
    return {
        "column": column,
        "source": raw.get("source"),
        "n_domains": raw.get("n_domains"),
        "metrics": {
            key: raw[key]
            for key in ("ari", "nmi", "pas", "chaos", "n_gt_evaluated", "pas_k", "pas_n_evaluated")
            if key in raw
        },
        "evidence": {
            "persisted": persisted,
            "pas_spatial_key": raw.get("pas_spatial_key") or raw.get("spatial_key"),
            "slice_col": raw.get("slice_col"),
            "n_slices": raw.get("n_slices"),
        },
        "persisted": persisted,
    }


def _persisted_columns(run_report: dict[str, Any]) -> set[str]:
    audit = _as_dict(run_report.get("column_persistence_audit"))
    columns: set[str] = set()
    for diff in audit.get("diffs", []) or []:
        if not isinstance(diff, dict):
            continue
        for column in diff.get("added", []) or []:
            if isinstance(column, str):
                columns.add(column)
    return columns


def _audit_warnings(run_report: dict[str, Any]) -> list[str]:
    audit = _as_dict(run_report.get("column_persistence_audit"))
    return [str(item) for item in audit.get("warnings", []) or []]


def _sort_key(candidate: dict[str, Any], *, ground_truth_available: bool) -> tuple[float, float, float, float]:
    metrics = _as_dict(candidate.get("metrics"))
    persisted_bonus = 1.0 if candidate.get("persisted") is not False else 0.0
    if ground_truth_available:
        return (
            _number_or_floor(metrics.get("ari")),
            _number_or_floor(metrics.get("nmi")),
            _inverse_metric(metrics.get("pas")),
            persisted_bonus,
        )
    return (
        persisted_bonus,
        _inverse_metric(metrics.get("pas")),
        _number_or_floor(candidate.get("n_domains")),
        _number_or_floor(metrics.get("n_gt_evaluated")),
    )


def _arbitration_score(candidate: dict[str, Any], *, ground_truth_available: bool) -> float:
    metrics = _as_dict(candidate.get("metrics"))
    ari = _number_or_zero(metrics.get("ari"))
    nmi = _number_or_zero(metrics.get("nmi"))
    pas_score = _pas_quality(metrics.get("pas"))
    persisted_bonus = 1.0 if candidate.get("persisted") is not False else 0.0
    if ground_truth_available:
        return round((0.55 * ari) + (0.35 * nmi) + (0.10 * pas_score), 6)
    return round((0.70 * persisted_bonus) + (0.30 * pas_score), 6)


def _decision_notes(ground_truth_available: bool) -> list[str]:
    if ground_truth_available:
        return [
            "GT metrics are read from completed result.json artifacts only.",
            "ARI is the primary ordering metric; NMI and lower PAS break ties.",
        ]
    return [
        "No GT metric is assumed for unknown datasets.",
        "Selection uses persisted output evidence and lower PAS-like spatial discontinuity when available.",
    ]


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _number_or_floor(value: Any) -> float:
    return float(value) if _is_number(value) else -1.0


def _number_or_zero(value: Any) -> float:
    return float(value) if _is_number(value) else 0.0


def _inverse_metric(value: Any) -> float:
    if not _is_number(value):
        return -1.0
    return -float(value)


def _pas_quality(value: Any) -> float:
    if not _is_number(value):
        return 0.0
    return max(0.0, min(1.0, 1.0 - float(value)))
