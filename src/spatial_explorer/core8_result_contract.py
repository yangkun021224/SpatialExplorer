"""Validated result contracts for Core8 combined bridge smoke outputs."""

from __future__ import annotations

import json
import csv
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


CONTRACT_SCHEMA_VERSION = "core8_result_contract.v1"
SUMMARY_SCHEMA_VERSION = "core8_combined_bridge_smoke.v1"
SUMMARY_PATH = Path("core8_combined_bridge_summary.v1.json")


class Core8ResultContractError(ValueError):
    """Raised when a Core8 smoke output cannot be normalized into the contract."""


@dataclass(frozen=True)
class Core8FunctionResult:
    function: str
    schema_version: str
    tool: str
    status: str
    result_json: str | None
    result_csv: str | None
    metrics: dict[str, Any]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Core8ResultContract:
    schema_version: str
    source_dir: str
    status: str
    summary_json: str
    results: list[Core8FunctionResult]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["results"] = [result.to_dict() for result in self.results]
        return payload

    def write_json(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return path


_FUNCTION_ORDER = [
    "quality_control",
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "pathway_enrichment",
    "cell_communication",
    "gene_regulatory_network",
]

_FUNCTION_SPECS: dict[str, dict[str, Any]] = {
    "quality_control": {
        "path": Path("csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json"),
        "schema": "qc_doublet_result.v1",
        "csv_fields": ["output_csv"],
        "metric_fields": ["n_obs", "n_vars", "metrics"],
    },
    "spatial_variable_genes": {
        "path": Path("csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json"),
        "glob_paths": ["csv/svg_adapter_bridge/*/*_svg_result.v1.json"],
        "schema": "svg_result.v1",
        "csv_fields": ["output_csv"],
        "metric_fields": ["n_genes_ranked", "top_genes"],
    },
    "cell_type_annotation": {
        "path": Path("csv/cell_type_adapter_bridge/celltypist/celltypist_cell_type_result.v1.json"),
        "glob_paths": ["csv/cell_type_adapter_bridge/*/*_cell_type_result.v1.json"],
        "schema": "cell_type_annotation_result.v1",
        "csv_fields": ["output_csv"],
        "metric_fields": ["n_cells_predicted", "n_genes_used", "label_column"],
    },
    "deconvolution": {
        "path": Path("csv/deconvolution_adapter_bridge/tangram/deconvolution_result.v1.json"),
        "glob_paths": ["csv/deconvolution_adapter_bridge/*/deconvolution_result.v1.json"],
        "schema": "deconvolution_result.v1",
        "csv_fields": ["output_csv"],
        "metric_fields": ["mode", "n_reference_items", "n_spots", "n_genes"],
    },
    "pathway_enrichment": {
        "path": Path("csv/pathway_adapter_bridge/gseapy/pathway_dual_result.v1.json"),
        "glob_paths": [
            "csv/pathway_adapter_bridge/*/pathway_dual_result.v1.json",
            "csv/pathway_adapter_bridge/*/pathway_fgsea_result.v1.json",
            "csv/pathway_adapter_bridge/*/pathway_clusterprofiler_gsea_result.v1.json",
            "csv/pathway_adapter_bridge/*/pathway_decoupler_ora_result.v1.json",
            "csv/pathway_adapter_bridge/*/pathway_decoupler_activity_result.v1.json",
            "csv/pathway_adapter_bridge/*/pathway_aucell_result.v1.json",
            "csv/pathway_adapter_bridge/*/pathway_gsva_result.v1.json",
        ],
        "schema": [
            "pathway_dual_result.v1",
            "pathway_fgsea_result.v1",
            "pathway_clusterprofiler_gsea_result.v1",
            "pathway_decoupler_ora_result.v1",
            "pathway_decoupler_activity_result.v1",
            "pathway_aucell_result.v1",
            "pathway_gsva_result.v1",
        ],
        "csv_fields": ["prerank_csv", "ora_csv", "activity_csv", "auc_csv", "gsva_csv"],
        "metric_fields": [
            "n_ranked_genes",
            "top_n_for_ora",
            "n_prerank_pathways",
            "n_ora_pathways",
            "n_activity_pathways",
            "top20_overlap",
            "top_prerank_pathways",
            "top_ora_pathways",
            "top_activity_pathways",
        ],
    },
    "cell_communication": {
        "path": Path("csv/cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.json"),
        "glob_paths": ["csv/cell_communication_adapter_bridge/*/cci_result.v1.json"],
        "schema": "cell_communication_result.v1",
        "csv_fields": ["output_csv"],
        "metric_fields": ["n_genes", "n_candidate_interactions", "top_interactions"],
    },
    "gene_regulatory_network": {
        "path": Path("csv/grn_adapter_bridge/arboreto_grnboost2/grn_result.v1.json"),
        "glob_paths": ["csv/grn_adapter_bridge/*/grn_result.v1.json"],
        "schema": "grn_result.v1",
        "csv_fields": ["output_csv"],
        "metric_fields": ["n_obs", "n_genes_used", "n_tfs_used", "n_edges", "top_edges"],
    },
}

_FALLBACK_SPECS: dict[str, dict[str, Any]] = {
    "cell_type_annotation": {
        "path": Path("csv/cell_type_proxy_marker_summary.csv"),
        "schema": "cell_type_proxy_fallback.v1",
        "tool": "celltype_proxy_marker_summary",
        "warnings": [
            "Cell Type adapter JSON is absent; contract records marker-summary proxy fallback only."
        ],
    },
    "deconvolution": {
        "path": Path("csv/deconvolution_no_reference_summary.csv"),
        "schema": "deconvolution_no_reference_fallback.v1",
        "tool": "no_reference_fallback",
        "warnings": [
            "Deconvolution adapter JSON is absent; contract records no-reference fallback only."
        ],
    },
    "gene_regulatory_network": {
        "path": Path("csv/grn_coexpression_proxy_edges.csv"),
        "schema": "grn_coexpression_proxy_fallback.v1",
        "tool": "coexpression_proxy_fallback",
        "warnings": [
            "GRN adapter JSON is absent; contract records coexpression proxy fallback only."
        ],
    },
    "cell_communication": {
        "path": Path("csv/inter_domain_spatial_contacts.csv"),
        "schema": "cci_spatial_contact_proxy_fallback.v1",
        "tool": "spatial_contact_proxy_fallback",
        "warnings": [
            "CCI adapter JSON is absent; contract records spatial-contact proxy fallback only."
        ],
    },
}

_SDD_DOMAIN_PRIORITY = [
    "graphst_domains",
    "banksy_domains",
    "stagate_domains",
    "bayesspace_domains",
    "stlearn_domains",
]


def expected_core8_functions() -> list[str]:
    return list(_FUNCTION_ORDER)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise Core8ResultContractError(f"missing Core8 result JSON: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise Core8ResultContractError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise Core8ResultContractError(f"Core8 result JSON must be an object: {path}")
    return payload


def _read_csv_preview(path: Path, *, max_rows: int = 20) -> tuple[list[str], list[dict[str, Any]], int]:
    if not path.exists():
        raise Core8ResultContractError(f"missing Core8 fallback CSV: {path}")
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames or [])
        rows: list[dict[str, Any]] = []
        row_count = 0
        for row in reader:
            row_count += 1
            if len(rows) < max_rows:
                rows.append(dict(row))
    if not columns:
        raise Core8ResultContractError(f"fallback CSV has no header: {path}")
    return columns, rows, row_count


def _compact_metric_value(value: Any) -> Any:
    if isinstance(value, list):
        return value[:20]
    if isinstance(value, dict):
        return value
    return value


def _read_summary(source_dir: Path) -> tuple[Path, dict[str, Any]]:
    summary_path = source_dir / SUMMARY_PATH
    summary = _read_json(summary_path)
    schema = summary.get("schema_version")
    if schema != SUMMARY_SCHEMA_VERSION:
        raise Core8ResultContractError(
            f"summary schema_version must be {SUMMARY_SCHEMA_VERSION!r}, got {schema!r}"
        )
    return summary_path, summary


def _step_statuses(summary: dict[str, Any]) -> dict[str, str]:
    steps = summary.get("steps")
    if not isinstance(steps, list):
        raise Core8ResultContractError("summary steps must be a list")
    statuses: dict[str, str] = {}
    for item in steps:
        if not isinstance(item, dict):
            raise Core8ResultContractError("summary steps must contain objects")
        step = item.get("step")
        status = item.get("status")
        if isinstance(step, str) and isinstance(status, str):
            statuses[step] = status
    return statuses


def _first_string(payload: dict[str, Any], fields: list[str]) -> str | None:
    for field in fields:
        value = payload.get(field)
        if isinstance(value, str) and value:
            return value
    return None


def _parse_json_backed_result(
    function: str,
    result_path: Path,
    *,
    expected_status: str,
) -> Core8FunctionResult:
    spec = _FUNCTION_SPECS[function]
    payload = _read_json(result_path)

    schema = payload.get("schema_version")
    expected_schema = spec["schema"]
    expected_schemas = expected_schema if isinstance(expected_schema, list) else [expected_schema]
    if schema not in expected_schemas:
        raise Core8ResultContractError(
            f"{function} schema_version must be one of {expected_schemas!r}, got {schema!r}"
        )

    tool = payload.get("tool")
    if not isinstance(tool, str) or not tool:
        raise Core8ResultContractError(f"{function} result is missing a non-empty tool")

    warnings = payload.get("warnings", [])
    if not isinstance(warnings, list) or not all(isinstance(item, str) for item in warnings):
        raise Core8ResultContractError(f"{function} warnings must be a list of strings")

    metrics = {
        field: _compact_metric_value(payload[field])
        for field in spec["metric_fields"]
        if field in payload
    }
    if not metrics:
        raise Core8ResultContractError(f"{function} result has no recognized metric evidence")

    result_csv = _first_string(payload, spec["csv_fields"])
    if result_csv is None:
        raise Core8ResultContractError(f"{function} result is missing a result CSV path")

    return Core8FunctionResult(
        function=function,
        schema_version=str(schema),
        tool=tool,
        status=expected_status,
        result_json=result_path.as_posix(),
        result_csv=result_csv,
        metrics=metrics,
        warnings=warnings,
    )


def _parse_csv_fallback_result(
    function: str,
    fallback_path: Path,
    *,
    expected_status: str,
) -> Core8FunctionResult:
    spec = _FALLBACK_SPECS[function]
    columns, rows, row_count = _read_csv_preview(fallback_path)
    if row_count == 0:
        raise Core8ResultContractError(f"{function} fallback CSV is empty: {fallback_path}")

    metrics: dict[str, Any] = {
        "fallback": True,
        "n_rows": int(row_count),
        "columns": columns,
        "sample_rows": rows,
    }
    first_row = rows[0] if rows else {}
    for field in ("status", "reason", "n_spots", "n_genes", "method"):
        if field in first_row:
            metrics[field] = first_row[field]

    return Core8FunctionResult(
        function=function,
        schema_version=str(spec["schema"]),
        tool=str(first_row.get("method") or spec["tool"]),
        status=expected_status,
        result_json=None,
        result_csv=fallback_path.as_posix(),
        metrics=metrics,
        warnings=list(spec["warnings"]),
    )


def _parse_sdd_result(summary: dict[str, Any], *, expected_status: str) -> Core8FunctionResult:
    obs_columns = summary.get("obs_columns", [])
    if not isinstance(obs_columns, list) or not all(isinstance(item, str) for item in obs_columns):
        raise Core8ResultContractError("summary obs_columns must be a list of strings")

    domain_columns = [column for column in obs_columns if column.endswith("_domains")]
    tool = next((column for column in _SDD_DOMAIN_PRIORITY if column in domain_columns), None)
    if tool is None and domain_columns:
        tool = domain_columns[0]
    if tool is None:
        raise Core8ResultContractError("spatial_domain_detection has no domain column evidence")

    return Core8FunctionResult(
        function="spatial_domain_detection",
        schema_version=SUMMARY_SCHEMA_VERSION,
        tool=tool,
        status=expected_status,
        result_json=None,
        result_csv=None,
        metrics={
            "domain_columns": domain_columns,
            "selected_domain_column": tool,
            "subset_shape": summary.get("subset_shape"),
        },
        warnings=[],
    )


def _candidate_result_paths(source_dir: Path, spec: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    primary_path = source_dir / spec["path"]
    paths.append(primary_path)

    for pattern in spec.get("glob_paths", []):
        for path in sorted(source_dir.glob(str(pattern))):
            if path not in paths:
                paths.append(path)
    # an ensemble run also leaves each member's result in the bridge; the combined one is the step's answer
    return sorted(paths, key=lambda path: path.parent.name != "ensemble")


def build_core8_result_contract(source_dir: Path) -> Core8ResultContract:
    summary_path, summary = _read_summary(source_dir)
    step_status = _step_statuses(summary)

    results: list[Core8FunctionResult] = []
    warnings: list[str] = []
    for function in _FUNCTION_ORDER:
        status = step_status.get(function)
        if status is None:
            raise Core8ResultContractError(f"summary is missing Core8 step: {function}")
        if function == "spatial_domain_detection":
            result = _parse_sdd_result(summary, expected_status=status)
        else:
            spec = _FUNCTION_SPECS[function]
            result_paths = _candidate_result_paths(source_dir, spec)
            result_path = next((path for path in result_paths if path.exists()), result_paths[0])
            if result_path.exists():
                result = _parse_json_backed_result(
                    function,
                    result_path,
                    expected_status=status,
                )
            elif function in _FALLBACK_SPECS:
                fallback_path = source_dir / _FALLBACK_SPECS[function]["path"]
                result = _parse_csv_fallback_result(
                    function,
                    fallback_path,
                    expected_status=status,
                )
            else:
                result = _parse_json_backed_result(
                    function,
                    result_path,
                    expected_status=status,
                )
        results.append(result)
        warnings.extend(result.warnings)

    contract_status = summary.get("status")
    if not isinstance(contract_status, str) or not contract_status:
        contract_status = "passed" if all(result.status == "passed" for result in results) else "partial"

    return Core8ResultContract(
        schema_version=CONTRACT_SCHEMA_VERSION,
        source_dir=source_dir.as_posix(),
        status=contract_status,
        summary_json=summary_path.as_posix(),
        results=results,
        warnings=warnings,
    )
