#!/usr/bin/env python3
"""Audit per-function target tables after removing root aggregate target files."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any


TARGET_ROOT = Path("data/datasets/targets")
FUNCTION_FILES = {
    "cell_communication": TARGET_ROOT / "cell_communication/cell_communication_target_to_beat.csv",
    "cell_type_annotation": TARGET_ROOT
    / "cell_type_annotation/cell_type_annotation_target_to_beat.csv",
    "deconvolution": TARGET_ROOT / "deconvolution/deconvolution_target_to_beat.csv",
    "gene_regulatory_network": TARGET_ROOT
    / "gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
    "pathway_enrichment": TARGET_ROOT
    / "pathway_enrichment/pathway_enrichment_target_to_beat.csv",
    "quality_control": TARGET_ROOT / "quality_control/quality_control_target_to_beat.csv",
    "sdd": TARGET_ROOT / "sdd/sdd_target_to_beat.csv",
    "svg": TARGET_ROOT / "svg/svg_target_to_beat.csv",
}

NON_DIRECT_STATUSES = {
    "no_clean_leaderboard_yet",
    "not_direct_dataset_leaderboard",
    "target_definition_pending",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_json_rows(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("targets")
    if not isinstance(rows, list):
        raise ValueError(f"{path} does not contain targets list")
    return rows


def is_numeric(value: str) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def audit_table(function_dir: str, csv_path: Path) -> dict[str, Any]:
    json_path = csv_path.with_suffix(".json")
    rows = read_csv(csv_path)
    json_rows = load_json_rows(json_path)
    if len(rows) != len(json_rows):
        raise ValueError(f"{csv_path}: csv/json row mismatch {len(rows)} != {len(json_rows)}")

    functions = {row.get("function", "") for row in rows}
    if len(functions) != 1:
        raise ValueError(f"{csv_path}: expected one function, found {sorted(functions)}")

    missing_sources = sorted(
        {
            row["source_file"]
            for row in rows
            if row.get("source_file") and not Path(row["source_file"]).exists()
        }
    )
    if missing_sources:
        raise ValueError(f"{csv_path}: missing source files: {missing_sources}")

    combos = {
        (row["benchmark"], row["dataset_scope"], row["dataset_id"], row["metric"])
        for row in rows
    }
    numeric_rows = [row for row in rows if row.get("target_value", "").strip()]
    numeric_direct_rows = [
        row
        for row in numeric_rows
        if row.get("comparison_status", "") not in NON_DIRECT_STATUSES
        and is_numeric(row.get("target_value", ""))
    ]
    direct_combos = {
        (row["benchmark"], row["dataset_scope"], row["dataset_id"], row["metric"])
        for row in numeric_direct_rows
    }
    non_direct_rows = [
        row
        for row in rows
        if row.get("comparison_status", "") in NON_DIRECT_STATUSES
        or (row.get("target_value", "").strip() and not is_numeric(row.get("target_value", "")))
        or not row.get("target_value", "").strip()
    ]
    return {
        "directory": function_dir,
        "function": next(iter(functions)) if functions else "",
        "csv": csv_path.as_posix(),
        "json": json_path.as_posix(),
        "rows": len(rows),
        "csv_json_match": True,
        "dataset_metric_combos": len(combos),
        "direct_numeric_dataset_metric_combos": len(direct_combos),
        "numeric_rows": len(numeric_rows),
        "direct_numeric_rows": len(numeric_direct_rows),
        "non_direct_or_text_rows": len(non_direct_rows),
        "metrics": dict(sorted(Counter(row["metric"] for row in rows).items())),
        "comparison_statuses": dict(
            sorted(Counter(row["comparison_status"] for row in rows).items())
        ),
        "source_files": sorted({row["source_file"] for row in rows if row.get("source_file")}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    summaries = []
    for function_dir, csv_path in FUNCTION_FILES.items():
        summaries.append(audit_table(function_dir, csv_path))

    if args.json_out:
        args.json_out.write_text(
            json.dumps({"functions": summaries}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    print("function_dir\tfunction\trows\tdataset_metric_combos\tdirect_numeric_combos\tmetrics")
    for summary in summaries:
        metric_text = ",".join(f"{k}:{v}" for k, v in summary["metrics"].items())
        print(
            f"{summary['directory']}\t{summary['function']}\t{summary['rows']}\t"
            f"{summary['dataset_metric_combos']}\t"
            f"{summary['direct_numeric_dataset_metric_combos']}\t{metric_text}"
        )
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
