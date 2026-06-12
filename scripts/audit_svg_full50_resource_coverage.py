#!/usr/bin/env python3
"""Audit full-50 SVG benchmark resource coverage before expansion runs."""

from __future__ import annotations

import argparse
import csv
import json
import math
import tarfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
TARGET_CSV = ROOT / "data" / "datasets" / "targets" / "svg" / "svg_target_to_beat.csv"
SIMULATION_ZIP = ROOT / "data" / "datasets" / "SVG" / "SVG_Benchmarking_data" / "simulation_data.zip"
SNAKEMAKE_OUTPUTS_TAR = (
    ROOT
    / "data"
    / "datasets"
    / "SVG"
    / "SVG_Benchmarking_data"
    / "02_snakemake_simulate_data.tar.gz"
)
DEFAULT_OUT_DIR = ROOT / "data" / "derived" / "svg_full50_resource_coverage_20260604"
DEFAULT_DOC_OUT = ROOT / "docs" / "SVG_FULL50_RESOURCE_COVERAGE_20260604.md"
SELECTED_FIVE = [
    "01_10x_Visium_mouse_brain",
    "21_slide_seqv2_Mouse_Olfactory_Bulb",
    "32_10x_Xenium_Human_Colon_Cancer",
    "34_MERFISH_Human_cortex",
    "49_STARmap_Wang2018_2D_zstep10_0",
]
PAPER_TO_ARCHIVE_METHOD = {
    "Moran's I": "MoranI",
}


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _dataset_sort_key(dataset_id: str) -> tuple[int, str]:
    prefix = dataset_id.split("_", 1)[0]
    if prefix.isdigit():
        return (int(prefix), dataset_id)
    return (10_000, dataset_id)


def _is_aggregate_dataset_id(dataset_id: str) -> bool:
    return dataset_id.startswith("Table S") and dataset_id.endswith("_method_mean")


