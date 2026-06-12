"""Build arbitration-ready records from completed candidate output folders."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.scorer_preflight import SUPPORTED_METRIC_OUTPUT_KEYS
from spatial_explorer.runtime_tool_ids import runtime_tool_id


NON_METRIC_KEYS = {
    "schema_version",
    "tool",
    "tool_id",
    "runtime_tool_id",
    "dataset_id",
    "function",
    "leaderboard_id",
    "warnings",
    "status",
    "executes_tools",
    "would_execute",
    "would_score",
}

SUPPORTED_METRIC_KEYS = frozenset(
    output_key
    for by_function in SUPPORTED_METRIC_OUTPUT_KEYS.values()
    for output_key in by_function.values()
)

METRIC_KEY_ALIASES = {
    "F1": "f1",
    "Precision": "precision",
    "Recall": "recall",
    "Accuracy": "accuracy",
}


def _read_json(path: Path) -> tuple[dict[str, Any] | None, bool]:
    if not path.exists():
        return None, False
    try:
        return json.loads(path.read_text(encoding="utf-8")), False
    except json.JSONDecodeError:
        return None, True


def _numeric_metrics(payload: dict[str, Any] | None) -> dict[str, float]:
    if not payload:
        return {}
    source = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else payload
    metrics: dict[str, float] = {}
    for key, value in source.items():
        metric_key = METRIC_KEY_ALIASES.get(str(key), str(key))
        if key in NON_METRIC_KEYS or metric_key not in SUPPORTED_METRIC_KEYS:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            metrics[metric_key] = number
    return metrics


def _contract_blocked_reasons(
    payload: dict[str, Any] | None,
    *,
    metric_payload: dict[str, Any] | None = None,
) -> list[str]:
    if not payload:
        return []
    metric_gate = _metric_claim_gate(metric_payload)
    if (
        metric_payload is not None
        and metric_payload.get("benchmark_claim_ready") is True
        and metric_gate.get("passed") is True
    ):
        return []
    metrics = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else {}
    warnings = [
        str(item)
        for item in [
            *(payload.get("warnings") or []),
            *(metrics.get("warnings") or []),
        ]
    ]
    metrics_claim = str(metrics.get("metrics_claim") or payload.get("metrics_claim") or "")
    mode = str(metrics.get("mode") or payload.get("mode") or "")
    text = " ".join([metrics_claim, mode, *warnings]).lower()
    reasons: list[str] = []
    if metrics_claim == "route_schema_evidence_only" or "route_schema_evidence_only" in text:
        reasons.append("route_schema_evidence_only_not_paper_claim")
    if (
        "not a cci leaderboard" in text
        or "not a cci leaderboard or paper-aligned" in text
        or "spatial_contact_proxy_fallback" in text
        or "paper-aligned f1" in text
        or "paper aligned f1" in text
    ):
        reasons.append("paper_scorer_unsupported_prediction_schema")
    return sorted(set(reasons))


def _metric_claim_gate(payload: dict[str, Any] | None) -> dict[str, Any]:
    if not payload:
        return {}
    raw = payload.get("raw_metrics")
    if isinstance(raw, dict) and isinstance(raw.get("claim_gate"), dict):
        return dict(raw["claim_gate"])
    if isinstance(payload.get("metric_claim_gate"), dict):
        return dict(payload["metric_claim_gate"])
    if isinstance(payload.get("claim_gate"), dict):
        return dict(payload["claim_gate"])
    return {}


def _benchmark_claim_ready(
    *,
    metric_payload: dict[str, Any] | None,
    contract_payload: dict[str, Any] | None,
) -> Any:
    if metric_payload is not None and "benchmark_claim_ready" in metric_payload:
        return metric_payload.get("benchmark_claim_ready")
    if contract_payload is not None and "benchmark_claim_ready" in contract_payload:
        return contract_payload.get("benchmark_claim_ready")
    metrics = (
        contract_payload.get("metrics")
        if contract_payload is not None and isinstance(contract_payload.get("metrics"), dict)
        else {}
    )
    if "benchmark_claim_ready" in metrics:
        return metrics.get("benchmark_claim_ready")
    return None


def build_scored_candidate_record(
    *,
    source_command_id: str,
    tool_id: str,
    rank: int,
    out_dir: str | Path,
    runtime_tool: str = "",
    metric_json_name: str = "metrics.json",
    contract_json_name: str = "agent_function_result_contract.v1.json",
    artifact_validation_json_name: str = "artifact_validation.v1.json",
) -> dict[str, Any]:
    """Read already-produced candidate files into a pure arbitration record.

    This helper never runs tools, validators, or scorers. Missing or failed
    files are represented as blocked reasons so batch post-processing can keep
    going and let arbitration report the exact exclusion reason.
    """

    out = Path(out_dir)
    metric_json = out / metric_json_name
    contract_json = out / contract_json_name
    artifact_validation_json = out / artifact_validation_json_name

    contract_payload, corrupt_contract = _read_json(contract_json)
    metric_payload, corrupt_metric = _read_json(metric_json)
    artifact_validation_payload, corrupt_validation = _read_json(artifact_validation_json)

    blocked_reasons: list[str] = []
    if contract_payload is None:
        blocked_reasons.append(
            "corrupt_contract_json" if corrupt_contract else "missing_contract_json"
        )
    if metric_payload is None:
        blocked_reasons.append(
            "corrupt_metric_json" if corrupt_metric else "missing_metric_json"
        )
    if artifact_validation_payload is None:
        blocked_reasons.append(
            "corrupt_artifact_validation_json"
            if corrupt_validation
            else "missing_artifact_validation_json"
        )
    blocked_reasons.extend(
        _contract_blocked_reasons(contract_payload, metric_payload=metric_payload)
    )

    contract_status = (
        str(contract_payload.get("status") or "").strip()
        if contract_payload
        else ""
    )
    if contract_payload is not None and contract_status != "passed":
        blocked_reasons.append(f"contract_not_passed:{contract_status or 'unknown'}")

    artifact_validation_status = (
        str(artifact_validation_payload.get("status") or "").strip()
        if artifact_validation_payload
        else ""
    )

    return {
        "source_command_id": source_command_id,
        "tool_id": tool_id,
        "runtime_tool_id": runtime_tool_id(tool_id, runtime_tool),
        "rank": int(rank),
        "validated": contract_status == "passed",
        "contract_status": contract_status,
        "artifact_validation_status": artifact_validation_status,
        "artifact_validation": artifact_validation_payload or {},
        "metrics": _numeric_metrics(metric_payload),
        "benchmark_claim_ready": _benchmark_claim_ready(
            metric_payload=metric_payload,
            contract_payload=contract_payload,
        ),
        "metric_claim_gate": _metric_claim_gate(metric_payload),
        "blocked_reasons": blocked_reasons,
        "metric_json": metric_json.as_posix(),
        "contract_json": contract_json.as_posix(),
        "artifact_validation_json": artifact_validation_json.as_posix(),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
    }
