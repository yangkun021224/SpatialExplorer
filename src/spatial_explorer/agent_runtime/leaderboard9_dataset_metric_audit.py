"""No-execution dataset/metric audit for the retained 9-leaderboard scope."""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import h5py
from openpyxl import load_workbook

from spatial_explorer.agent_runtime.leaderboard_scope import EXCLUDED_LEADERBOARD_REASONS


LEADERBOARD9_DATASET_METRIC_AUDIT_SCHEMA_VERSION = (
    "agent_runtime_leaderboard9_dataset_metric_audit.v1"
)

DEFAULT_EXCLUDED_LEADERBOARDS = dict(EXCLUDED_LEADERBOARD_REASONS)

PATH_LIKE_INPUT_NAMES = {
    "adata_path",
    "annotation_csv",
    "cell_type_csv",
    "expression_csv",
    "h5ad_path",
    "input_contract",
    "metadata_csv",
    "reference_h5ad",
    "spatial_h5ad",
    "truth_csv",
    "truth_json",
}

PATH_LIKE_SUFFIXES = {
    ".csv",
    ".h5",
    ".h5ad",
    ".json",
    ".mtx",
    ".parquet",
    ".rds",
    ".tsv",
    ".txt",
}


def build_leaderboard9_dataset_metric_audit(
    *,
    manifest: dict[str, Any],
    execution_manifest: dict[str, Any],
    repo_root: Path | str = Path("."),
    excluded_leaderboards: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Audit the user-approved 9 selected leaderboards without running tools."""

    root = Path(repo_root)
    excluded = dict(excluded_leaderboards or DEFAULT_EXCLUDED_LEADERBOARDS)
    tasks = _execution_tasks(execution_manifest)
    rows: list[dict[str, Any]] = []
    error_counts: Counter[str] = Counter()

    for item in manifest.get("leaderboards") or []:
        leaderboard_id = str(item.get("leaderboard_id") or "")
        if leaderboard_id in excluded:
            continue
        task = tasks.get(leaderboard_id, {})
        row = _audit_leaderboard(item=item, task=task, repo_root=root)
        rows.append(row)
        for error in row["errors"]:
            error_counts[error] += 1

    function_counts = Counter(row["function"] for row in rows)
    target_row_total = sum(int(row["target_row_count"]) for row in rows)
    return {
        "schema_version": LEADERBOARD9_DATASET_METRIC_AUDIT_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "audit_status": "passed" if not error_counts else "failed",
        "leaderboard_count": len(rows),
        "target_row_total": target_row_total,
        "function_counts": dict(sorted(function_counts.items())),
        "error_counts": dict(sorted(error_counts.items())),
        "excluded_leaderboards": [
            {"leaderboard_id": leaderboard_id, "reason": reason}
            for leaderboard_id, reason in sorted(excluded.items())
        ],
        "leaderboards": rows,
    }


def render_leaderboard9_dataset_metric_audit_markdown(payload: dict[str, Any]) -> str:
    """Render the 9-leaderboard audit as a compact review document."""

    lines = [
        "# Leaderboard9 Dataset And Metric Audit",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- audit_status: `{payload['audit_status']}`",
        f"- selected leaderboards: `{payload['leaderboard_count']}`",
        f"- target rows total: `{payload['target_row_total']}`",
        f"- function counts: `{payload['function_counts']}`",
        f"- error counts: `{payload['error_counts']}`",
        "",
        "## Excluded Scope",
        "",
    ]
    for item in payload.get("excluded_leaderboards") or []:
        lines.append(f"- `{item['leaderboard_id']}`: `{item['reason']}`")

    lines.extend(
        [
            "",
            "## Summary Table",
            "",
            "| leaderboard | function | target rows | metrics | paper best | source audit | runner | scorer | status |",
            "|---|---|---:|---|---|---|---|---|---|",
        ]
    )
    for row in payload.get("leaderboards") or []:
        paper_best = "; ".join(
            f"{item['metric']}:{item['method']}={item['target_value']}"
            for item in row.get("paper_best") or []
        )
        lines.append(
            "| {leaderboard_id} | {function} | {target_row_count} | {metrics} | {paper_best} | "
            "{source_status} | {runner_status} | {scorer_status} | {status} |".format(
                leaderboard_id=row["leaderboard_id"],
                function=row["function"],
                target_row_count=row["target_row_count"],
                metrics=json.dumps(row["metric_counts"], sort_keys=True),
                paper_best=paper_best,
                source_status=row["source_value_audit"]["status"],
                runner_status=row["runner_input_status"],
                scorer_status=row["scorer_input_status"],
                status=row["audit_status"],
            )
        )

    lines.extend(["", "## Data And Truth Shapes", ""])
    for row in payload.get("leaderboards") or []:
        lines.append(f"### {row['leaderboard_id']}")
        lines.append(f"- target filter: `{row['target_filter']}`")
        lines.append(f"- source files: `{[item['path'] for item in row['source_files']]}`")
        if row.get("runner_input_shapes"):
            lines.append("- runner inputs:")
            for item in row["runner_input_shapes"]:
                lines.append(f"  - `{item['path']}`: {_shape_brief(item)}")
        if row.get("scorer_input_shapes"):
            lines.append("- scorer inputs:")
            for item in row["scorer_input_shapes"]:
                lines.append(f"  - `{item['path']}`: {_shape_brief(item)}")
        if row.get("cautions"):
            lines.append("- cautions:")
            for caution in row["cautions"]:
                lines.append(f"  - {caution}")

    return "\n".join(lines) + "\n"


def _audit_leaderboard(
    *,
    item: dict[str, Any],
    task: dict[str, Any],
    repo_root: Path,
) -> dict[str, Any]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    selected_rows = _target_rows(item=item, repo_root=repo_root)
    expected_count = int((item.get("target_summary") or {}).get("target_row_count") or 0)
    metric_counts = dict(sorted(Counter(row.get("metric") or "" for row in selected_rows).items()))
    target_rows_status = (
        "matched"
        if selected_rows and len(selected_rows) == expected_count
        else "mismatch_or_missing"
    )

    source_files = _source_file_records(selected_rows, repo_root)
    source_files_status = (
        "all_present" if source_files and all(record["exists"] for record in source_files) else "missing"
    )
    local_evidence = _local_evidence_records(item, repo_root)
    local_evidence_status = (
        "all_present" if all(record["exists"] for record in local_evidence) else "missing"
    )

    planned_commands = task.get("planned_commands") or []
    runner_records = _runner_input_records(planned_commands, repo_root)
    scorer_records = _scorer_input_records(planned_commands, repo_root)
    runner_input_status = (
        "all_required_present"
        if planned_commands and all(
            (not record["required"]) or record["exists"] for record in runner_records
        )
        else "missing_required"
    )
    scorer_input_status = (
        "all_present" if planned_commands and scorer_records and all(record["exists"] for record in scorer_records) else "missing"
    )

    source_value_audit = _source_value_audit(item, selected_rows, repo_root)
    runner_shapes = [
        _shape_record(record["path"], repo_root)
        for record in runner_records
        if record["exists"] and Path(record["path"]).suffix.lower() in {".csv", ".h5ad", ".json"}
    ]
    scorer_shapes = [
        _shape_record(record["path"], repo_root)
        for record in scorer_records
        if record["exists"] and Path(record["path"]).suffix.lower() in {".csv", ".json"}
    ]

    cautions = list(_paper_source_cautions(selected_rows))
    cautions.extend(_shape_cautions(leaderboard_id, scorer_shapes))

    errors: list[str] = []
    for status, error_name in [
        (target_rows_status, "target_rows_mismatch"),
        (source_files_status, "missing_source_file"),
        (local_evidence_status, "missing_local_evidence"),
        (runner_input_status, "missing_runner_input"),
        (scorer_input_status, "missing_scorer_input"),
    ]:
        if status not in {"matched", "all_present", "all_required_present"}:
            errors.append(error_name)
    if source_value_audit["status"].endswith("mismatch") or source_value_audit["status"] in {
        "source_missing",
        "unsupported_source_audit",
    }:
        errors.append("source_value_audit_failed")

    return {
        "leaderboard_id": leaderboard_id,
        "function": item.get("function"),
        "target_file": item.get("target_file"),
        "target_filter": item.get("target_filter") or {},
        "target_row_count": len(selected_rows),
        "expected_target_row_count": expected_count,
        "target_rows_status": target_rows_status,
        "metric_counts": metric_counts,
        "metric_directions": _metric_directions(selected_rows),
        "paper_best": item.get("paper_best") or [],
        "source_files_status": source_files_status,
        "source_files": source_files,
        "source_value_audit": source_value_audit,
        "local_evidence_status": local_evidence_status,
        "local_evidence": local_evidence,
        "planned_command_count": len(planned_commands),
        "runner_input_status": runner_input_status,
        "runner_inputs": runner_records,
        "runner_input_shapes": runner_shapes,
        "scorer_input_status": scorer_input_status,
        "scorer_inputs": scorer_records,
        "scorer_input_shapes": scorer_shapes,
        "cautions": sorted(set(cautions)),
        "errors": sorted(set(errors)),
        "audit_status": "passed" if not errors else "failed",
    }


def _execution_tasks(execution_manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in execution_manifest.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _resolve(root: Path, path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else root / path


def _target_rows(*, item: dict[str, Any], repo_root: Path) -> list[dict[str, str]]:
    target_file = str(item.get("target_file") or "")
    if not target_file:
        return []
    path = _resolve(repo_root, target_file)
    if not path.exists():
        return []
    filters = {
        str(key): str(value)
        for key, value in (item.get("target_filter") or {}).items()
        if value is not None
    }
    rows: list[dict[str, str]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if all(str(row.get(key) or "") == value for key, value in filters.items()):
                rows.append(dict(row))
    return rows


def _source_file_records(rows: list[dict[str, str]], repo_root: Path) -> list[dict[str, Any]]:
    paths = sorted({row.get("source_file") or "" for row in rows if row.get("source_file")})
    return [_file_record(path, repo_root) for path in paths]


def _local_evidence_records(item: dict[str, Any], repo_root: Path) -> list[dict[str, Any]]:
    return [_file_record(str(path), repo_root) for path in (item.get("local_data_or_evidence") or [])]


def _file_record(path_text: str, repo_root: Path) -> dict[str, Any]:
    path = _resolve(repo_root, path_text)
    return {
        "path": path_text,
        "resolved_path": path.as_posix(),
        "exists": path.exists(),
        "is_dir": path.is_dir() if path.exists() else False,
        "size_bytes": path.stat().st_size if path.exists() and path.is_file() else 0,
    }


def _runner_input_records(commands: list[dict[str, Any]], repo_root: Path) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    records: list[dict[str, Any]] = []
    for command in commands:
        for required in command.get("required_inputs") or []:
            value = str(required.get("value") or "")
            if not value or not _is_path_like_input(required):
                continue
            key = (str(required.get("name") or ""), value)
            if key in seen:
                continue
            seen.add(key)
            record = _file_record(value, repo_root)
            record.update(
                {
                    "name": str(required.get("name") or ""),
                    "argument": str(required.get("argument") or ""),
                    "required": bool(required.get("required", True)),
                    "status": str(required.get("status") or ""),
                    "source": str(required.get("source") or ""),
                }
            )
            records.append(record)
    return records


def _scorer_input_records(commands: list[dict[str, Any]], repo_root: Path) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    records: list[dict[str, Any]] = []
    for command in commands:
        for name, value in (command.get("scorer_inputs") or {}).items():
            value = str(value or "")
            if not value:
                continue
            key = (str(name), value)
            if key in seen:
                continue
            seen.add(key)
            # Scorer inputs also carry column names (e.g. prediction_row_id_column:
            # rect_index); checking those as files reported them "missing".
            if not _is_path_like_input({"name": str(name), "value": value}):
                continue
            record = _file_record(value, repo_root)
            record.update({"name": str(name), "required": True})
            records.append(record)
    return records


def _is_path_like_input(required: dict[str, Any]) -> bool:
    name = str(required.get("name") or "")
    argument = str(required.get("argument") or "")
    value = str(required.get("value") or "")
    if name in PATH_LIKE_INPUT_NAMES:
        return True
    if argument.endswith(("-path", "-file", "-csv", "-json", "-h5ad", "-contract")):
        return True
    if "/" in value or "\\" in value:
        return True
    return Path(value).suffix.lower() in PATH_LIKE_SUFFIXES


def _shape_record(path_text: str, repo_root: Path) -> dict[str, Any]:
    path = _resolve(repo_root, path_text)
    record: dict[str, Any] = {
        "path": path_text,
        "resolved_path": path.as_posix(),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() and path.is_file() else 0,
        "format": path.suffix.lower().lstrip(".") if path.suffix else "",
    }
    if not path.exists():
        return record
    if path.suffix.lower() == ".csv":
        record.update(_csv_shape(path))
    elif path.suffix.lower() == ".json":
        record.update(_json_shape(path))
    elif path.suffix.lower() == ".h5ad":
        record.update(_h5ad_shape(path))
    return record


def _csv_shape(path: Path) -> dict[str, Any]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        columns = [str(column) for column in next(reader, [])]
        preview = []
        row_count = 0
        for row in reader:
            row_count += 1
            if len(preview) < 3:
                preview.append([str(value) for value in row[:8]])
    return {
        "format": "csv",
        "columns": columns,
        "first_column": columns[0] if columns else "",
        "column_count": len(columns),
        "row_count": row_count,
        "preview_rows": preview,
    }


def _json_shape(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    summary: dict[str, Any] = {}
    if isinstance(payload, dict):
        for key in [
            "pathway_count",
            "positive_count",
            "dataset_count",
            "row_count",
            "schema_version",
        ]:
            if key in payload and isinstance(payload[key], (str, int, float, bool)):
                summary[key] = payload[key]
        return {
            "format": "json",
            "json_type": "dict",
            "json_schema_version": str(payload.get("schema_version") or ""),
            "json_keys": sorted(str(key) for key in payload.keys()),
            "json_summary": summary,
        }
    return {
        "format": "json",
        "json_type": type(payload).__name__,
        "json_schema_version": "",
        "json_keys": [],
        "json_summary": {"item_count": len(payload) if hasattr(payload, "__len__") else 0},
    }


def _h5ad_shape(path: Path) -> dict[str, Any]:
    with h5py.File(path, "r") as handle:
        return {
            "format": "h5ad",
            "x_shape": _h5ad_x_shape(handle),
            "obs_count": _h5ad_axis_count(handle, "obs"),
            "var_count": _h5ad_axis_count(handle, "var"),
            "obs_columns_preview": list(handle["obs"].keys())[:20] if "obs" in handle else [],
            "var_columns_preview": list(handle["var"].keys())[:20] if "var" in handle else [],
        }


def _h5ad_x_shape(handle: h5py.File) -> list[int] | None:
    if "X" not in handle:
        return None
    x = handle["X"]
    if hasattr(x, "shape") and x.shape:
        return [int(value) for value in x.shape]
    for key in ("shape", "encoding-shape"):
        if key in x.attrs:
            return [int(value) for value in x.attrs[key]]
    return None


def _h5ad_axis_count(handle: h5py.File, axis: str) -> int | None:
    if axis not in handle:
        return None
    group = handle[axis]
    if "_index" in group and hasattr(group["_index"], "shape"):
        return int(group["_index"].shape[0])
    for dataset in group.values():
        if hasattr(dataset, "shape") and dataset.shape:
            return int(dataset.shape[0])
    return None


def _metric_directions(rows: list[dict[str, str]]) -> dict[str, str]:
    directions: dict[str, str] = {}
    for row in rows:
        metric = str(row.get("metric") or "")
        direction = str(row.get("direction") or "")
        if metric and direction:
            directions[metric] = direction
    return dict(sorted(directions.items()))


def _paper_source_cautions(rows: list[dict[str, str]]) -> list[str]:
    caution_statuses = {
        "bounded_baseline_target",
        "definition_check_required",
        "paper_baseline_target_new_output_scoring_requires_gt",
        "paper_leaderboard_target_scoring_pending",
        "secondary_metric_target",
        "separate_axis",
    }
    return sorted(
        {
            str(row.get("comparison_status") or "")
            for row in rows
            if str(row.get("comparison_status") or "") in caution_statuses
        }
    )


def _shape_cautions(leaderboard_id: str, scorer_shapes: list[dict[str, Any]]) -> list[str]:
    cautions: list[str] = []
    if leaderboard_id == "deconv_seqfish_figure3a":
        for shape in scorer_shapes:
            if shape.get("format") == "csv" and shape.get("first_column") == "celltype":
                cautions.append(
                    "deconvolution truth CSV first column is used as spot index despite being named celltype"
                )
    return cautions


def _source_value_audit(
    item: dict[str, Any],
    selected_rows: list[dict[str, str]],
    repo_root: Path,
) -> dict[str, Any]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    function = str(item.get("function") or "")
    if function == "spatial_variable_genes":
        return _audit_svg_xlsx_values(item, selected_rows, repo_root)
    if leaderboard_id == "deconv_seqfish_figure3a":
        return _audit_deconvolution_json_values(selected_rows, repo_root)
    if function == "cell_communication":
        return _audit_cci_json_values(item, selected_rows, repo_root)
    if function in {"spatial_domain_detection", "cell_type_annotation"}:
        return {"status": "source_file_present", "checked_value_count": 0}
    return {"status": "unsupported_source_audit", "checked_value_count": 0}


def _audit_svg_xlsx_values(
    item: dict[str, Any],
    selected_rows: list[dict[str, str]],
    repo_root: Path,
) -> dict[str, Any]:
    source_files = _source_file_records(selected_rows, repo_root)
    if not source_files or not source_files[0]["exists"]:
        return {"status": "source_missing", "checked_value_count": 0, "mismatches": []}
    workbook_path = Path(source_files[0]["resolved_path"])
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    sheet_by_metric = {"Kendall": "Table S1", "auPRC": "Table S2"}
    dataset_id = str((item.get("target_filter") or {}).get("dataset_id") or "")
    mismatches: list[dict[str, Any]] = []
    checked = 0
    for row in selected_rows:
        metric = str(row.get("metric") or "")
        sheet_name = sheet_by_metric.get(metric)
        if not sheet_name or sheet_name not in workbook.sheetnames:
            mismatches.append({"target_id": row.get("target_id"), "reason": "missing_sheet"})
            continue
        value = _xlsx_method_dataset_value(
            workbook[sheet_name],
            method=str(row.get("best_method") or ""),
            dataset_id=dataset_id,
        )
        expected = _float_or_none(row.get("target_value"))
        checked += 1
        if value is None or expected is None or abs(value - expected) > 1e-12:
            mismatches.append(
                {
                    "target_id": row.get("target_id"),
                    "metric": metric,
                    "method": row.get("best_method"),
                    "dataset_id": dataset_id,
                    "xlsx_value": value,
                    "target_value": expected,
                }
            )
    return {
        "status": "xlsx_values_match" if not mismatches else "xlsx_values_mismatch",
        "source_file": workbook_path.as_posix(),
        "checked_value_count": checked,
        "mismatches": mismatches,
    }


def _xlsx_method_dataset_value(sheet: Any, *, method: str, dataset_id: str) -> float | None:
    header = [cell.value for cell in sheet[2]]
    try:
        col_index = header.index(dataset_id) + 1
    except ValueError:
        return None
    for row_index in range(3, sheet.max_row + 1):
        if str(sheet.cell(row_index, 1).value or "") == method:
            return _float_or_none(sheet.cell(row_index, col_index).value)
    return None


def _audit_deconvolution_json_values(
    selected_rows: list[dict[str, str]],
    repo_root: Path,
) -> dict[str, Any]:
    source_files = _source_file_records(selected_rows, repo_root)
    if not source_files or not source_files[0]["exists"]:
        return {"status": "source_missing", "checked_value_count": 0, "mismatches": []}
    path = Path(source_files[0]["resolved_path"])
    payload = json.loads(path.read_text(encoding="utf-8"))
    figure = payload.get("figure_3a_seqfish") or {}
    mismatches: list[dict[str, Any]] = []
    checked = 0
    for row in selected_rows:
        method = str(row.get("best_method") or "")
        metric = str(row.get("metric") or "")
        expected = _float_or_none(row.get("target_value"))
        actual = _float_or_none((figure.get(method) or {}).get(metric))
        checked += 1
        if actual is None or expected is None or abs(actual - expected) > 1e-12:
            mismatches.append(
                {
                    "target_id": row.get("target_id"),
                    "method": method,
                    "metric": metric,
                    "json_value": actual,
                    "target_value": expected,
                }
            )
    return {
        "status": "derived_json_values_match" if not mismatches else "derived_json_values_mismatch",
        "source_file": path.as_posix(),
        "source_schema": payload.get("schema_version"),
        "checked_value_count": checked,
        "mismatches": mismatches,
    }


def _audit_cci_json_values(
    item: dict[str, Any],
    selected_rows: list[dict[str, str]],
    repo_root: Path,
) -> dict[str, Any]:
    source_files = _source_file_records(selected_rows, repo_root)
    if not source_files or not source_files[0]["exists"]:
        return {"status": "source_missing", "checked_value_count": 0, "mismatches": []}
    path = Path(source_files[0]["resolved_path"])
    payload = json.loads(path.read_text(encoding="utf-8"))
    dataset_scope = str((item.get("target_filter") or {}).get("dataset_scope") or "")
    source_rows = payload.get("datasets", {}).get(dataset_scope) or []
    lookup = {str(row.get("method") or ""): row for row in source_rows if isinstance(row, dict)}
    mismatches: list[dict[str, Any]] = []
    checked = 0
    for row in selected_rows:
        method = str(row.get("best_method") or "")
        metric = str(row.get("metric") or "")
        dataset_id = str(row.get("dataset_id") or "")
        expected = _float_or_none(row.get("target_value"))
        source_row = lookup.get(method) or {}
        if metric == "F1" and dataset_scope == "DLPFC_S36B" and dataset_id:
            actual = _float_or_none(source_row.get(dataset_id))
        else:
            actual = _float_or_none(source_row.get(metric))
        checked += 1
        if actual is None or expected is None or abs(actual - expected) > 1e-12:
            mismatches.append(
                {
                    "target_id": row.get("target_id"),
                    "method": method,
                    "metric": metric,
                    "dataset_id": dataset_id,
                    "json_value": actual,
                    "target_value": expected,
                }
            )
    return {
        "status": "derived_json_values_match" if not mismatches else "derived_json_values_mismatch",
        "source_file": path.as_posix(),
        "source_schema": payload.get("schema_version"),
        "dataset_scope": dataset_scope,
        "checked_value_count": checked,
        "mismatches": mismatches,
    }


def _float_or_none(value: Any) -> float | None:
    if value in {None, ""}:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _shape_brief(item: dict[str, Any]) -> str:
    if item.get("format") == "csv":
        return f"csv rows={item.get('row_count')} cols={item.get('column_count')}"
    if item.get("format") == "json":
        return (
            "json schema={schema} summary={summary}".format(
                schema=item.get("json_schema_version") or "unknown",
                summary=item.get("json_summary") or {},
            )
        )
    if item.get("format") == "h5ad":
        return (
            "h5ad X={x_shape} obs={obs_count} var={var_count}".format(
                x_shape=item.get("x_shape"),
                obs_count=item.get("obs_count"),
                var_count=item.get("var_count"),
            )
        )
    return str(item.get("format") or "unknown")
