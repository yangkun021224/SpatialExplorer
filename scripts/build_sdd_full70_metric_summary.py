#!/usr/bin/env python3
"""Summarize SDD metrics from fresh Core7/Full70 Agent contracts."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "sdd_full70_metric_summary.v1"
CSV_FIELDS = [
    "rank_by_ari",
    "tool",
    "status",
    "ari",
    "nmi",
    "pas",
    "n_domains",
    "n_clusters_actual",
    "metrics_claim",
    "relative_path",
]


def build_sdd_full70_metric_summary(smoke_root: Path, *, root: Path = Path(".")) -> dict[str, Any]:
    smoke_root = Path(smoke_root)
    if not smoke_root.is_absolute():
        smoke_root = root / smoke_root
    rows = []
    for path in sorted((smoke_root / "spatial_domain_detection").glob("*/agent_function_result_contract.v1.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        metrics = payload.get("metrics") or {}
        rows.append(
            {
                "tool": str(payload.get("tool") or path.parent.name),
                "status": str(payload.get("status") or "unknown"),
                "ari": _float_or_none(metrics.get("ari")),
                "nmi": _float_or_none(metrics.get("nmi")),
                "pas": _float_or_none(metrics.get("pas")),
                "n_domains": _int_or_none(metrics.get("n_domains")),
                "n_clusters_actual": _int_or_none(metrics.get("n_clusters_actual")),
                "metrics_claim": str(metrics.get("metrics_claim") or ""),
                "relative_path": _relative(root, path),
            }
        )
    rows.sort(key=lambda row: (row["ari"] is None, -(row["ari"] or -999.0), row["tool"]))
    for idx, row in enumerate(rows, start=1):
        row["rank_by_ari"] = idx if row["ari"] is not None else None

    passed_rows = [row for row in rows if row["status"] == "passed"]
    metric_rows = [row for row in rows if row["ari"] is not None]
    return {
        "schema_version": SCHEMA_VERSION,
        "function": "spatial_domain_detection",
        "smoke_root": _relative(root, smoke_root),
        "summary": {
            "tool_count": len(rows),
            "passed_count": len(passed_rows),
            "metric_row_count": len(metric_rows),
            "best_by_ari": metric_rows[0] if metric_rows else None,
            "best_by_nmi": max(metric_rows, key=lambda row: row["nmi"] if row["nmi"] is not None else -999.0)
            if metric_rows
            else None,
            "best_by_pas": min(
                [row for row in metric_rows if row["pas"] is not None],
                key=lambda row: row["pas"],
            )
            if any(row["pas"] is not None for row in metric_rows)
            else None,
        },
        "claim_boundary": (
            "Bounded real-data Agent output metric summary from retained Full70 SDD contracts; "
            "not a full paper-aligned SDD leaderboard."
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
        "# SDD Full70 Metric Summary",
        "",
        payload["claim_boundary"],
        "",
        "## Summary",
        "",
        f"- tool count: `{payload['summary']['tool_count']}`",
        f"- passed count: `{payload['summary']['passed_count']}`",
        f"- metric rows: `{payload['summary']['metric_row_count']}`",
    ]
    for label, key in (("best ARI", "best_by_ari"), ("best NMI", "best_by_nmi"), ("best PAS", "best_by_pas")):
        row = payload["summary"].get(key)
        if row:
            metric = "ari" if key == "best_by_ari" else "nmi" if key == "best_by_nmi" else "pas"
            lines.append(f"- {label}: `{row['tool']}` `{_fmt(row[metric])}`")
    lines.extend(
        [
            "",
            "## Ranked By ARI",
            "",
            "| rank | tool | status | ARI | NMI | PAS | metric claim | artifact |",
            "|---:|---|---|---:|---:|---:|---|---|",
        ]
    )
    for row in payload["rows"]:
        lines.append(
            "| {rank} | `{tool}` | `{status}` | {ari} | {nmi} | {pas} | `{claim}` | `{artifact}` |".format(
                rank=row.get("rank_by_ari") or "",
                tool=row["tool"],
                status=row["status"],
                ari=_fmt(row.get("ari")),
                nmi=_fmt(row.get("nmi")),
                pas=_fmt(row.get("pas")),
                claim=row.get("metrics_claim", ""),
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

    payload = build_sdd_full70_metric_summary(args.smoke_root, root=args.root)
    write_outputs(payload, out_json=args.out_json, out_csv=args.out_csv, out_md=args.out_md)
    print(
        "tools={tool_count} passed={passed_count} metric_rows={metric_row_count}".format(
            **payload["summary"]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