def _numeric(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(result):
        return None
    return result


def _archive_method(paper_method: str) -> str:
    return PAPER_TO_ARCHIVE_METHOD.get(paper_method, paper_method)


def _infer_platform(dataset_id: str) -> str:
    lowered = dataset_id.lower()
    if "10x_visium" in lowered:
        return "10x_Visium"
    if "slide_seqv2" in lowered:
        return "slide_seqv2"
    if "dbit_seq" in lowered:
        return "DBiT_seq"
    if "10x_xenium" in lowered:
        return "10x_Xenium"
    if "merfish" in lowered:
        return "MERFISH"
    if "seqfish" in lowered:
        return "seqFISH"
    if "slide_tag" in lowered:
        return "slide_tag"
    if "stereo_seq" in lowered:
        return "stereo_seq"
    if "starmap" in lowered:
        return "STARmap"
    return "unknown"


def _read_target_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _inspect_simulation_zip(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    records: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            if not info.filename.startswith("simulation_data/") or not info.filename.endswith(".h5ad"):
                continue
            dataset_id = Path(info.filename).stem
            records[dataset_id] = {
                "member": info.filename,
                "size_bytes": int(info.file_size),
                "compressed_size_bytes": int(info.compress_size),
            }
    return records


def _inspect_benchmark_outputs_tar(path: Path) -> dict[str, dict[str, dict[str, Any]]]:
    if not path.exists():
        return {}
    outputs: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    prefix = "02_snakemake_simulate_data/output/"
    with tarfile.open(path, "r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            name = member.name
            if not name.startswith(prefix) or not name.endswith(".csv"):
                continue
            if "/.ipynb_checkpoints/" in name:
                continue
            parts = name.split("/")
            if len(parts) != 4:
                continue
            method = parts[2]
            dataset_id = parts[3][:-4]
            outputs[method][dataset_id] = {
                "member": name,
                "size_bytes": int(member.size),
            }
    return {method: dict(rows) for method, rows in outputs.items()}


def _inspect_executed_batches(result_paths: Iterable[Path]) -> dict[str, Any]:
    by_dataset: dict[str, set[str]] = defaultdict(set)
    by_method: dict[str, dict[str, int]] = defaultdict(lambda: {"completed": 0, "failed": 0})
    parsed_paths: list[str] = []
    for path in result_paths:
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("mode") != "execute_adapters":
            continue
        parsed_paths.append(_rel(path))
        for row in payload.get("method_results", []):
            method = str(row.get("method", ""))
            dataset = str(row.get("dataset", ""))
            if not method or not dataset:
                continue
            if row.get("status", "completed") == "completed" and row.get("aupr") is not None:
                by_dataset[dataset].add(method)
                by_method[method]["completed"] += 1
            else:
                by_method[method]["failed"] += 1
    return {
        "source_result_jsons": sorted(parsed_paths),
        "completed_methods_by_dataset": {
            dataset: sorted(methods) for dataset, methods in sorted(by_dataset.items())
        },
        "counts_by_method": {method: counts for method, counts in sorted(by_method.items())},
    }


def _leader_rows(target_rows: list[dict[str, str]], dataset_ids: set[str]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in target_rows:
        dataset_id = row.get("dataset_id", "")
        metric = row.get("metric", "")
        if dataset_id not in dataset_ids or metric not in {"Kendall", "auPRC"}:
            continue
        if _numeric(row.get("target_value")) is None:
            continue
        grouped[(dataset_id, metric)].append(row)

    leaders: list[dict[str, Any]] = []
    for (dataset_id, metric), rows in sorted(grouped.items(), key=lambda item: (_dataset_sort_key(item[0][0]), item[0][1])):
        direction = rows[0].get("direction", "higher")
        reverse = direction != "lower"
        ranked = sorted(rows, key=lambda row: _numeric(row.get("target_value")) or 0.0, reverse=reverse)
        best = ranked[0]
        leaders.append(
            {
                "dataset_id": dataset_id,
                "metric": metric,
                "leader_method": best.get("best_method", ""),
                "leader_archive_method": _archive_method(best.get("best_method", "")),
                "target_value": _numeric(best.get("target_value")),
                "target_value_text": best.get("target_value_text", ""),
                "rank": best.get("rank", ""),
                "source_table_or_figure": best.get("source_table_or_figure", ""),
            }
        )
    return leaders


def _aggregate_mean_leaders(target_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in target_rows:
        if not _is_aggregate_dataset_id(row.get("dataset_id", "")):
            continue
        if _numeric(row.get("target_value")) is None:
            continue
        grouped[row.get("metric", "")].append(row)

    leaders: list[dict[str, Any]] = []
    for metric, rows in sorted(grouped.items()):
        if not rows:
            continue
        direction = rows[0].get("direction", "higher")
        reverse = direction != "lower"
        best = sorted(rows, key=lambda row: _numeric(row.get("target_value")) or 0.0, reverse=reverse)[0]
        leaders.append(
            {
                "metric": metric,
                "leader_method": best.get("best_method", ""),
                "target_value": _numeric(best.get("target_value")),
                "target_value_text": best.get("target_value_text", ""),
                "dataset_id": best.get("dataset_id", ""),
                "source_table_or_figure": best.get("source_table_or_figure", ""),
            }
        )
    return leaders


def _batch_records(dataset_ids: list[str], dataset_coverage: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for dataset_id in dataset_ids:
        row = dataset_coverage[dataset_id]
        records.append(
            {
                "dataset_id": dataset_id,
                "platform": row["platform"],
                "h5ad_size_bytes": row["h5ad_size_bytes"],
                "sparkx_csv_available": "SPARK-X" in row["available_paper_methods"],
                "kendall_leader": row["target_leaders"].get("Kendall", {}).get("leader_method"),
                "kendall_target": row["target_leaders"].get("Kendall", {}).get("target_value"),
                "auprc_leader": row["target_leaders"].get("auPRC", {}).get("leader_method"),
                "auprc_target": row["target_leaders"].get("auPRC", {}).get("target_value"),
            }
        )
    return records


def _recommend_batches(
    *,
    dataset_ids: list[str],
    selected_datasets: set[str],
    dataset_coverage: dict[str, dict[str, Any]],
    batch_size: int,
) -> dict[str, Any]:
    selected_platforms = {dataset_coverage[dataset]["platform"] for dataset in selected_datasets if dataset in dataset_coverage}
    all_platforms = {dataset_coverage[dataset]["platform"] for dataset in dataset_ids}
    missing_platforms = sorted(all_platforms - selected_platforms)

    runnable = [
        dataset
        for dataset in dataset_ids
        if dataset not in selected_datasets
        and dataset_coverage[dataset]["h5ad_available"]
        and "SPARK-X" in dataset_coverage[dataset]["available_paper_methods"]
    ]
    by_platform: dict[str, list[str]] = defaultdict(list)
    for dataset in runnable:
        by_platform[dataset_coverage[dataset]["platform"]].append(dataset)
    for platform in by_platform:
        by_platform[platform].sort(key=lambda dataset: (dataset_coverage[dataset]["h5ad_size_bytes"] or 10**18, _dataset_sort_key(dataset)))

    missing_platform_batch: list[str] = []
    for platform in missing_platforms:
        candidates = by_platform.get(platform, [])
        if candidates:
            missing_platform_batch.append(candidates[0])

    low_risk_batch = list(missing_platform_batch)
    remaining = [dataset for dataset in runnable if dataset not in set(low_risk_batch)]
    remaining.sort(key=lambda dataset: (dataset_coverage[dataset]["h5ad_size_bytes"] or 10**18, _dataset_sort_key(dataset)))
    for dataset in remaining:
        if len(low_risk_batch) >= batch_size:
            break
        low_risk_batch.append(dataset)

    return {
        "selection_logic": [
            "Use SPARK-X first because current connected adapter evidence is 5/5 completed and SPARK-X has full archive CSV coverage.",
            "First cover platforms absent from the selected-five contract trial, choosing the smallest runnable h5ad in each missing platform.",
            "Then extend with the smallest remaining runnable datasets if a larger bounded batch is desired.",
        ],
        "selected_five_platforms": sorted(selected_platforms),
        "platforms_not_in_selected_five": missing_platforms,
        "sparkx_missing_platforms_size_minimized": _batch_records(missing_platform_batch, dataset_coverage),
        "sparkx_low_risk_batch": _batch_records(low_risk_batch, dataset_coverage),
    }


def build_svg_full50_resource_coverage(
    *,
    target_csv: Path = TARGET_CSV,
    simulation_zip: Path = SIMULATION_ZIP,
    snakemake_outputs_tar: Path = SNAKEMAKE_OUTPUTS_TAR,
    selected_datasets: list[str] | None = None,
    executed_result_paths: Iterable[Path] | None = None,
    recommended_batch_size: int = 8,
) -> dict[str, Any]:
    target_rows = _read_target_rows(target_csv)
    selected = set(selected_datasets or SELECTED_FIVE)
    real_dataset_ids = sorted(
        {row["dataset_id"] for row in target_rows if not _is_aggregate_dataset_id(row.get("dataset_id", ""))},
        key=_dataset_sort_key,
    )
    aggregate_dataset_ids = sorted(
        {row["dataset_id"] for row in target_rows if _is_aggregate_dataset_id(row.get("dataset_id", ""))}
    )
    real_dataset_set = set(real_dataset_ids)
    paper_methods = sorted(
        {row["best_method"] for row in target_rows if row.get("dataset_id") in real_dataset_set}
    )

    h5ads = _inspect_simulation_zip(simulation_zip)
    benchmark_outputs = _inspect_benchmark_outputs_tar(snakemake_outputs_tar)
    if executed_result_paths is None:
        executed_result_paths = sorted((ROOT / "outputs").glob("svg_contract_trial_*/svg_trial_result.v1.json"))
    executed = _inspect_executed_batches(executed_result_paths)
    target_leaders = _leader_rows(target_rows, real_dataset_set)
    leaders_by_dataset_metric: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in target_leaders:
        leaders_by_dataset_metric[row["dataset_id"]][row["metric"]] = row

    method_coverage: list[dict[str, Any]] = []
    for paper_method in paper_methods:
        archive_method = _archive_method(paper_method)
        available = sorted(
            set(benchmark_outputs.get(archive_method, {})).intersection(real_dataset_set),
            key=_dataset_sort_key,
        )
        missing = [dataset for dataset in real_dataset_ids if dataset not in set(available)]
        method_coverage.append(
            {
                "paper_method": paper_method,
                "archive_method": archive_method,
                "available_csv_count": len(available),
                "missing_csv_count": len(missing),
                "has_full_50_csv_coverage": len(available) == len(real_dataset_ids),
                "available_datasets": available,
                "missing_datasets": missing,
                "total_csv_size_bytes": sum(
                    int(benchmark_outputs.get(archive_method, {}).get(dataset, {}).get("size_bytes", 0))
                    for dataset in available
                ),
            }
        )

    method_by_paper = {row["paper_method"]: row for row in method_coverage}
    dataset_coverage: dict[str, dict[str, Any]] = {}
    for dataset_id in real_dataset_ids:
        available_methods = [
            method for method in paper_methods if dataset_id in benchmark_outputs.get(_archive_method(method), {})
        ]
        missing_methods = [method for method in paper_methods if method not in set(available_methods)]
        h5ad = h5ads.get(dataset_id, {})
        dataset_coverage[dataset_id] = {
            "dataset_id": dataset_id,
            "platform": _infer_platform(dataset_id),
            "h5ad_available": dataset_id in h5ads,
            "h5ad_member": h5ad.get("member"),
            "h5ad_size_bytes": h5ad.get("size_bytes"),
            "paper_method_csv_available_count": len(available_methods),
            "paper_method_csv_missing_count": len(missing_methods),
            "available_paper_methods": available_methods,
            "missing_paper_methods": missing_methods,
            "selected_five_contract_dataset": dataset_id in selected,
            "executed_adapter_methods": executed["completed_methods_by_dataset"].get(dataset_id, []),
            "target_leaders": leaders_by_dataset_metric.get(dataset_id, {}),
        }

    recommendations = _recommend_batches(
        dataset_ids=real_dataset_ids,
        selected_datasets=selected,
        dataset_coverage=dataset_coverage,
        batch_size=recommended_batch_size,
    )
    missing_h5ads = [dataset for dataset in real_dataset_ids if dataset not in h5ads]
    datasets_with_full_method_csvs = [
        dataset
        for dataset, row in dataset_coverage.items()
        if row["paper_method_csv_missing_count"] == 0
    ]
    return {
        "schema_version": "svg_full50_resource_coverage.v1",
        "target_table": {
            "path": _rel(target_csv),
            "row_count": len(target_rows),
            "benchmark_dataset_count": len(real_dataset_ids),
            "aggregate_method_mean_id_count": len(aggregate_dataset_ids),
            "benchmark_dataset_ids": real_dataset_ids,
            "aggregate_method_mean_ids": aggregate_dataset_ids,
            "metrics": dict(sorted(Counter(row["metric"] for row in target_rows).items())),
            "paper_methods": paper_methods,
        },
        "archives": {
            "simulation_zip": {
                "path": _rel(simulation_zip),
                "exists": simulation_zip.exists(),
                "h5ad_count": len(h5ads),
            },
            "snakemake_outputs_tar": {
                "path": _rel(snakemake_outputs_tar),
                "exists": snakemake_outputs_tar.exists(),
                "archive_method_count": len(benchmark_outputs),
            },
        },
        "summary": {
            "h5ad_coverage": f"{len(real_dataset_ids) - len(missing_h5ads)}/{len(real_dataset_ids)}",
            "missing_h5ad_count": len(missing_h5ads),
            "method_full_csv_coverage_count": sum(1 for row in method_coverage if row["has_full_50_csv_coverage"]),
            "paper_method_count": len(paper_methods),
            "datasets_with_full_method_csv_coverage": len(datasets_with_full_method_csvs),
            "selected_five_already_executed_dataset_count": len(
                set(executed["completed_methods_by_dataset"]).intersection(selected)
            ),
            "not_full_leaderboard_execution": True,
        },
        "target_dataset_metric_leaders": target_leaders,
        "aggregate_mean_leaders": _aggregate_mean_leaders(target_rows),
        "method_coverage": method_coverage,
        "dataset_coverage": [dataset_coverage[dataset] for dataset in real_dataset_ids],
        "executed_adapter_coverage": executed,
        "recommended_batches": recommendations,
        "notes": [
            "The target CSV contains 50 benchmark simulation datasets plus 2 aggregate method-mean dataset_id rows.",
            "This audit checks local resources only; it does not execute methods and does not create performance claims.",
            "Selected-five execution evidence remains bounded_adapter_execution, not a full SVG paper leaderboard.",
        ],
    }


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in fieldnames})


def _write_dataset_coverage_csv(path: Path, payload: dict[str, Any]) -> None:
    rows = []
    for row in payload["dataset_coverage"]:
        leaders = row.get("target_leaders", {})
        rows.append(
            {
                "dataset_id": row["dataset_id"],
                "platform": row["platform"],
                "h5ad_available": row["h5ad_available"],
                "h5ad_size_bytes": row["h5ad_size_bytes"],
                "paper_method_csv_available_count": row["paper_method_csv_available_count"],
                "paper_method_csv_missing_count": row["paper_method_csv_missing_count"],
                "selected_five_contract_dataset": row["selected_five_contract_dataset"],
                "executed_adapter_methods": ";".join(row["executed_adapter_methods"]),
                "available_paper_methods": ";".join(row["available_paper_methods"]),
                "missing_paper_methods": ";".join(row["missing_paper_methods"]),
                "kendall_leader": leaders.get("Kendall", {}).get("leader_method"),
                "kendall_target": leaders.get("Kendall", {}).get("target_value"),
                "auprc_leader": leaders.get("auPRC", {}).get("leader_method"),
                "auprc_target": leaders.get("auPRC", {}).get("target_value"),
            }
        )
    _write_csv(
        path,
        rows,
        [
            "dataset_id",
            "platform",
            "h5ad_available",
            "h5ad_size_bytes",
            "paper_method_csv_available_count",
            "paper_method_csv_missing_count",
            "selected_five_contract_dataset",
            "executed_adapter_methods",
            "available_paper_methods",
            "missing_paper_methods",
            "kendall_leader",
            "kendall_target",
            "auprc_leader",
            "auprc_target",
        ],
    )


def _write_method_coverage_csv(path: Path, payload: dict[str, Any]) -> None:
    rows = [
        {
            "paper_method": row["paper_method"],
            "archive_method": row["archive_method"],
            "available_csv_count": row["available_csv_count"],
            "missing_csv_count": row["missing_csv_count"],
            "has_full_50_csv_coverage": row["has_full_50_csv_coverage"],
            "total_csv_size_bytes": row["total_csv_size_bytes"],
            "missing_datasets": ";".join(row["missing_datasets"]),
        }
        for row in payload["method_coverage"]
    ]
    _write_csv(
        path,
        rows,
        [
            "paper_method",
            "archive_method",
            "available_csv_count",
            "missing_csv_count",
            "has_full_50_csv_coverage",
            "total_csv_size_bytes",
            "missing_datasets",
        ],
    )


def _format_bytes(value: Any) -> str:
    number = _numeric(value)
    if number is None:
        return ""
    mib = number / (1024 * 1024)
    return f"{mib:.1f} MiB"


def _write_markdown(path: Path, payload: dict[str, Any], out_dir: Path) -> None:
    summary = payload["summary"]
    target = payload["target_table"]
    lines = [
        "# SVG Full-50 Resource Coverage Audit",
        "",
        "Date: 2026-06-04",
        "",
        "## Scope",
        "",
        "This audit checks local SVG paper-target resources before any expanded execution. It is not a new performance run and does not replace the selected-five SVG contract evidence.",
        "",
        "## Summary",
        "",
        f"- Target table rows: {target['row_count']}",
        f"- Real benchmark simulation datasets: {target['benchmark_dataset_count']}",
        f"- Aggregate method-mean dataset_id rows: {target['aggregate_method_mean_id_count']} ({', '.join(target['aggregate_method_mean_ids'])})",
        f"- Simulation h5ad coverage: {summary['h5ad_coverage']}",
        f"- Paper methods with full 50 CSV coverage: {summary['method_full_csv_coverage_count']}/{summary['paper_method_count']}",
        f"- Datasets with all paper-method CSVs available: {summary['datasets_with_full_method_csv_coverage']}/{target['benchmark_dataset_count']}",
        f"- Existing execution remains bounded selected-five evidence: not_full_leaderboard_execution={str(summary['not_full_leaderboard_execution']).lower()}",
        "",
        "## Aggregate Paper Leaders",
        "",
        "| metric | leader method | target value | source |",
        "|---|---|---:|---|",
    ]
    for row in payload["aggregate_mean_leaders"]:
        lines.append(
            f"| {row['metric']} | {row['leader_method']} | {row['target_value']} | {row['source_table_or_figure']} |"
        )
    lines.extend(
        [
            "",
            "## Method CSV Coverage",
            "",
            "| paper method | archive method | CSV coverage | missing |",
            "|---|---|---:|---:|",
        ]
    )
    for row in payload["method_coverage"]:
        lines.append(
            f"| {row['paper_method']} | {row['archive_method']} | {row['available_csv_count']}/50 | {row['missing_csv_count']} |"
        )
    lines.extend(
        [
            "",
            "## Recommended Next Batch",
            "",
            "Recommended first expansion batch: `sparkx_missing_platforms_size_minimized`. It covers platforms absent from the selected-five trial while keeping h5ad sizes bounded.",
            "",
            "| dataset | platform | h5ad size | Kendall leader | Kendall target | auPRC leader | auPRC target |",
            "|---|---|---:|---|---:|---|---:|",
        ]
    )
    for row in payload["recommended_batches"]["sparkx_missing_platforms_size_minimized"]:
        lines.append(
            "| {dataset_id} | {platform} | {size} | {kendall_leader} | {kendall_target} | {auprc_leader} | {auprc_target} |".format(
                dataset_id=row["dataset_id"],
                platform=row["platform"],
                size=_format_bytes(row["h5ad_size_bytes"]),
                kendall_leader=row["kendall_leader"],
                kendall_target=row["kendall_target"],
                auprc_leader=row["auprc_leader"],
                auprc_target=row["auprc_target"],
            )
        )
    low_risk_ids = [row["dataset_id"] for row in payload["recommended_batches"]["sparkx_low_risk_batch"]]
    lines.extend(
        [
            "",
            "Optional larger bounded batch:",
            "",
            "```text",
            " ".join(low_risk_ids),
            "```",
            "",
            "## Output Files",
            "",
            f"- `{_rel(out_dir / 'svg_full50_resource_coverage.json')}`",
            f"- `{_rel(out_dir / 'svg_full50_dataset_coverage.csv')}`",
            f"- `{_rel(out_dir / 'svg_full50_method_coverage.csv')}`",
            "",
            "## Boundaries",
            "",
            "- This audit separates 50 true simulated datasets from the 2 aggregate method-mean target rows.",
            "- It records resource availability and recommended execution scope only.",
            "- Do not interpret selected-five execution or future bounded batches as the full SVG paper leaderboard unless all required dataset-method scope is executed and rescored.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_artifacts(payload: dict[str, Any], *, out_dir: Path, doc_out: Path | None = None) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "svg_full50_resource_coverage.json"
    dataset_csv = out_dir / "svg_full50_dataset_coverage.csv"
    method_csv = out_dir / "svg_full50_method_coverage.csv"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_dataset_coverage_csv(dataset_csv, payload)
    _write_method_coverage_csv(method_csv, payload)
    paths = {
        "json": _rel(json_path),
        "dataset_csv": _rel(dataset_csv),
        "method_csv": _rel(method_csv),
    }
    if doc_out is not None:
        _write_markdown(doc_out, payload, out_dir)
        paths["doc"] = _rel(doc_out)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-csv", type=Path, default=TARGET_CSV)
    parser.add_argument("--simulation-zip", type=Path, default=SIMULATION_ZIP)
    parser.add_argument("--snakemake-outputs-tar", type=Path, default=SNAKEMAKE_OUTPUTS_TAR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--doc-out", type=Path, default=DEFAULT_DOC_OUT)
    parser.add_argument("--recommended-batch-size", type=int, default=8)
    args = parser.parse_args()

    payload = build_svg_full50_resource_coverage(
        target_csv=args.target_csv,
        simulation_zip=args.simulation_zip,
        snakemake_outputs_tar=args.snakemake_outputs_tar,
        recommended_batch_size=args.recommended_batch_size,
    )
    paths = write_artifacts(payload, out_dir=args.out_dir, doc_out=args.doc_out)
    print(f"Wrote {paths['json']}")
    print(f"Wrote {paths['dataset_csv']}")
    print(f"Wrote {paths['method_csv']}")
    if "doc" in paths:
        print(f"Wrote {paths['doc']}")
    print(
        "h5ad_coverage={h5ad} full_method_csv_coverage={methods}/{method_total} datasets_full_csv={datasets}/{dataset_total}".format(
            h5ad=payload["summary"]["h5ad_coverage"],
            methods=payload["summary"]["method_full_csv_coverage_count"],
            method_total=payload["summary"]["paper_method_count"],
            datasets=payload["summary"]["datasets_with_full_method_csv_coverage"],
            dataset_total=payload["target_table"]["benchmark_dataset_count"],
        )
    )
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
