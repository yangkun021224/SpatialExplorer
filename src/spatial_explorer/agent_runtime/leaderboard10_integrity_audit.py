"""Strict no-execution integrity audit for the selected 10 leaderboards."""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.leaderboard_scope import EXCLUDED_LEADERBOARD_IDS


LEADERBOARD10_INTEGRITY_AUDIT_SCHEMA_VERSION = "agent_runtime_leaderboard10_integrity_audit.v1"


def _resolve(root: Path, path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else root / path


def _exists(root: Path, path_text: str) -> bool:
    return bool(path_text) and _resolve(root, path_text).exists()


PATH_LIKE_RUNNER_INPUT_NAMES = {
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


def _is_path_like_runner_input(required: dict[str, Any]) -> bool:
    name = str(required.get("name") or "")
    argument = str(required.get("argument") or "")
    value = str(required.get("value") or "")
    if name in PATH_LIKE_RUNNER_INPUT_NAMES:
        return True
    if argument.endswith(("-path", "-file", "-csv", "-json", "-h5ad", "-contract")):
        return True
    if "/" in value or "\\" in value:
        return True
    return Path(value).suffix.lower() in PATH_LIKE_SUFFIXES


def _execution_tasks(execution_manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(task.get("leaderboard_id") or ""): dict(task)
        for task in execution_manifest.get("tasks") or []
        if task.get("leaderboard_id")
    }


def _target_rows(
    *,
    item: dict[str, Any],
    repo_root: Path,
) -> list[dict[str, str]]:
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


def _paper_source_audit(
    *,
    selected_rows: list[dict[str, str]],
    repo_root: Path,
) -> dict[str, Any]:
    source_files = sorted(
        {
            str(row.get("source_file") or "")
            for row in selected_rows
            if str(row.get("source_file") or "")
        }
    )
    missing_source_files = [
        source for source in source_files if not _exists(repo_root, source)
    ]
    comparison_status_counts = dict(
        sorted(Counter(row.get("comparison_status") or "" for row in selected_rows).items())
    )
    evidence_tier_counts = dict(
        sorted(Counter(row.get("evidence_tier") or "" for row in selected_rows).items())
    )
    source_table_or_figure_counts = dict(
        sorted(
            Counter(row.get("source_table_or_figure") or "" for row in selected_rows).items()
        )
    )
    return {
        "source_files": source_files,
        "missing_source_files": missing_source_files,
        "paper_or_source_values": sorted(
            {
                str(row.get("paper_or_source") or "")
                for row in selected_rows
                if str(row.get("paper_or_source") or "")
            }
        ),
        "benchmark_values": sorted(
            {
                str(row.get("benchmark") or "")
                for row in selected_rows
                if str(row.get("benchmark") or "")
            }
        ),
        "comparison_status_counts": comparison_status_counts,
        "evidence_tier_counts": evidence_tier_counts,
        "source_table_or_figure_counts": source_table_or_figure_counts,
    }


CAUTION_COMPARISON_STATUSES = {
    "bounded_baseline_target",
    "definition_check_required",
    # A figure-estimated target the curated table excludes is at least as much a
    # caution as a bounded one; reading it as clean "source_verified" hid it.
    "excluded_estimate_only",
    "benchmark_unavailable_gt_unpublished",
    "paper_baseline_target_new_output_scoring_requires_gt",
    "paper_leaderboard_target_scoring_pending",
    "secondary_metric_target",
    "separate_axis",
}


def _paper_source_status(
    *,
    paper_status: str,
    source_audit: dict[str, Any],
) -> tuple[str, list[str]]:
    if paper_status != "verified":
        return "target_rows_mismatch_or_missing", ["target rows are missing or mismatched"]
    if source_audit.get("missing_source_files"):
        return "source_missing", list(source_audit["missing_source_files"])
    cautions = sorted(
        status
        for status in (source_audit.get("comparison_status_counts") or {})
        if status in CAUTION_COMPARISON_STATUSES
    )
    if cautions:
        return "source_verified_with_cautions", cautions
    return "source_verified", []


def _runner_input_status(task: dict[str, Any], repo_root: Path) -> tuple[str, list[str]]:
    commands = task.get("planned_commands") or []
    if not commands:
        return "blocked_not_planned", []
    missing: list[str] = []
    unresolved: list[str] = []
    for command in commands:
        for required in command.get("required_inputs") or []:
            if not required.get("required", True):
                continue
            value = str(required.get("value") or "")
            if required.get("status") != "resolved":
                unresolved.append(value)
                continue
            if value and value.startswith("<REQUIRED:"):
                unresolved.append(value)
            elif value and _is_path_like_runner_input(required) and not _exists(repo_root, value):
                missing.append(value)
    if unresolved:
        return "unresolved_placeholder", sorted(set(unresolved))
    if missing:
        return "missing_file", sorted(set(missing))
    return "resolved", []


def _scorer_input_status(
    item: dict[str, Any],
    task: dict[str, Any],
    repo_root: Path,
) -> tuple[str, list[str]]:
    function = str(item.get("function") or "")
    leaderboard_id = str(item.get("leaderboard_id") or "")
    commands = task.get("planned_commands") or []
    if not commands:
        return "missing", []

    required_key = "truth_json" if function == "cell_communication" else "truth_csv"
    missing: list[str] = []
    paths: list[str] = []
    for command in commands:
        scorer_inputs = command.get("scorer_inputs") or {}
        value = str(scorer_inputs.get(required_key) or "")
        if not value:
            missing.append(f"{command.get('command_id')}:{required_key}")
        elif not _exists(repo_root, value):
            missing.append(value)
        else:
            paths.append(value)

    if missing:
        return "missing", sorted(set(missing))
    if leaderboard_id == "deconv_seqfish_figure3a":
        return "supplemental_not_paper_exact", sorted(set(paths))
    return "dispatch_ready", sorted(set(paths))


def _csv_shape(path: Path) -> dict[str, Any]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        columns = next(reader, [])
        row_count = sum(1 for _ in reader)
    return {
        "format": "csv",
        "columns": [str(column) for column in columns],
        "column_count": len(columns),
        "row_count": row_count,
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


def _truth_resource_audit(
    truth_paths: list[str],
    repo_root: Path,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path_text in truth_paths:
        path = _resolve(repo_root, path_text)
        record: dict[str, Any] = {
            "path": path_text,
            "resolved_path": path.as_posix(),
            "exists": path.exists(),
            "size_bytes": path.stat().st_size if path.exists() else 0,
            "format": path.suffix.lower().lstrip(".") if path.suffix else "",
        }
        if path.exists() and path.suffix.lower() == ".csv":
            record.update(_csv_shape(path))
        elif path.exists() and path.suffix.lower() == ".json":
            record.update(_json_shape(path))
        records.append(record)
    return records


def _formal_run_status(task: dict[str, Any], repo_root: Path) -> str:
    commands = task.get("planned_commands") or []
    if not commands:
        return "not_run"
    for command in commands:
        out_dir = str(command.get("out_dir") or "")
        if not out_dir:
            return "not_run"
        output_contract = _resolve(repo_root, out_dir) / str(
            command.get("output_contract") or "agent_function_result_contract.v1.json"
        )
        if not output_contract.exists():
            return "not_run"
    return "completed"


def _deconvolution_zip_audit(
    audit_root: Path | None,
    repo_root: Path,
) -> dict[str, Any]:
    if audit_root is None:
        audit_root = Path("data/derived/_audits/deconvolution_zip_audit_20260610")
    audit_root = audit_root if audit_root.is_absolute() else repo_root / audit_root
    key_hits = audit_root / "key_file_hits.txt"
    text_hits = audit_root / "key_text_hits.txt"
    all_files = audit_root / "all_files.txt"
    key_file_lines = key_hits.read_text(encoding="utf-8").splitlines() if key_hits.exists() else []
    text_lines = text_hits.read_text(encoding="utf-8").splitlines() if text_hits.exists() else []
    all_file_lines = all_files.read_text(encoding="utf-8").splitlines() if all_files.exists() else []
    rds_hits = [
        line
        for line in key_file_lines
        if line.lower().endswith((".rds", ".rdata"))
    ]
    return {
        "audit_root": audit_root.as_posix(),
        "audit_files_present": key_hits.exists() and text_hits.exists() and all_files.exists(),
        "unpacked_file_count": len(all_file_lines),
        "key_file_hit_count": len(key_file_lines),
        "key_text_hit_count": len(text_lines),
        "rds_hits": rds_hits,
        "sim_merfish_rds_found": any("simMERFISH_20.RDS" in line for line in key_file_lines),
        "gt_spot_topics_file_found": any("gtSpotTopics" in line for line in key_file_lines),
        "gt_spot_topics_reference_found": any("gtSpotTopics" in line for line in text_lines),
        "merfish_count_location_files_found": [
            line for line in key_file_lines if "simMERFISH" in line and line.endswith(".csv")
        ],
    }


def _stdeconv_benchmark_main_zip_audit(
    audit_path: Path | None,
    repo_root: Path,
) -> dict[str, Any]:
    if audit_path is None:
        audit_path = Path(
            "data/derived/_audits/stdeconv_benchmark_main_zip_audit_20260610/"
            "stdeconv_benchmark_main_zip_audit.v1.json"
        )
    audit_path = audit_path if audit_path.is_absolute() else repo_root / audit_path
    if not audit_path.exists():
        return {
            "audit_path": audit_path.as_posix(),
            "audit_present": False,
            "has_sim_merfish_20_rds": False,
            "has_gt_spot_topics_file": False,
            "has_merfish_result_dir": False,
            "has_merfish_prediction_csv": False,
            "has_merfish_metric_csv": False,
            "seqfish_10000_result_csv_count": 0,
            "conclusion": "audit_missing",
        }
    payload = json.loads(audit_path.read_text(encoding="utf-8"))
    return {
        "audit_path": audit_path.as_posix(),
        "audit_present": True,
        "schema_version": payload.get("schema_version"),
        "zip_path": payload.get("zip_path"),
        "zip_size_bytes": payload.get("zip_size_bytes"),
        "unpacked_file_count": payload.get("unpacked_file_count"),
        "has_sim_merfish_20_rds": bool(payload.get("has_sim_merfish_20_rds")),
        "has_gt_spot_topics_file": bool(payload.get("has_gt_spot_topics_file")),
        "has_merfish_result_dir": bool(payload.get("has_merfish_result_dir")),
        "has_merfish_prediction_csv": bool(payload.get("has_merfish_prediction_csv")),
        "has_merfish_metric_csv": bool(payload.get("has_merfish_metric_csv")),
        "seqfish_10000_result_csv_count": int(
            payload.get("seqfish_10000_result_csv_count") or 0
        ),
        "conclusion": payload.get("conclusion"),
    }


def _deconvolution_supplement_audit(
    audit_path: Path | None,
    repo_root: Path,
) -> dict[str, Any]:
    if audit_path is None:
        audit_path = Path(
            "data/derived/_audits/deconvolution_supplement_audit_20260610/"
            "deconvolution_supplement_resource_audit.v1.json"
        )
    audit_path = audit_path if audit_path.is_absolute() else repo_root / audit_path
    if not audit_path.exists():
        return {
            "audit_path": audit_path.as_posix(),
            "audit_present": False,
            "status": "audit_missing",
            "dryad_row_count": 0,
            "bin_100_spot_count": 0,
            "ready_for_paper_exact_scoring": False,
        }
    payload = json.loads(audit_path.read_text(encoding="utf-8"))
    merfish = payload.get("merfish") if isinstance(payload, dict) else {}
    dryad = merfish.get("dryad_csv") if isinstance(merfish, dict) else {}
    paper_gate = merfish.get("paper_exact_gate") if isinstance(merfish, dict) else {}
    bin_100 = (dryad.get("bin_summary") or {}).get("100") if isinstance(dryad, dict) else {}
    return {
        "audit_path": audit_path.as_posix(),
        "audit_present": True,
        "schema_version": payload.get("schema_version"),
        "status": str(merfish.get("status") or "unknown"),
        "dryad_row_count": int(dryad.get("row_count") or 0),
        "dryad_class_count": int(dryad.get("class_count") or 0),
        "dryad_bregma_count": int(dryad.get("bregma_count") or 0),
        "bin_100_spot_count": int((bin_100 or {}).get("spot_count") or 0),
        "simMERFISH_20_RDS_present": bool(paper_gate.get("simMERFISH_20_RDS_present")),
        "gtSpotTopics_present": bool(paper_gate.get("gtSpotTopics_present")),
        "ready_for_paper_exact_scoring": bool(
            paper_gate.get("ready_for_paper_exact_scoring")
        ),
        "note": (
            "Dryad raw single-cell MERFISH is present, but current Figure 3B "
            "Agent validation remains blocked until a validated paper-exact "
            "spot-level composition truth is reconstructed or recovered."
        ),
    }


def _resource_status(
    *,
    item: dict[str, Any],
    paper_status: str,
    runner_status: str,
    truth_status: str,
) -> tuple[str, list[str]]:
    leaderboard_id = str(item.get("leaderboard_id") or "")
    blockers: list[str] = []
    if paper_status != "verified":
        blockers.append("paper target rows are missing or do not match the selected filter")
    if runner_status not in {"resolved", "blocked_not_planned"}:
        blockers.append(f"runner input status is {runner_status}")
    if truth_status == "missing":
        blockers.append("scorer truth input is missing")

    if leaderboard_id in EXCLUDED_LEADERBOARD_IDS:
        blockers.extend(
            [
                "missing simMERFISH_20.RDS",
                "missing gtSpotTopics spot-level composition truth",
                "missing matching MERFISH method prediction tables for paper-exact JSD/RMSE",
            ]
        )
        return "blocked_missing_truth", sorted(set(blockers))
    if blockers:
        return "needs_review", sorted(set(blockers))
    return "resource_mapping_verified", []


def build_leaderboard10_integrity_audit(
    *,
    manifest: dict[str, Any],
    execution_manifest: dict[str, Any],
    repo_root: Path | str = Path("."),
    deconvolution_zip_audit_root: Path | None = None,
    stdeconv_benchmark_main_zip_audit_path: Path | None = None,
) -> dict[str, Any]:
    """Audit selected leaderboard/resource/metric mapping without executing tools."""

    root = Path(repo_root)
    tasks = _execution_tasks(execution_manifest)
    deconv_zip = _deconvolution_zip_audit(deconvolution_zip_audit_root, root)
    stdeconv_zip = _stdeconv_benchmark_main_zip_audit(
        stdeconv_benchmark_main_zip_audit_path,
        root,
    )
    deconv_supplement = _deconvolution_supplement_audit(None, root)
    rows: list[dict[str, Any]] = []

    for item in manifest.get("leaderboards") or []:
        leaderboard_id = str(item.get("leaderboard_id") or "")
        task = tasks.get(leaderboard_id, {})
        selected_rows = _target_rows(item=item, repo_root=root)
        expected_count = int((item.get("target_summary") or {}).get("target_row_count") or 0)
        paper_status = (
            "verified"
            if selected_rows and (expected_count == 0 or len(selected_rows) == expected_count)
            else "mismatch_or_missing"
        )
        runner_status, runner_details = _runner_input_status(task, root)
        truth_status, truth_details = _scorer_input_status(item, task, root)
        truth_resource_audit = _truth_resource_audit(truth_details, root)
        source_audit = _paper_source_audit(selected_rows=selected_rows, repo_root=root)
        source_status, source_cautions = _paper_source_status(
            paper_status=paper_status,
            source_audit=source_audit,
        )
        formal_run_status = _formal_run_status(task, root)
        resource_status, blockers = _resource_status(
            item=item,
            paper_status=paper_status,
            runner_status=runner_status,
            truth_status=truth_status,
        )
        if leaderboard_id in EXCLUDED_LEADERBOARD_IDS:
            truth_status = "missing"
        row = {
            "leaderboard_id": leaderboard_id,
            "function": item.get("function"),
            "formal_run_status": formal_run_status,
            "paper_target_status": paper_status,
            "paper_target_file": item.get("target_file"),
            "paper_target_row_count": len(selected_rows),
            "expected_target_row_count": expected_count,
            "metric_counts": dict(Counter(row.get("metric") for row in selected_rows)),
            "paper_source_status": source_status,
            "paper_source_cautions": source_cautions,
            "paper_source_audit": source_audit,
            "runner_input_status": runner_status,
            "runner_input_details": runner_details,
            "truth_status": truth_status,
            "truth_inputs": truth_details,
            "truth_resource_audit": truth_resource_audit,
            "resource_status": resource_status,
            "planned_command_count": len(task.get("planned_commands") or []),
            "blockers": blockers,
            "strict_note": (
                "Formal 10-leaderboard Agent validation has not been run; "
                "historical partial/bounded outputs are intentionally ignored by this audit."
            ),
        }
        if leaderboard_id in EXCLUDED_LEADERBOARD_IDS:
            row["deconvolution_zip_audit"] = deconv_zip
            row["stdeconv_benchmark_main_zip_audit"] = stdeconv_zip
            row["deconvolution_supplement_audit"] = deconv_supplement
        rows.append(row)

    status_counts = Counter(row["resource_status"] for row in rows)
    formal_counts = Counter(row["formal_run_status"] for row in rows)
    source_counts = Counter(row["paper_source_status"] for row in rows)
    blocked_count = int(status_counts.get("blocked_missing_truth") or 0)
    return {
        "schema_version": LEADERBOARD10_INTEGRITY_AUDIT_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "executes_tools": False,
        "would_execute": False,
        "would_score": False,
        "leaderboard_count": len(rows),
        "paper_target_verified_count": sum(
            1 for row in rows if row["paper_target_status"] == "verified"
        ),
        "planned_leaderboard_count": sum(
            1 for row in rows if row["planned_command_count"] > 0
        ),
        "blocked_leaderboard_count": blocked_count,
        "formal_run_completed_count": int(formal_counts.get("completed") or 0),
        "formal_run_status_counts": dict(sorted(formal_counts.items())),
        "resource_status_counts": dict(sorted(status_counts.items())),
        "paper_source_status_counts": dict(sorted(source_counts.items())),
        "overall_status": (
            "blocked_merfish_missing_truth"
            if blocked_count
            else "resources_mapped_no_formal_runs_completed"
        ),
        "deconvolution_zip_audit": deconv_zip,
        "stdeconv_benchmark_main_zip_audit": stdeconv_zip,
        "deconvolution_supplement_audit": deconv_supplement,
        "leaderboards": rows,
    }


def render_leaderboard10_integrity_audit_markdown(payload: dict[str, Any]) -> str:
    """Render a concise human-readable audit report."""

    lines = [
        "# Leaderboard10 Strict Integrity Audit",
        "",
        f"- schema: `{payload['schema_version']}`",
        f"- overall_status: `{payload['overall_status']}`",
        f"- formal_run_completed: `{payload['formal_run_completed_count']}/{payload['leaderboard_count']}`",
        f"- paper_target_verified: `{payload['paper_target_verified_count']}/{payload['leaderboard_count']}`",
        f"- paper_source_status_counts: `{payload.get('paper_source_status_counts', {})}`",
        f"- planned_leaderboards: `{payload['planned_leaderboard_count']}`",
        f"- blocked_leaderboards: `{payload['blocked_leaderboard_count']}`",
        "",
        "This audit deliberately ignores historical partial/bounded outputs. It only checks whether the selected paper targets, local runner inputs, and scorer truth resources match the future formal validation plan.",
        "",
        "| leaderboard | function | paper target | paper source | runner input | truth/scorer | planned commands | formal run | resource status |",
        "|---|---|---|---|---|---|---:|---|---|",
    ]
    for row in payload.get("leaderboards") or []:
        lines.append(
            "| {leaderboard_id} | {function} | {paper_target_status} | "
            "{paper_source_status} | {runner_input_status} | {truth_status} | {planned_command_count} | "
            "{formal_run_status} | {resource_status} |".format(**row)
        )

    lines.extend(["", "## Blockers", ""])
    blocker_rows = [
        row for row in payload.get("leaderboards") or [] if row.get("blockers")
    ]
    if not blocker_rows:
        lines.append("- None.")
    for row in blocker_rows:
        lines.append(f"- `{row['leaderboard_id']}`:")
        for blocker in row.get("blockers") or []:
            lines.append(f"  - {blocker}")

    lines.extend(["", "## Paper Source Cautions", ""])
    caution_rows = [
        row
        for row in payload.get("leaderboards") or []
        if row.get("paper_source_cautions")
    ]
    if not caution_rows:
        lines.append("- None.")
    for row in caution_rows:
        cautions = ", ".join(f"`{item}`" for item in row.get("paper_source_cautions") or [])
        lines.append(f"- `{row['leaderboard_id']}`: {cautions}")

    lines.extend(["", "## Truth Resource Shapes", ""])
    for row in payload.get("leaderboards") or []:
        truth_audit = row.get("truth_resource_audit") or []
        if not truth_audit:
            lines.append(f"- `{row['leaderboard_id']}`: no mapped truth resource")
            continue
        shapes = []
        for item in truth_audit:
            if item.get("format") == "csv":
                shapes.append(
                    "csv rows={row_count} cols={column_count}".format(**item)
                )
            elif item.get("format") == "json":
                shapes.append(
                    "json schema={schema}".format(
                        schema=item.get("json_schema_version") or "unknown"
                    )
                )
            else:
                shapes.append(str(item.get("format") or "unknown"))
        lines.append(f"- `{row['leaderboard_id']}`: " + "; ".join(shapes))

    deconv = payload.get("deconvolution_zip_audit") or {}
    stdeconv = payload.get("stdeconv_benchmark_main_zip_audit") or {}
    deconv_supplement = payload.get("deconvolution_supplement_audit") or {}
    lines.extend(
        [
            "",
            "## Deconvolution Zip Audit",
            "",
            f"- audit_root: `{deconv.get('audit_root')}`",
            f"- unpacked_file_count: `{deconv.get('unpacked_file_count')}`",
            f"- simMERFISH_20.RDS found: `{deconv.get('sim_merfish_rds_found')}`",
            f"- gtSpotTopics file found: `{deconv.get('gt_spot_topics_file_found')}`",
            f"- gtSpotTopics reference found in scripts: `{deconv.get('gt_spot_topics_reference_found')}`",
            f"- RDS hits: `{deconv.get('rds_hits')}`",
        ]
    )
    merfish_files = deconv.get("merfish_count_location_files_found") or []
    if merfish_files:
        lines.append("- MERFISH count/location CSVs found:")
        for path in merfish_files:
            lines.append(f"  - `{path}`")
    lines.extend(
        [
            "",
            "## STdeconv Benchmark Main Zip Audit",
            "",
            f"- audit_path: `{stdeconv.get('audit_path')}`",
            f"- audit_present: `{stdeconv.get('audit_present')}`",
            f"- zip_path: `{stdeconv.get('zip_path')}`",
            f"- unpacked_file_count: `{stdeconv.get('unpacked_file_count')}`",
            f"- conclusion: `{stdeconv.get('conclusion')}`",
            f"- simMERFISH_20.RDS present: `{stdeconv.get('has_sim_merfish_20_rds')}`",
            f"- gtSpotTopics file present: `{stdeconv.get('has_gt_spot_topics_file')}`",
            f"- MERFISH result dir present: `{stdeconv.get('has_merfish_result_dir')}`",
            f"- MERFISH prediction CSV present: `{stdeconv.get('has_merfish_prediction_csv')}`",
            f"- MERFISH metric CSV present: `{stdeconv.get('has_merfish_metric_csv')}`",
            f"- seqFISH+ example result CSV count: `{stdeconv.get('seqfish_10000_result_csv_count')}`",
        ]
    )
    lines.extend(
        [
            "",
            "## Deconvolution Supplement Resource Audit",
            "",
            f"- audit_path: `{deconv_supplement.get('audit_path')}`",
            f"- audit_present: `{deconv_supplement.get('audit_present')}`",
            f"- MERFISH supplemental status: `{deconv_supplement.get('status')}`",
            f"- Dryad raw cell rows: `{deconv_supplement.get('dryad_row_count')}`",
            f"- Dryad raw Cell_class count: `{deconv_supplement.get('dryad_class_count')}`",
            f"- Dryad Bregma slice count: `{deconv_supplement.get('dryad_bregma_count')}`",
            f"- 100um Bregma-bin spots: `{deconv_supplement.get('bin_100_spot_count')}`",
            f"- paper-exact MERFISH scoring ready: `{deconv_supplement.get('ready_for_paper_exact_scoring')}`",
            f"- note: {deconv_supplement.get('note')}",
        ]
    )
    return "\n".join(lines) + "\n"
