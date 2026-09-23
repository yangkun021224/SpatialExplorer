#!/usr/bin/env python3
"""Build bounded route/schema metric evidence for retained CellNEST artifacts."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from typing import Any


SCHEMA_VERSION = "cellnest_bounded_metric_evidence.v1"

DEFAULT_CONTRACT_JSON = Path(
    "outputs/overnight_agent_tool_integration_20260605/"
    "agent_function_cci_cellnest_bounded_20260606/agent_function_result_contract.v1.json"
)
DEFAULT_OUT_JSON = Path("data/derived/_audits/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json")
DEFAULT_OUT_MD = Path("docs/CELLNEST_BOUNDED_METRIC_EVIDENCE_20260606.md")

REQUIRED_CCI_COLUMNS = {
    "ligand",
    "receptor",
    "interaction_name",
    "pathway",
    "score",
    "from_cell",
    "to_cell",
    "method_output_level",
}


def build_cellnest_bounded_metric_evidence(
    *,
    contract_json: Path,
    agent_evidence: str | None = None,
) -> dict[str, Any]:
    """Build a bounded route/schema metric summary from one retained CellNEST run."""
    contract_json = Path(contract_json)
    contract = _read_json(contract_json)
    _validate_contract(contract, contract_json)

    result_json = _resolve_artifact_path(contract_json.parent, str(contract.get("result_json") or ""))
    result_csv = _resolve_artifact_path(contract_json.parent, str(contract.get("result_csv") or ""))
    cci_result = _read_json(result_json)
    rows, fieldnames = _read_csv_rows(result_csv)

    route_metrics = _build_route_metrics(contract, cci_result)
    schema_metrics = _build_schema_metrics(rows, fieldnames)
    score_summary = _numeric_summary(rows, "score")
    attention_summary = _numeric_summary(rows, "attention_score")

    contract_metrics = contract.get("metrics") if isinstance(contract.get("metrics"), dict) else {}
    warnings = [
        "CellNEST evidence is bounded route/schema evidence from retained artifacts only.",
        "This is not benchmark/leaderboard claim-ready and must not be reported as paper-aligned CCI performance.",
        "No generic p-value/q-value evidence is present in the retained CellNEST output.",
        "The retained run uses bounded preprocess plus one CellNEST run, not the full recommended multi-run CellNEST ensemble.",
    ]
    for warning in contract.get("warnings") or []:
        if isinstance(warning, str) and warning not in warnings:
            warnings.append(warning)

    return {
        "schema_version": SCHEMA_VERSION,
        "tool": "cellnest",
        "source_tool": "CellNEST",
        "function": "cell_communication",
        "evidence_level": "bounded_route_schema_metric_table",
        "benchmark_claim_ready": False,
        "leaderboard_claim_ready": False,
        "paper_aligned": False,
        "not_benchmark_method_output": True,
        "not_full_cellnest_ensemble": True,
        "metrics_claim": str(contract_metrics.get("metrics_claim") or "route_schema_evidence_only"),
        "agent_evidence": agent_evidence or contract_json.parent.as_posix(),
        "route_metrics": route_metrics,
        "schema_metrics": schema_metrics,
        "score_summary": score_summary,
        "attention_score_summary": attention_summary,
        "source_files": {
            "agent_function_contract_json": contract_json.as_posix(),
            "cell_communication_result_json": result_json.as_posix(),
            "cellnest_result_csv": result_csv.as_posix(),
        },
        "claim_boundary": (
            "CellNEST bounded route/schema metric evidence from retained artifacts only; "
            "not benchmark/leaderboard claim-ready."
        ),
        "warnings": warnings,
    }


def write_cellnest_bounded_metric_evidence(
    payload: dict[str, Any],
    *,
    out_json: Path,
    out_md: Path | None = DEFAULT_OUT_MD,
) -> tuple[Path, Path | None]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is None:
        return out_json, None

    lines = _render_markdown(payload)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_json, out_md


def _validate_contract(contract: dict[str, Any], path: Path) -> None:
    if contract.get("schema_version") != "agent_function_result_contract.v1":
        raise ValueError(f"not an agent_function_result_contract.v1 payload: {path}")
    if contract.get("status") != "passed":
        raise ValueError(f"CellNEST contract did not pass: {path}")
    if contract.get("function") != "cell_communication":
        raise ValueError(f"CellNEST evidence must be for cell_communication: {path}")
    if str(contract.get("tool") or "").lower() != "cellnest":
        raise ValueError(f"CellNEST evidence must use tool=cellnest: {path}")


def _resolve_artifact_path(base: Path, value: str) -> Path:
    if not value:
        raise ValueError("missing artifact path in CellNEST contract")
    path = Path(value)
    if not path.is_absolute():
        path = base / path
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def _build_route_metrics(contract: dict[str, Any], cci_result: dict[str, Any]) -> dict[str, Any]:
    contract_metrics = contract.get("metrics") if isinstance(contract.get("metrics"), dict) else {}
    route_metrics: dict[str, Any] = {
        "mode": cci_result.get("mode") or contract_metrics.get("mode"),
        "n_cells": _first_present_int(cci_result, contract_metrics, "n_cells"),
        "n_genes": _first_present_int(cci_result, contract_metrics, "n_genes"),
        "n_raw_edges": _optional_int(cci_result.get("n_raw_edges")),
        "n_candidate_interactions": _first_present_int(cci_result, contract_metrics, "n_candidate_interactions"),
        "num_epoch": _optional_int(cci_result.get("num_epoch")),
        "top_interactions_in_json": len(cci_result.get("top_interactions") or []),
    }
    for key in (
        "n_matching_lr_pairs_in_input",
        "hidden",
        "heads",
        "k",
        "threshold_gene_exp",
        "skip_normalize",
    ):
        if key in cci_result:
            route_metrics[key] = cci_result[key]
    subset_shape = contract.get("subset_shape")
    if isinstance(subset_shape, list) and len(subset_shape) == 2:
        route_metrics["subset_shape"] = subset_shape
    return route_metrics


def _build_schema_metrics(rows: list[dict[str, str]], fieldnames: list[str]) -> dict[str, Any]:
    field_set = set(fieldnames)
    unique_interactions = {
        row.get("interaction_name") or f"{row.get('ligand', '')}_{row.get('receptor', '')}"
        for row in rows
    }
    unique_cell_pairs = {
        (row.get("from_cell") or row.get("from_id") or "", row.get("to_cell") or row.get("to_id") or "")
        for row in rows
    }
    return {
        "n_result_rows": len(rows),
        "n_unique_interactions": len({value for value in unique_interactions if value}),
        "n_unique_cell_pairs": len({pair for pair in unique_cell_pairs if any(pair)}),
        "has_required_cell_communication_schema": REQUIRED_CCI_COLUMNS.issubset(field_set),
        "missing_required_columns": sorted(REQUIRED_CCI_COLUMNS - field_set),
        "has_score": "score" in field_set,
        "has_attention_score": "attention_score" in field_set,
        "has_pvalue": "pvalue" in field_set or "p_value" in field_set,
        "has_qvalue": "qvalue" in field_set or "q_value" in field_set,
        "method_output_levels": sorted({row.get("method_output_level", "") for row in rows if row.get("method_output_level")}),
    }


def _numeric_summary(rows: list[dict[str, str]], column: str) -> dict[str, float | int | None]:
    values: list[float] = []
    for row in rows:
        raw = row.get(column)
        if raw in (None, ""):
            continue
        try:
            values.append(float(raw))
        except ValueError:
            continue
    if not values:
        return {
            f"{column}_count": 0,
            f"{column}_min": None,
            f"{column}_max": None,
            f"{column}_mean": None,
        }
    return {
        f"{column}_count": len(values),
        f"{column}_min": min(values),
        f"{column}_max": max(values),
        f"{column}_mean": mean(values),
    }


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object: {path}")
    return payload


def _read_csv_rows(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return rows, list(reader.fieldnames or [])


def _first_present_int(primary: dict[str, Any], secondary: dict[str, Any], key: str) -> int | None:
    if key in primary:
        return _optional_int(primary.get(key))
    return _optional_int(secondary.get(key))


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)


def _fmt(value: Any) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def _render_markdown(payload: dict[str, Any]) -> list[str]:
    lines = [
        "# CellNEST Bounded Route/Schema Metric Evidence",
        "",
        "Updated: 2026-06-06",
        "",
        "## Scope",
        "",
        payload.get("claim_boundary", ""),
        "",
        "## Summary",
        "",
        f"- tool: `{payload['tool']}`",
        f"- evidence level: `{payload['evidence_level']}`",
        f"- metrics claim: `{payload['metrics_claim']}`",
        f"- benchmark claim-ready: `{str(payload['benchmark_claim_ready']).lower()}`",
        f"- leaderboard claim-ready: `{str(payload['leaderboard_claim_ready']).lower()}`",
        f"- paper aligned: `{str(payload.get('paper_aligned', False)).lower()}`",
        f"- not full CellNEST ensemble: `{str(payload.get('not_full_cellnest_ensemble', True)).lower()}`",
        "",
        "## Route Metrics",
        "",
        "| metric | value |",
        "|---|---:|",
    ]
    for key, value in payload["route_metrics"].items():
        lines.append(f"| {key} | `{_fmt(value)}` |")
    lines.extend(["", "## Schema Metrics", "", "| metric | value |", "|---|---:|"])
    for key, value in payload["schema_metrics"].items():
        lines.append(f"| {key} | `{_fmt(value)}` |")
    lines.extend(["", "## Score Summary", "", "| metric | value |", "|---|---:|"])
    for key, value in payload["score_summary"].items():
        lines.append(f"| {key} | `{_fmt(value)}` |")
    lines.extend(["", "## Files", ""])
    for label, path in payload["source_files"].items():
        lines.append(f"- {label}: `{path}`")
    lines.extend(["", "## Warnings", ""])
    lines.extend(f"- {warning}" for warning in payload["warnings"])
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract-json", type=Path, default=DEFAULT_CONTRACT_JSON)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    parser.add_argument("--agent-evidence", default=None)
    args = parser.parse_args()

    if not args.contract_json.exists():
        parser.error(f"CellNEST contract JSON does not exist: {args.contract_json}")
    payload = build_cellnest_bounded_metric_evidence(
        contract_json=args.contract_json,
        agent_evidence=args.agent_evidence,
    )
    json_path, md_path = write_cellnest_bounded_metric_evidence(
        payload,
        out_json=args.out_json,
        out_md=args.out_md,
    )
    print(
        "wrote {json_path} rows={rows} interactions={interactions} benchmark_claim_ready={benchmark} leaderboard_claim_ready={leaderboard}".format(
            json_path=json_path,
            rows=payload["schema_metrics"]["n_result_rows"],
            interactions=payload["schema_metrics"]["n_unique_interactions"],
            benchmark=payload["benchmark_claim_ready"],
            leaderboard=payload["leaderboard_claim_ready"],
        )
    )
    if md_path is not None:
        print(f"wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
