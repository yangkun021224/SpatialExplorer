"""Validated result contracts for Core5 non-SDD smoke outputs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


CONTRACT_SCHEMA_VERSION = "core5_result_contract.v1"


class Core5ResultContractError(ValueError):
    """Raised when a Core5 result cannot be normalized into the contract."""


@dataclass(frozen=True)
class Core5FunctionResult:
    function: str
    schema_version: str
    tool: str
    status: str
    result_json: str
    result_csv: str | None
    metrics: dict[str, Any]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Core5ResultContract:
    schema_version: str
    source_dir: str
    status: str
    results: list[Core5FunctionResult]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["results"] = [result.to_dict() for result in self.results]
        return payload

    def write_json(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return path


_FUNCTION_SPECS: dict[str, dict[str, Any]] = {
    "quality_control": {
        "path": Path("qc/qc_result.v1.json"),
        "schema": "qc_result.v1",
        "csv_required": False,
        "metric_fields": ["before", "after", "summary"],
    },
    "svg_detection": {
        "path": Path("svg/svg_result.v1.json"),
        "schema": "svg_result.v1",
        "csv_required": True,
        "metric_fields": ["n_genes_ranked", "top_genes"],
    },
    "pathway_enrichment": {
        "path": Path("pathway/pathway_result.v1.json"),
        "schema": "pathway_result.v1",
        "csv_required": True,
        "metric_fields": ["n_ranked_genes", "n_pathways", "top_pathways"],
    },
    "deconvolution": {
        "path": Path("deconvolution/deconvolution_result.v1.json"),
        "schema": "deconvolution_result.v1",
        "csv_required": True,
        "metric_fields": ["mode", "n_reference_items", "n_spots", "n_genes"],
    },
    "cell_communication": {
        "path": Path("cell_communication/cci_result.v1.json"),
        "schema": "cell_communication_result.v1",
        "csv_required": True,
        "metric_fields": ["n_genes", "n_candidate_interactions", "top_interactions"],
    },
}


def expected_core5_functions() -> list[str]:
    return list(_FUNCTION_SPECS)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise Core5ResultContractError(f"missing Core5 result JSON: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise Core5ResultContractError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise Core5ResultContractError(f"Core5 result JSON must be an object: {path}")
    return payload


def _compact_metric_value(value: Any) -> Any:
    if isinstance(value, list):
        return value[:20]
    if isinstance(value, dict):
        return value
    return value


def parse_core5_function_result(function: str, result_path: Path) -> Core5FunctionResult:
    if function not in _FUNCTION_SPECS:
        raise Core5ResultContractError(f"unsupported Core5 function: {function}")
    spec = _FUNCTION_SPECS[function]
    payload = _read_json(result_path)

    schema = payload.get("schema_version")
    expected_schema = spec["schema"]
    if schema != expected_schema:
        raise Core5ResultContractError(
            f"{function} schema_version must be {expected_schema!r}, got {schema!r}"
        )

    tool = payload.get("tool")
    if not isinstance(tool, str) or not tool:
        raise Core5ResultContractError(f"{function} result is missing a non-empty tool")

    result_csv = payload.get("output_csv")
    if spec["csv_required"]:
        if not isinstance(result_csv, str) or not result_csv:
            raise Core5ResultContractError(f"{function} result is missing required output_csv")
    elif result_csv is not None and not isinstance(result_csv, str):
        raise Core5ResultContractError(f"{function} output_csv must be a string when present")

    warnings = payload.get("warnings", [])
    if not isinstance(warnings, list) or not all(isinstance(item, str) for item in warnings):
        raise Core5ResultContractError(f"{function} warnings must be a list of strings")

    metrics = {
        field: _compact_metric_value(payload[field])
        for field in spec["metric_fields"]
        if field in payload
    }
    if not metrics:
        raise Core5ResultContractError(f"{function} result has no recognized metric evidence")

    return Core5FunctionResult(
        function=function,
        schema_version=expected_schema,
        tool=tool,
        status="passed",
        result_json=result_path.as_posix(),
        result_csv=result_csv,
        metrics=metrics,
        warnings=warnings,
    )


def build_core5_result_contract(source_dir: Path, *, functions: list[str] | None = None) -> Core5ResultContract:
    selected = functions or expected_core5_functions()
    results = []
    warnings: list[str] = []
    for function in selected:
        if function not in _FUNCTION_SPECS:
            raise Core5ResultContractError(f"unsupported Core5 function: {function}")
        result_path = source_dir / _FUNCTION_SPECS[function]["path"]
        result = parse_core5_function_result(function, result_path)
        results.append(result)
        warnings.extend(result.warnings)

    status = "passed" if len(results) == len(selected) else "partial"
    return Core5ResultContract(
        schema_version=CONTRACT_SCHEMA_VERSION,
        source_dir=source_dir.as_posix(),
        status=status,
        results=results,
        warnings=warnings,
    )
