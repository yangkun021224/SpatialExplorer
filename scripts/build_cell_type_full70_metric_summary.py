#!/usr/bin/env python3
"""Summarize cell-type metrics from fresh Full70 Agent contracts."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "cell_type_full70_metric_summary.v1"
CSV_FIELDS = [
    "rank_by_accuracy",
    "tool",
    "status",
    "accuracy",
    "macro_f1",
    "weighted_f1",
    "n_joined_cells",
    "metrics_path",
    "contract_path",
]


def build_cell_type_full70_metric_summary(smoke_root: Path, *, root: Path = Path(".")) -> dict[str, Any]:
    smoke_root = Path(smoke_root)
    if not smoke_root.is_absolute():
        smoke_root = root / smoke_root
    rows = []
    for metrics_path in sorted((smoke_root / "cell_type_annotation").glob("*/*_cell_type_metrics.v1.json")):
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        tool = str(metrics.get("tool") or metrics_path.parent.name)
        contract_path = metrics_path.parent / "agent_function_result_contract.v1.json"
        status = "unknown"
        if contract_path.exists():
            contract = json.loads(contract_path.read_text(encoding="utf-8"))
            status = str(contract.get("status") or "unknown")
        rows.append(
            {
                "tool": tool,
                "status": status,
                "accuracy": _float_or_none(metrics.get("accuracy")),
                "macro_f1": _float_or_none(metrics.get("macro_f1")),
                "weighted_f1": _float_or_none(metrics.get("weighted_f1")),
                "n_joined_cells": _int_or_none(metrics.get("n_joined_cells")),
                "metrics_path": _relative(root, metrics_path),
                "contract_path": _relative(root, contract_path) if contract_path.exists() else "",
            }
        )
    rows.sort(key=lambda row: (row["accuracy"] is None, -(row["accuracy"] or -999.0), row["tool"]))
    for idx, row in enumerate(rows, start=1):
        row["rank_by_accuracy"] = idx if row["accuracy"] is not None else None

    metric_rows = [row for row in rows if row["accuracy"] is not None]
    return {
        "schema_version": SCHEMA_VERSION,
        "function": "cell_type_annotation",
        "smoke_root": _relative(root, smoke_root),
        "summary": {
            "tool_count": len(rows),
            "passed_count": sum(1 for row in rows if row["status"] == "passed"),
            "metric_row_count": len(metric_rows),
            "best_by_accuracy": metric_rows[0] if metric_rows else None,
            "best_by_macro_f1": max(
                metric_rows,
                key=lambda row: row["macro_f1"] if row["macro_f1"] is not None else -999.0,
            )
            if metric_rows
            else None,
            "best_by_weighted_f1": max(
                metric_rows,
                key=lambda row: row["weighted_f1"] if row["weighted_f1"] is not None else -999.0,
            )
            if metric_rows
            else None,
        },
        "claim_boundary": (
            "Bounded real-data Agent output metric summary from retained Full70 cell-type contracts; "
            "not a full paper-aligned cell-type annotation leaderboard."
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
        "# Cell Type Full70 Metric Summary",
        "",
        payload["claim_boundary"],
        "",
        "## Summary",
        "",
        f"- tool count: `{payload['summary']['tool_count']}`",
        f"- passed count: `{payload['summary']['passed_count']}`",
        f"- metric rows: `{payload['summary']['metric_row_count']}`",
    ]
    for label, key, metric in (
        ("best Accuracy", "best_by_accuracy", "accuracy"),
        ("best Macro F1", "best_by_macro_f1", "macro_f1"),
        ("best Weighted F1", "best_by_weighted_f1", "weighted_f1"),
    ):
        row = payload["summary"].get(key)
        if row:
            lines.append(f"- {label}: `{row['tool']}` `{_fmt(row[metric])}`")
    lines.extend(
        [
            "",
            "## Ranked By Accuracy",
            "",
            "| rank | tool | status | Accuracy | Macro F1 | Weighted F1 | metrics | contract |",
            "|---:|---|---|---:|---:|---:|---|---|",
        ]
    )
    for row in payload["rows"]:
        lines.append(
            "| {rank} | `{tool}` | `{status}` | {acc} | {macro} | {weighted} | `{metrics}` | `{contract}` |".format(
                rank=row.get("rank_by_accuracy") or "",
                tool=row["tool"],
                status=row["status"],
                acc=_fmt(row.get("accuracy")),
                macro=_fmt(row.get("macro_f1")),
                weighted=_fmt(row.get("weighted_f1")),
                metrics=row["metrics_path"],
                contract=row["contract_path"],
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

    payload = build_cell_type_full70_metric_summary(args.smoke_root, root=args.root)
    write_outputs(payload, out_json=args.out_json, out_csv=args.out_csv, out_md=args.out_md)
    print(
        "tools={tool_count} passed={passed_count} metric_rows={metric_row_count}".format(
            **payload["summary"]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
