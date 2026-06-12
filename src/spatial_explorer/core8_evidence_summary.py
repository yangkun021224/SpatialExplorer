"""Report-ready summaries for Core8 result contracts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


SUMMARY_SCHEMA_VERSION = "core8_evidence_summary.v1"
CONTRACT_SCHEMA_VERSION = "core8_result_contract.v1"

_SCOPE_LABELS = {
    "quality_control": "bounded smoke; no doublet ground truth",
    "spatial_domain_detection": "domain-column evidence from combined smoke",
    "spatial_variable_genes": "bridge smoke; not full SVG benchmark",
    "cell_type_annotation": "bounded bridge smoke with reference labels",
    "deconvolution": "bridge smoke; GT composition metrics pending",
    "pathway_enrichment": "bridge smoke; recovery depends on gene set and ranking",
    "cell_communication": "LR coexpression evidence; not full Pathway_F1",
    "gene_regulatory_network": "interpretation contract; not leaderboard benchmark",
}

_METRIC_PRIORITY = {
    "quality_control": ["n_obs", "n_vars", "metrics"],
    "spatial_domain_detection": ["selected_domain_column", "domain_columns", "subset_shape"],
    "spatial_variable_genes": ["n_genes_ranked", "top_genes"],
    "cell_type_annotation": ["n_cells_predicted", "n_genes_used", "label_column"],
    "deconvolution": ["mode", "n_reference_items", "n_spots", "n_genes"],
    "pathway_enrichment": ["n_ranked_genes", "n_prerank_pathways", "n_ora_pathways", "top20_overlap"],
    "cell_communication": ["n_genes", "n_candidate_interactions", "top_interactions"],
    "gene_regulatory_network": ["n_obs", "n_genes_used", "n_tfs_used", "n_edges"],
}


class Core8EvidenceSummaryError(ValueError):
    """Raised when a Core8 evidence summary cannot be built."""


def _read_contract(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise Core8EvidenceSummaryError(f"missing Core8 result contract: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise Core8EvidenceSummaryError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise Core8EvidenceSummaryError(f"Core8 result contract must be an object: {path}")
    schema = payload.get("schema_version")
    if schema != CONTRACT_SCHEMA_VERSION:
        raise Core8EvidenceSummaryError(
            f"contract schema_version must be {CONTRACT_SCHEMA_VERSION!r}, got {schema!r}"
        )
    return payload


def _read_summary(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise Core8EvidenceSummaryError(f"missing Core8 evidence summary: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise Core8EvidenceSummaryError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise Core8EvidenceSummaryError(f"Core8 evidence summary must be an object: {path}")
    schema = payload.get("schema_version")
    if schema != SUMMARY_SCHEMA_VERSION:
        raise Core8EvidenceSummaryError(
            f"summary schema_version must be {SUMMARY_SCHEMA_VERSION!r}, got {schema!r}"
        )
    return payload


def _compact_metric(value: Any) -> Any:
    if isinstance(value, list):
        return value[:5]
    if isinstance(value, dict):
        compact: dict[str, Any] = {}
        for key, item in value.items():
            compact[key] = _compact_metric(item)
        return compact
    return value


def _key_metrics(function: str, metrics: dict[str, Any]) -> dict[str, Any]:
    priority = _METRIC_PRIORITY.get(function, [])
    selected = {
        key: _compact_metric(metrics[key])
        for key in priority
        if key in metrics
    }
    if selected:
        return selected
    return {key: _compact_metric(value) for key, value in list(metrics.items())[:5]}


def build_core8_evidence_summary(contract_path: Path, *, markdown: bool = False) -> dict[str, Any] | str:
    contract = _read_contract(contract_path)
    results = contract.get("results")
    if not isinstance(results, list):
        raise Core8EvidenceSummaryError("Core8 result contract results must be a list")

    function_rows: list[dict[str, Any]] = []
    for result in results:
        if not isinstance(result, dict):
            raise Core8EvidenceSummaryError("Core8 result contract results must contain objects")
        function = str(result.get("function") or "")
        tool = str(result.get("tool") or "")
        status = str(result.get("status") or "")
        metrics = result.get("metrics") or {}
        if not function or not tool or not status:
            raise Core8EvidenceSummaryError("each Core8 result needs function, tool, and status")
        if not isinstance(metrics, dict):
            raise Core8EvidenceSummaryError(f"{function} metrics must be an object")
        function_rows.append(
            {
                "function": function,
                "tool": tool,
                "status": status,
                "scope_label": _SCOPE_LABELS.get(function, "bounded evidence"),
                "key_metrics": _key_metrics(function, metrics),
                "result_json": result.get("result_json"),
                "result_csv": result.get("result_csv"),
            }
        )

    warnings = list(contract.get("warnings") or [])
    warnings.append(
        "Core8 evidence summary is generated from a bounded bridge smoke; it is not a full benchmark."
    )

    summary = {
        "schema_version": SUMMARY_SCHEMA_VERSION,
        "contract_path": contract_path.as_posix(),
        "contract_status": contract.get("status"),
        "source_dir": contract.get("source_dir"),
        "scope": "bounded_bridge_smoke",
        "result_count": len(function_rows),
        "functions": function_rows,
        "warnings": warnings,
    }
    if markdown:
        return render_core8_evidence_markdown(summary)
    return summary


def render_core8_evidence_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "## Core8 Evidence Summary",
        "",
        f"- schema: `{summary['schema_version']}`",
        f"- contract status: `{summary.get('contract_status')}`",
        f"- scope: `{summary.get('scope')}`",
        f"- functions: `{summary.get('result_count')}`",
        "",
        "| function | tool/evidence | status | scope label | key metrics |",
        "|---|---|---|---|---|",
    ]
    for row in summary.get("functions", []):
        metrics = json.dumps(row.get("key_metrics", {}), ensure_ascii=False, sort_keys=True)
        lines.append(
            "| {function} | {tool} | {status} | {scope_label} | `{metrics}` |".format(
                function=row.get("function", ""),
                tool=row.get("tool", ""),
                status=row.get("status", ""),
                scope_label=row.get("scope_label", ""),
                metrics=metrics,
            )
        )
    warnings = summary.get("warnings") or []
    if warnings:
        lines.extend(["", "Warnings:"])
        for warning in warnings:
            lines.append(f"- {warning}")
    return "\n".join(lines) + "\n"


def write_core8_evidence_summary(
    contract_path: Path,
    *,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> dict[str, Any]:
    summary = build_core8_evidence_summary(contract_path)
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_core8_evidence_markdown(summary), encoding="utf-8")
    return summary


def discover_core8_evidence_summary(
    output_dir: Path,
    *,
    write_missing: bool = False,
) -> dict[str, Any] | None:
    """Return a report-ready Core8 evidence summary from an output directory.

    Discovery is intentionally shallow: a run directory owns at most one
    Core8 bridge contract. Nested output directories can be summarized by
    calling this function on that nested directory directly.
    """

    output_dir = Path(output_dir)
    summary_path = output_dir / "core8_evidence_summary.v1.json"
    if summary_path.exists():
        return _read_summary(summary_path)

    contract_path = output_dir / "core8_result_contract.v1.json"
    if not contract_path.exists():
        return None

    if write_missing:
        return write_core8_evidence_summary(
            contract_path,
            out_json=summary_path,
            out_md=output_dir / "core8_evidence_summary.v1.md",
        )
    return build_core8_evidence_summary(contract_path)
