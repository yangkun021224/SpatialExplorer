#!/usr/bin/env python3
"""Summarize QC metrics from fresh Full70 Agent contracts."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "qc_full70_metric_summary.v1"
CSV_FIELDS = [
    "tool",
    "status",
    "n_scored_cells",
    "n_predicted_doublets",
    "predicted_doublet_rate",
    "median_doublet_score",
    "contamination_fraction",
    "fraction_counts_removed",
    "called_cell_rate",
    "median_total_counts",
    "relative_path",
]


def build_qc_full70_metric_summary(smoke_root: Path, *, root: Path = Path(".")) -> dict[str, Any]:
    smoke_root = Path(smoke_root)
    if not smoke_root.is_absolute():
        smoke_root = root / smoke_root
    rows = []
    for path in sorted((smoke_root / "quality_control").glob("*/agent_function_result_contract.v1.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        metrics = payload.get("metrics") or {}
        rows.append(
            {
                "tool": str(payload.get("tool") or path.parent.name),
                "status": str(payload.get("status") or "unknown"),
                "n_scored_cells": _int_or_none(metrics.get("n_scored_cells")),
                "n_predicted_doublets": _int_or_none(metrics.get("n_predicted_doublets")),
                "predicted_doublet_rate": _float_or_none(metrics.get("predicted_doublet_rate")),
                "median_doublet_score": _float_or_none(metrics.get("median_doublet_score")),
                "contamination_fraction": _float_or_none(metrics.get("contamination_fraction")),
                "fraction_counts_removed": _float_or_none(metrics.get("fraction_counts_removed")),
                "called_cell_rate": _float_or_none(metrics.get("called_cell_rate")),
                "median_total_counts": _float_or_none(metrics.get("median_total_counts")),
                "relative_path": _relative(root, path),
            }
        )
    rows.sort(key=lambda row: row["tool"])
    return {
        "schema_version": SCHEMA_VERSION,
        "function": "quality_control",
        "smoke_root": _relative(root, smoke_root),
        "summary": {
            "tool_count": len(rows),
            "passed_count": sum(1 for row in rows if row["status"] == "passed"),
            "metric_row_count": len(rows),
            "doublet_metric_tools": [
                row["tool"] for row in rows if row["predicted_doublet_rate"] is not None
            ],
        },
        "claim_boundary": (
            "Bounded real-data Agent QC output metric summary; not a doublet/empty-droplet "
            "ground-truth leaderboard."
        ),
        "rows": rows,
    }


def write_outputs(payload: dict[str, Any], *, out_json: Path, out_csv: Path, out_md: Path) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in payload["rows"]:
            writer.writerow({field: row.get(field) for field in CSV_FIELDS})

    lines = [
        "# QC Full70 Metric Summary",
        "",
        payload["claim_boundary"],
        "",
        "## Summary",
        "",
        f"- tool count: `{payload['summary']['tool_count']}`",
        f"- passed count: `{payload['summary']['passed_count']}`",
        f"- metric rows: `{payload['summary']['metric_row_count']}`",
        f"- doublet metric tools: `{', '.join(payload['summary']['doublet_metric_tools'])}`",
        "",
        "## Rows",
        "",
        "| tool | status | scored cells | doublets | doublet rate | contamination | counts removed | called cell rate | artifact |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in payload["rows"]:
        lines.append(
            "| `{tool}` | `{status}` | {cells} | {doublets} | {rate} | {contam} | {removed} | {called} | `{artifact}` |".format(
                tool=row["tool"],
                status=row["status"],
                cells=_fmt(row.get("n_scored_cells")),
                doublets=_fmt(row.get("n_predicted_doublets")),
                rate=_fmt(row.get("predicted_doublet_rate")),
                contam=_fmt(row.get("contamination_fraction")),
                removed=_fmt(row.get("fraction_counts_removed")),
                called=_fmt(row.get("called_cell_rate")),
                artifact=row["relative_path"],
            )
        )
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_or_none(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6f}"
    if value is None:
        return ""
    return str(value)


def _relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--smoke-root", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    args = parser.parse_args()

    payload = build_qc_full70_metric_summary(args.smoke_root, root=args.root)
    write_outputs(payload, out_json=args.out_json, out_csv=args.out_csv, out_md=args.out_md)
    print(
        "tools={tool_count} passed={passed_count} metric_rows={metric_row_count}".format(
            **payload["summary"]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
