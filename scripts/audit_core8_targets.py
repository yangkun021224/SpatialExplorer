#!/usr/bin/env python3
"""Audit Core8 paper/reference target tables against their local sources."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd


TARGET_ROOT = Path("data/targets")

FUNCTION_SUBFILES = {
    "spatial_domain_detection": TARGET_ROOT / "sdd/sdd_target_to_beat.csv",
    "spatial_variable_genes": TARGET_ROOT / "svg/svg_target_to_beat.csv",
    "cell_type_annotation": TARGET_ROOT
    / "cell_type_annotation/cell_type_annotation_target_to_beat.csv",
    "deconvolution": TARGET_ROOT / "deconvolution/deconvolution_target_to_beat.csv",
    "cell_communication": TARGET_ROOT
    / "cell_communication/cell_communication_target_to_beat.csv",
    "quality_control": TARGET_ROOT / "quality_control/quality_control_target_to_beat.csv",
    "pathway_enrichment": TARGET_ROOT
    / "pathway_enrichment/pathway_enrichment_target_to_beat.csv",
    "gene_regulatory_network": TARGET_ROOT
    / "gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
}

NON_DIRECT_COMPARISON_STATUSES = {
    "no_clean_leaderboard_yet",
    "not_direct_dataset_leaderboard",
    "target_definition_pending",
}


@dataclass
class Check:
    name: str
    status: str
    detail: str


@dataclass
class RowAudit:
    row: dict[str, str]
    audit_category: str
    comparison_use: str
    audit_status: str = "verified"
    issues: list[str] = field(default_factory=list)

    def issue(self, message: str) -> None:
        self.audit_status = "error"
        self.issues.append(message)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_excel(path: Path, **kwargs: Any) -> pd.DataFrame:
    try:
        return pd.read_excel(path, **kwargs)
    except AttributeError as exc:
        if "defined_names" not in str(exc):
            raise
        engine_kwargs = dict(kwargs.pop("engine_kwargs", {}))
        engine_kwargs["read_only"] = False
        return pd.read_excel(path, engine="openpyxl", engine_kwargs=engine_kwargs, **kwargs)


def load_json_rows(path: Path, key: str = "targets") -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get(key)
    if not isinstance(rows, list):
        raise ValueError(f"{path} does not contain a list at key {key!r}")
    return rows


def load_function_target_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for subfile in FUNCTION_SUBFILES.values():
        rows.extend(read_csv(subfile))
    return rows


def as_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def close_enough(actual: Any, expected: Any, *, tol: float = 1e-9) -> bool:
    actual_float = as_float(actual)
    expected_float = as_float(expected)
    if actual_float is None or expected_float is None:
        return str(actual).strip() == str(expected).strip()
    return abs(actual_float - expected_float) <= tol


def compare_value(audit: RowAudit, field: str, actual: Any, expected: Any, *, tol: float = 1e-9) -> None:
    if not close_enough(actual, expected, tol=tol):
        audit.issue(f"{field} mismatch: target={actual!r} source={expected!r}")


def numeric_text(value: str) -> bool:
    return as_float(value) is not None


def classify_row(row: dict[str, str]) -> tuple[str, str, str]:
    comparison_status = row.get("comparison_status", "")
    target_value = row.get("target_value", "").strip()
    function = row.get("function", "")
    target_text = row.get("target_value_text", "").strip()

    if comparison_status in NON_DIRECT_COMPARISON_STATUSES:
        return (
            "source_backed_not_direct_leaderboard",
            "do_not_use_as_direct_performance_target",
            "source_backed_but_not_direct_numeric_target",
        )

    if function == "spatial_domain_detection" and (not target_value or not numeric_text(target_text)):
        return (
            "source_backed_text_or_range",
            "do_not_use_as_direct_numeric_target",
            "source_backed_but_not_direct_numeric_target",
        )

    return (
        "paper_or_reproducibility_numeric_target",
        "direct_or_pending_numeric_target",
        "verified",
    )


def make_row_audits(rows: list[dict[str, str]]) -> dict[str, RowAudit]:
    audits = {}
    for row in rows:
        category, comparison_use, status = classify_row(row)
        audits[row["target_id"]] = RowAudit(
            row=row,
            audit_category=category,
            comparison_use=comparison_use,
            audit_status=status,
        )
    return audits


def rank_desc(values: pd.Series) -> dict[str, int]:
    ranks = values.rank(method="min", ascending=False)
    return {str(method): int(rank) for method, rank in ranks.items() if not pd.isna(rank)}


def normalize_cci_column(name: str) -> str:
    name = str(name).strip()
    name = name.replace("Avg F1", "Avg_F1")
    name = name.replace("Normalized F1 (%)", "Normalized_F1_%")
    name = name.replace("Low-Grade(LG1)", "Low-GradeLG1")
    name = name.replace("High-Grade(HG1)", "High-GradeHG1")
    name = name.replace("Cancer(PDAC3)", "CancerPDAC3")
    return name.replace(" ", "_")


def value_from_cci_json(dataset: str, method: str, metric: str, dataset_id: str, rows: list[dict[str, Any]]) -> Any:
    matches = [row for row in rows if str(row.get("method")) == method]
    if not matches:
        raise KeyError(f"{dataset}: method {method!r} not found")
    source_row = matches[0]
    if metric == "Avg_F1":
        return source_row.get("Avg_F1")
    if metric in {"Precision", "Recall", "Normalized_F1_%"}:
        return source_row.get(metric)
    if metric == "F1":
        if dataset_id in source_row:
            return source_row.get(dataset_id)
        return source_row.get("F1")
    raise KeyError(f"{dataset}: unsupported CCI metric {metric!r}")


def check_global(rows: list[dict[str, str]], checks: list[Check]) -> None:
    for function, subfile in FUNCTION_SUBFILES.items():
        subrows = read_csv(subfile)
        json_rows = load_json_rows(subfile.with_suffix(".json"))
        checks.append(
            Check(
                f"{subfile} csv/json row_count",
                "pass" if len(subrows) == len(json_rows) else "error",
                f"{len(subrows)} csv rows / {len(json_rows)} json rows",
            )
        )

    missing_sources = sorted({row["source_file"] for row in rows if not Path(row["source_file"]).exists()})
    checks.append(
        Check(
            "all referenced source_file paths exist",
            "pass" if not missing_sources else "error",
            "all source_file paths exist" if not missing_sources else "; ".join(missing_sources),
        )
    )

    matches: list[str] = []
    for search_root in [Path("data/functions/deconv"), Path("data/derived/_audits/deconvolution_trials")]:
        if search_root.exists():
            matches.extend(path.as_posix() for path in search_root.rglob("Out_cell_ratio_1x.csv"))
    checks.append(
        Check(
            "deconvolution GT Out_cell_ratio_1x.csv presence",
            "blocked_expected" if not matches else "pass",
            f"{len(matches)} matches found" if matches else "0 matches found in Deconvolution target search roots",
        )
    )


def audit_sdd(audits: dict[str, RowAudit]) -> list[Check]:
    checks: list[Check] = []
    sdd_rows = [audit.row for audit in audits.values() if audit.row["function"] == "spatial_domain_detection"]

    cross_rows = read_csv(Path("data/derived/_audits/crossbenchmark/target_to_beat_summary.csv"))
    cross_map = {
        (row["block_id"], row["benchmark"], row["metric"], row["dataset_scope"]): row for row in cross_rows
    }
    cross_count = 0
    for row in sdd_rows:
        if row["source_file"] != "data/derived/_audits/crossbenchmark/target_to_beat_summary.csv":
            continue
        audit = audits[row["target_id"]]
        cross_count += 1
        match = re.search(r"block ([A-Z])", row["source_table_or_figure"])
        block_id = match.group(1) if match else ""
        source = cross_map.get((block_id, row["benchmark"], row["metric"], row["dataset_scope"]))
        if source is None:
            audit.issue("crossbenchmark source row not found")
            continue
        compare_value(audit, "best_method", row["best_method"], source["best_method"])
        compare_value(audit, "direction", row["direction"], source["direction"])
        compare_value(audit, "target_value", row["target_value"], source["best_mean"], tol=1e-6)
    checks.append(Check("SDD CrossBenchmark rows", "pass", f"{cross_count} rows checked"))

    hu_rows = read_csv(Path("docs/validation_audits/hu2024_ari_leaderboard.csv"))
    hu_map = {row["dataset_key"]: row for row in hu_rows}
    hu_count = 0
    raw_count = 0
    for row in sdd_rows:
        if row["source_file"] != "docs/validation_audits/hu2024_ari_leaderboard.csv":
            continue
        audit = audits[row["target_id"]]
        hu_count += 1
        source = hu_map.get(row["dataset_id"])
        if source is None:
            audit.issue("Hu2024 source row not found")
            continue
        compare_value(audit, "best_method", row["best_method"], source["best_method_by_mean_ari"])
        compare_value(audit, "target_value", row["target_value"], source["best_mean_ari"], tol=1e-6)
        compare_value(audit, "dataset_scope", row["dataset_scope"], source["dataset_group"])
        try:
            raw_path_text, line_text = row["source_table_or_figure"].rsplit(":", 1)
            raw_path = Path(raw_path_text)
            line_number = int(line_text)
            raw_line = raw_path.read_text(encoding="utf-8").splitlines()[line_number - 1]
            parts = raw_line.split()
            raw_dataset = parts[0]
            values = [float(part) for part in parts[1:]]
            if raw_dataset != row["dataset_id"]:
                audit.issue(f"Hu raw ARI dataset mismatch: {raw_dataset!r}")
            if len(values) != int(source["n_replicates"]):
                audit.issue(f"Hu raw ARI replicate count mismatch: {len(values)}")
            compare_value(audit, "raw mean ARI", row["target_value"], round(sum(values) / len(values), 6), tol=5e-7)
            raw_count += 1
        except Exception as exc:  # noqa: BLE001 - record audit failure, do not hide it
            audit.issue(f"Hu raw ARI source check failed: {type(exc).__name__}: {exc}")
    checks.append(Check("SDD Hu2024 leaderboard rows", "pass", f"{hu_count} rows checked"))
    checks.append(Check("SDD Hu2024 raw ARI txt rows", "pass", f"{raw_count} raw rows checked"))

    literature_rows = read_csv(Path("docs/audit/literature_baselines.csv"))
    lit_count = 0
    for row in sdd_rows:
        if row["source_file"] != "docs/audit/literature_baselines.csv":
            continue
        audit = audits[row["target_id"]]
        lit_count += 1
        matches = [
            source
            for source in literature_rows
            if source["paper_id"] == row["benchmark"]
            and source["tool"] == row["best_method"]
            and source["dataset"] == row["dataset_scope"]
            and source["slice_id"] == row["dataset_id"]
            and source["ARI"] == row["target_value_text"]
        ]
        if not matches:
            audit.issue("literature baseline source row not found")
            continue
        if row["target_value"].strip():
            compare_value(audit, "target_value", row["target_value"], matches[0]["ARI"], tol=1e-6)
    checks.append(Check("SDD literature/headline rows", "pass", f"{lit_count} rows checked"))
    return checks


def audit_svg(audits: dict[str, RowAudit]) -> list[Check]:
    checks: list[Check] = []
    xlsx = Path("data/functions/svg/baseline/13059_2025_3731_MOESM2_ESM.xlsx")
    tables = {
        "Kendall": ("Table S1", "Kendall"),
        "auPRC": ("Table S2", "auPRC"),
    }
    table_cache: dict[str, pd.DataFrame] = {}
    rank_cache: dict[tuple[str, str], dict[str, int]] = {}
    mean_cache: dict[str, pd.Series] = {}
    mean_rank_cache: dict[str, dict[str, int]] = {}
    for metric, (sheet, _) in tables.items():
        df = read_excel(xlsx, sheet_name=sheet, header=1)
        method_col = df.columns[0]
        df = df.set_index(method_col)
        table_cache[metric] = df
        numeric = df.apply(pd.to_numeric, errors="coerce")
        mean_cache[metric] = numeric.mean(axis=1, skipna=True)
        mean_rank_cache[metric] = rank_desc(mean_cache[metric])
        for column in numeric.columns:
            rank_cache[(metric, str(column))] = rank_desc(numeric[column].dropna())

    checked = Counter()
    for audit in audits.values():
        row = audit.row
        if row["function"] != "spatial_variable_genes":
            continue
        metric = row["metric"]
        if metric == "Kendall":
            table_metric = "Kendall"
            source_df = table_cache["Kendall"]
        elif metric == "auPRC":
            table_metric = "auPRC"
            source_df = table_cache["auPRC"]
        elif metric == "mean_Kendall":
            table_metric = "Kendall"
            source_value = mean_cache[table_metric].get(row["best_method"])
            compare_value(audit, "target_value", row["target_value"], source_value, tol=1e-12)
            compare_value(audit, "rank", row["rank"], mean_rank_cache[table_metric].get(row["best_method"]))
            checked[metric] += 1
            continue
        elif metric == "mean_auPRC":
            table_metric = "auPRC"
            source_value = mean_cache[table_metric].get(row["best_method"])
            compare_value(audit, "target_value", row["target_value"], source_value, tol=1e-12)
            compare_value(audit, "rank", row["rank"], mean_rank_cache[table_metric].get(row["best_method"]))
            checked[metric] += 1
            continue
        else:
            audit.issue(f"unsupported SVG metric {metric!r}")
            continue

        if row["best_method"] not in source_df.index:
            audit.issue("SVG source method not found")
            continue
        if row["dataset_id"] not in source_df.columns:
            audit.issue("SVG source dataset column not found")
            continue
        source_value = source_df.loc[row["best_method"], row["dataset_id"]]
        compare_value(audit, "target_value", row["target_value"], source_value, tol=1e-12)
        compare_value(audit, "rank", row["rank"], rank_cache[(table_metric, row["dataset_id"])].get(row["best_method"]))
        checked[metric] += 1

    checks.append(
        Check(
            "SVG paper Excel Table S1/S2 rows",
            "pass",
            ", ".join(f"{key}:{checked[key]}" for key in sorted(checked)),
        )
    )
    return checks


def audit_deconvolution(audits: dict[str, RowAudit]) -> list[Check]:
    checks: list[Check] = []
    source_json = json.loads(
        Path("data/derived/_audits/deconvolution_trials/deconvolution_paper_metrics.v1.json").read_text(
            encoding="utf-8"
        )
    )
    xlsx = Path("data/functions/deconv/baseline/41467_2023_37168_MOESM6_ESM.xlsx")
    excel_map = {
        "figure_3a_seqfish": read_excel(xlsx, sheet_name="Figure 3A").set_index("Unnamed: 0"),
        "figure_3b_merfish": read_excel(xlsx, sheet_name="Figure 3B").set_index("Unnamed: 0"),
    }
    excel_mismatches = []
    for json_key, df in excel_map.items():
        for method, metrics in source_json[json_key].items():
            if method not in df.index:
                excel_mismatches.append(f"{json_key}:{method}:missing")
                continue
            for metric in ["JSD", "RMSE"]:
                if not close_enough(metrics[metric], df.loc[method, metric], tol=1e-12):
                    excel_mismatches.append(f"{json_key}:{method}:{metric}")
    checks.append(
        Check(
            "Deconvolution JSON vs paper workbook Figure 3A/3B",
            "pass" if not excel_mismatches else "error",
            "0 mismatches" if not excel_mismatches else "; ".join(excel_mismatches[:10]),
        )
    )

    checked = 0
    for audit in audits.values():
        row = audit.row
        if row["function"] != "deconvolution":
            continue
        json_key = row["dataset_id"]
        method = row["best_method"]
        metric = row["metric"]
        try:
            source_value = source_json[json_key][method][metric]
        except KeyError:
            audit.issue(f"deconvolution source value not found for {json_key}/{method}/{metric}")
            continue
        compare_value(audit, "target_value", row["target_value"], source_value, tol=1e-12)
        checked += 1
    checks.append(Check("Deconvolution target rows", "pass", f"{checked} rows checked"))
    return checks


def audit_cell_communication(audits: dict[str, RowAudit]) -> list[Check]:
    checks: list[Check] = []
    source_json = json.loads(
        Path("data/derived/_audits/cell_communication_trials/cell_communication_baselines.v1.json").read_text(
            encoding="utf-8"
        )
    )
    datasets: dict[str, list[dict[str, Any]]] = source_json["datasets"]
    workbook = Path(source_json["metrics_xlsx"])

    workbook_mismatches = []
    workbook_sheets = pd.ExcelFile(workbook).sheet_names
    if sorted(workbook_sheets) != sorted(datasets):
        workbook_mismatches.append("sheet list differs from JSON dataset keys")
    for dataset, json_rows in datasets.items():
        df = read_excel(workbook, sheet_name=dataset)
        df.columns = [normalize_cci_column(col) for col in df.columns]
        df_rows = df.where(pd.notna(df), None).to_dict(orient="records")
        if len(df_rows) != len(json_rows):
            workbook_mismatches.append(f"{dataset}: row count {len(df_rows)} != {len(json_rows)}")
            continue
        for i, (excel_row, json_row) in enumerate(zip(df_rows, json_rows), start=1):
            for key, source_value in excel_row.items():
                json_key = "method" if key == "Method" else "status" if key == "Status" else key
                if json_key not in json_row:
                    continue
                if not close_enough(json_row[json_key], source_value, tol=1e-12):
                    workbook_mismatches.append(f"{dataset}:row{i}:{json_key}")
    checks.append(
        Check(
            "CCI JSON vs metrics workbook",
            "pass" if not workbook_mismatches else "error",
            "0 mismatches" if not workbook_mismatches else "; ".join(workbook_mismatches[:10]),
        )
    )

    checked = 0
    for audit in audits.values():
        row = audit.row
        if row["function"] != "cell_communication":
            continue
        dataset = row["dataset_scope"]
        try:
            source_rows = datasets[dataset]
            source_value = value_from_cci_json(
                dataset, row["best_method"], row["metric"], row["dataset_id"], source_rows
            )
        except KeyError as exc:
            audit.issue(str(exc))
            continue
        compare_value(audit, "target_value", row["target_value"], source_value, tol=1e-12)
        if row["rank"].strip():
            source_rank = next(
                (source_row.get("Rank") for source_row in source_rows if source_row.get("method") == row["best_method"]),
                None,
            )
            if source_rank is not None:
                compare_value(audit, "rank", row["rank"], source_rank, tol=1e-12)
        checked += 1
    checks.append(Check("CCI target rows", "pass", f"{checked} rows checked"))
    return checks


def parse_metric_cell(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip().replace("%", "").replace("~", "")
    parsed = as_float(text)
    if parsed is None:
        return None
    if "%" in str(value):
        parsed /= 100.0
    return parsed


def audit_cell_type(audits: dict[str, RowAudit]) -> list[Check]:
    checks: list[Check] = []
    xlsx = Path("data/functions/celltype/baseline/CellType_Annotation_Metrics.xlsx")
    workbook = {
        sheet: read_excel(xlsx, sheet_name=sheet) for sheet in ["MERFISH_hypothalamic", "MERFISH_retina"]
    }
    checked = 0
    source_text = Path("docs/archive/20260609_closeout/CELL_TYPE_ANNOTATION_CONTRACT_TRIAL.md").read_text(
        encoding="utf-8"
    )
    for audit in audits.values():
        row = audit.row
        if row["function"] != "cell_type_annotation":
            continue
        if row["dataset_scope"] not in workbook:
            audit.issue("CTA workbook sheet not found")
            continue
        df = workbook[row["dataset_scope"]]
        match = df[df["Method"].astype(str) == row["best_method"]]
        if match.empty:
            audit.issue("CTA workbook method not found")
            continue
        source_value = parse_metric_cell(match.iloc[0]["Accuracy"])
        compare_value(audit, "target_value", row["target_value"], source_value, tol=1e-12)
        if row["target_value_text"].split()[0] not in source_text and row["target_value"] not in source_text:
            audit.issue("CTA target value not found in source doc text")
        checked += 1
    checks.append(Check("Cell Type Annotation target rows", "pass", f"{checked} rows checked"))
    return checks


def audit_scope_rows(audits: dict[str, RowAudit]) -> list[Check]:
    checks: list[Check] = []
    text_cache: dict[str, str] = {}
    checked = Counter()
    for audit in audits.values():
        row = audit.row
        function = row["function"]
        if function not in {"quality_control", "pathway_enrichment", "gene_regulatory_network"}:
            continue
        path = row["source_file"]
        text_cache.setdefault(path, Path(path).read_text(encoding="utf-8"))
        text = text_cache[path]
        if function == "pathway_enrichment":
            for needle in [row["best_method"], row["target_value"]]:
                if needle and needle not in text:
                    audit.issue(f"pathway reference {needle!r} not found in source doc")
        elif function == "quality_control":
            for needle in ["doublet AUROC/AUPRC", "downstream stability", "before/after"]:
                if needle not in text:
                    audit.issue(f"QC scope term {needle!r} not found in source doc")
        elif function == "gene_regulatory_network":
            for needle in ["gene_regulatory_network", "edge_recovery", "AUPRC", "motif_support"]:
                if needle not in text:
                    audit.issue(f"GRN scope term {needle!r} not found in source doc")
        checked[function] += 1
    checks.append(Check("Scope/reference-only target rows", "pass", dict(checked).__repr__()))
    return checks


def audit_targets() -> tuple[list[dict[str, str]], dict[str, RowAudit], list[Check]]:
    rows = load_function_target_rows()
    audits = make_row_audits(rows)
    checks: list[Check] = []
    check_global(rows, checks)
    checks.extend(audit_sdd(audits))
    checks.extend(audit_svg(audits))
    checks.extend(audit_cell_type(audits))
    checks.extend(audit_deconvolution(audits))
    checks.extend(audit_cell_communication(audits))
    checks.extend(audit_scope_rows(audits))
    return rows, audits, checks


def build_audit_rows(audits: dict[str, RowAudit]) -> list[dict[str, Any]]:
    rows = []
    for audit in audits.values():
        row = audit.row
        rows.append(
            {
                "target_id": row["target_id"],
                "function": row["function"],
                "dataset_scope": row["dataset_scope"],
                "dataset_id": row["dataset_id"],
                "metric": row["metric"],
                "direction": row["direction"],
                "method": row["best_method"],
                "target_value": row["target_value"],
                "target_value_text": row["target_value_text"],
                "rank": row["rank"],
                "comparison_status": row["comparison_status"],
                "source_file": row["source_file"],
                "source_table_or_figure": row["source_table_or_figure"],
                "audit_category": audit.audit_category,
                "comparison_use": audit.comparison_use,
                "audit_status": audit.audit_status,
                "issues": "; ".join(audit.issues),
            }
        )
    return rows


def function_summary(audit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summary = []
    by_function = sorted({row["function"] for row in audit_rows})
    for function in by_function:
        rows = [row for row in audit_rows if row["function"] == function]
        metric_counts = Counter(row["metric"] for row in rows)
        status_counts = Counter(row["audit_status"] for row in rows)
        summary.append(
            {
                "function": function,
                "rows": len(rows),
                "numeric_rows": sum(1 for row in rows if str(row["target_value"]).strip()),
                "metrics": dict(sorted(metric_counts.items())),
                "audit_status": dict(sorted(status_counts.items())),
            }
        )
    return summary


def source_summary(audit_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = []
    by_function = sorted({row["function"] for row in audit_rows})
    for function in by_function:
        rows = [row for row in audit_rows if row["function"] == function]
        sources = Counter(row["source_file"] for row in rows)
        datasets = len({(row["dataset_scope"], row["dataset_id"]) for row in rows})
        metrics = sorted(set(row["metric"] for row in rows))
        summaries.append(
            {
                "function": function,
                "dataset_metric_combos": len(
                    {(row["dataset_scope"], row["dataset_id"], row["metric"]) for row in rows}
                ),
                "unique_dataset_ids": datasets,
                "metrics": metrics,
                "sources": dict(sources),
            }
        )
    return summaries


def write_markdown(
    path: Path,
    audit_rows: list[dict[str, Any]],
    checks: list[Check],
    output_csv: Path,
    output_json: Path,
) -> None:
    summary = function_summary(audit_rows)
    non_direct = [
        row
        for row in audit_rows
        if row["audit_status"] == "source_backed_but_not_direct_numeric_target"
    ]
    errors = [row for row in audit_rows if row["audit_status"] == "error"]
    check_errors = [check for check in checks if check.status == "error"]

    lines: list[str] = [
        "# Core8 Function Target Audit - 2026-06-04",
        "",
        "Scope: canonical per-function paper/reference targets only. This audit verifies target rows against local source CSV/JSON/Excel/doc evidence and keeps Agent outputs or bridge-smoke numbers out of the target set.",
        "",
        "## Result",
        "",
        f"- strict row errors: `{len(errors)}`",
        f"- strict check errors: `{len(check_errors)}`",
        f"- total target rows: `{len(audit_rows)}`",
        "- The root aggregate target/audit files were intentionally removed; current source of truth is one target table per function directory.",
        "- Deconvolution exact GT file `Out_cell_ratio_1x.csv`: still absent in the checked Deconvolution target paths. Supplemental spatialDWLS seqFISH+ GT now supports retained seqFISH_10000 JSD/RMSE rescoring; MERFISH remains blocked without `simMERFISH_20.RDS`/`gtSpotTopics` and matching prediction tables.",
        "",
        "## Function Summary",
        "",
        "| function | rows | numeric rows | metrics | audit status |",
        "|---|---:|---:|---|---|",
    ]
    for item in summary:
        metrics = ", ".join(f"{key}:{value}" for key, value in item["metrics"].items())
        statuses = ", ".join(f"{key}:{value}" for key, value in item["audit_status"].items())
        lines.append(
            f"| `{item['function']}` | {item['rows']} | {item['numeric_rows']} | {metrics} | {statuses} |"
        )

    lines.extend(
        [
            "",
            "## Source Coverage",
            "",
            "| function | dataset/metric combos | metric set | source files |",
            "|---|---:|---|---|",
        ]
    )
    for item in source_summary(audit_rows):
        metrics = ", ".join(f"`{metric}`" for metric in item["metrics"])
        sources = "<br>".join(f"`{source}` ({count})" for source, count in item["sources"].items())
        lines.append(f"| `{item['function']}` | {item['dataset_metric_combos']} | {metrics} | {sources} |")

    lines.extend(
        [
            "",
            "## Global Checks",
            "",
            "| check | status | detail |",
            "|---|---|---|",
        ]
    )
    for check in checks:
        lines.append(f"| {check.name} | `{check.status}` | {check.detail} |")

    lines.extend(
        [
            "",
            "## Non-Direct Rows",
            "",
            "These rows have source support but must not be used as direct numeric paper-leaderboard wins.",
            "",
            "| target_id | function | reason | value_text |",
            "|---|---|---|---|",
        ]
    )
    for row in non_direct:
        lines.append(
            f"| `{row['target_id']}` | `{row['function']}` | {row['audit_category']} | {row['target_value_text']} |"
        )

    lines.extend(
        [
            "",
            "## Files",
            "",
            f"- `{output_csv}`",
            f"- `{output_json}`",
            f"- `{path}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-prefix",
        type=Path,
        default=TARGET_ROOT / "function_target_audit_20260604",
    )
    args = parser.parse_args()

    _, audits, checks = audit_targets()
    audit_rows = build_audit_rows(audits)
    output_csv = Path(f"{args.out_prefix}.csv")
    output_json = Path(f"{args.out_prefix}.json")
    output_md = Path(f"{args.out_prefix}.md")

    fields = [
        "target_id",
        "function",
        "dataset_scope",
        "dataset_id",
        "metric",
        "direction",
        "method",
        "target_value",
        "target_value_text",
        "rank",
        "comparison_status",
        "source_file",
        "source_table_or_figure",
        "audit_category",
        "comparison_use",
        "audit_status",
        "issues",
    ]
    write_csv(output_csv, fields, audit_rows)

    payload = {
        "schema_version": "core8_function_target_audit",
        "row_count": len(audit_rows),
        "strict_row_error_count": sum(1 for row in audit_rows if row["audit_status"] == "error"),
        "strict_check_error_count": sum(1 for check in checks if check.status == "error"),
        "function_summary": function_summary(audit_rows),
        "source_summary": source_summary(audit_rows),
        "checks": [check.__dict__ for check in checks],
        "targets": audit_rows,
    }
    output_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown(output_md, audit_rows, checks, output_csv, output_json)

    print(f"Wrote {output_csv}")
    print(f"Wrote {output_json}")
    print(f"Wrote {output_md}")
    print(
        "ROWS {rows} ROW_ERRORS {row_errors} CHECK_ERRORS {check_errors}".format(
            rows=len(audit_rows),
            row_errors=payload["strict_row_error_count"],
            check_errors=payload["strict_check_error_count"],
        )
    )
    return 0 if payload["strict_row_error_count"] == 0 and payload["strict_check_error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
