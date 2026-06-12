#!/usr/bin/env python3
"""Build dataset/metric leaderboard summaries from Core8 target rows."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


TARGET_ROOT = Path("data/datasets/targets")
FUNCTION_TARGET_CSVS = [
    TARGET_ROOT / "cell_communication/cell_communication_target_to_beat.csv",
    TARGET_ROOT / "cell_type_annotation/cell_type_annotation_target_to_beat.csv",
    TARGET_ROOT / "deconvolution/deconvolution_target_to_beat.csv",
    TARGET_ROOT / "gene_regulatory_network/gene_regulatory_network_target_to_beat.csv",
    TARGET_ROOT / "pathway_enrichment/pathway_enrichment_target_to_beat.csv",
    TARGET_ROOT / "quality_control/quality_control_target_to_beat.csv",
    TARGET_ROOT / "sdd/sdd_target_to_beat.csv",
    TARGET_ROOT / "svg/svg_target_to_beat.csv",
]
OUT_PREFIX = TARGET_ROOT / "function_leaderboard_summary"

NON_DIRECT_STATUSES = {
    "no_clean_leaderboard_yet",
    "not_direct_dataset_leaderboard",
    "target_definition_pending",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_target_rows(paths: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for path in paths:
        rows.extend(read_csv(path))
    return rows


def parse_float(value: Any) -> float | None:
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


def sort_rows_by_value(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    direction = rows[0].get("direction", "")

    def key(row: dict[str, str]) -> tuple[int, float, str]:
        value = parse_float(row.get("target_value"))
        if value is not None and direction == "higher":
            return (0, -value, row.get("best_method", ""))
        if value is not None and direction == "lower":
            return (0, value, row.get("best_method", ""))
        return (1, 0.0, row.get("best_method", ""))

    return sorted(rows, key=key)


def sort_rows_by_paper_rank(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    def key(row: dict[str, str]) -> tuple[int, float, str]:
        rank = parse_float(row.get("rank"))
        if rank is None:
            return (1, 0.0, row.get("best_method", ""))
        return (0, rank, row.get("best_method", ""))

    return sorted(rows, key=key)


def best_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    numeric_rows = [row for row in rows if parse_float(row.get("target_value")) is not None]
    if not numeric_rows:
        return sort_rows_by_value(rows)[:1]
    direction = rows[0].get("direction", "")
    values = [parse_float(row["target_value"]) for row in numeric_rows]
    assert all(value is not None for value in values)
    if direction == "lower":
        best_value = min(values)  # type: ignore[arg-type]
    else:
        best_value = max(values)  # type: ignore[arg-type]
    return [
        row
        for row in numeric_rows
        if abs(float(row["target_value"]) - float(best_value)) <= 1e-12
    ]


def comparison_use(rows: list[dict[str, str]]) -> str:
    statuses = {row.get("comparison_status", "") for row in rows}
    if statuses <= NON_DIRECT_STATUSES:
        return "not_direct_leaderboard"
    if all(not row.get("target_value", "").strip() for row in rows):
        return "source_backed_text_or_range"
    if statuses == {"headline_reference"}:
        return "headline_reference"
    if "headline_reference" in statuses:
        return "mixed_with_headline_reference"
    if "bounded_baseline_target" in statuses:
        return "bounded_baseline"
    if "paper_baseline_target_new_output_scoring_requires_gt" in statuses:
        return "paper_baseline_new_output_scoring_requires_gt"
    if "paper_leaderboard_target_scoring_pending" in statuses:
        return "paper_leaderboard_agent_scoring_pending"
    if "paper_table_target_per_method_dataset" in statuses or "paper_table_mean_target" in statuses:
        return "paper_table_leaderboard"
    if "definition_check_required" in statuses:
        return "numeric_target_definition_check_required"
    if "ari_only_target" in statuses:
        return "ari_only_numeric_target"
    if "ready" in statuses or "separate_axis" in statuses:
        return "ready_or_separate_axis_numeric_target"
    return ";".join(sorted(statuses))


def format_entry(row: dict[str, str]) -> str:
    method = row.get("best_method", "") or "NA"
    value = row.get("target_value") or row.get("target_value_text") or "NA"
    rank = row.get("rank", "")
    if rank:
        return f"{rank}:{method}={value}"
    return f"{method}={value}"


def summarize_group(rows: list[dict[str, str]]) -> dict[str, Any]:
    value_sorted_rows = sort_rows_by_value(rows)
    paper_rank_sorted_rows = sort_rows_by_paper_rank(rows)
    best = best_rows(rows)
    numeric_count = sum(1 for row in rows if row.get("target_value", "").strip())
    top_values = sorted({row.get("target_value", "") or row.get("target_value_text", "") for row in best})
    top_ranks = sorted({row.get("rank", "") for row in best if row.get("rank", "")})
    return {
        "schema_version": "core8_dataset_metric_leaderboard_summary.v1",
        "function": rows[0]["function"],
        "benchmark": rows[0]["benchmark"],
        "paper_or_source": rows[0]["paper_or_source"],
        "dataset_scope": rows[0]["dataset_scope"],
        "dataset_id": rows[0]["dataset_id"],
        "metric": rows[0]["metric"],
        "direction": rows[0]["direction"],
        "comparison_use": comparison_use(rows),
        "comparison_statuses": ";".join(sorted({row["comparison_status"] for row in rows})),
        "source_files": ";".join(sorted({row["source_file"] for row in rows})),
        "source_tables": ";".join(sorted({row["source_table_or_figure"] for row in rows})),
        "target_row_count": len(rows),
        "numeric_row_count": numeric_count,
        "method_count": len({row.get("best_method", "") for row in rows if row.get("best_method", "")}),
        "top_methods": ";".join(row.get("best_method", "") or "NA" for row in best),
        "top_value": ";".join(top_values),
        "top_rank": ";".join(top_ranks),
        "value_leaderboard": " | ".join(format_entry(row) for row in value_sorted_rows),
        "paper_rank_leaderboard": " | ".join(format_entry(row) for row in paper_rank_sorted_rows),
    }


def build_summary(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str, str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        key = (
            row["function"],
            row["benchmark"],
            row["paper_or_source"],
            row["dataset_scope"],
            row["dataset_id"],
            row["metric"],
        )
        groups[key].append(row)
    return [summarize_group(group_rows) for _, group_rows in sorted(groups.items())]


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fields = [
        "schema_version",
        "function",
        "benchmark",
        "paper_or_source",
        "dataset_scope",
        "dataset_id",
        "metric",
        "direction",
        "comparison_use",
        "comparison_statuses",
        "source_files",
        "source_tables",
        "target_row_count",
        "numeric_row_count",
        "method_count",
        "top_methods",
        "top_value",
        "top_rank",
        "value_leaderboard",
        "paper_rank_leaderboard",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path: Path, rows: list[dict[str, Any]]) -> None:
    by_function = Counter(row["function"] for row in rows)
    direct_by_function = Counter(
        row["function"]
        for row in rows
        if row["comparison_use"] not in {"not_direct_leaderboard", "source_backed_text_or_range"}
    )
    lines = [
        "# Core8 Dataset-Metric Leaderboard Summary",
        "",
        "Scope: one row per function / benchmark / dataset / metric group. Built from canonical target rows, not Agent outputs.",
        "",
        "Read `value_leaderboard` as the exact dataset/metric ranking sorted by `target_value` and `direction`.",
        "`paper_rank_leaderboard` preserves the paper/source `rank` column when present; for CCI, that rank can differ from the value-sorted order on an individual slice.",
        "Rows marked `not_direct_leaderboard` or `source_backed_text_or_range` are source-backed references, not direct numeric targets to claim as wins.",
        "",
        "## Function Counts",
        "",
        "| function | dataset-metric groups | direct/numeric groups |",
        "|---|---:|---:|",
    ]
    for function in sorted(by_function):
        lines.append(f"| `{function}` | {by_function[function]} | {direct_by_function[function]} |")

    lines.extend(
        [
            "",
            "## Dataset-Metric Leaderboards",
            "",
            "| function | benchmark | dataset_scope | dataset_id | metric | direction | use | rows | top | value leaderboard | paper rank leaderboard |",
            "|---|---|---|---|---|---|---|---:|---|---|---|",
        ]
    )
    for row in rows:
        top = f"{row['top_methods']}={row['top_value']}"
        value_leaderboard = str(row["value_leaderboard"])
        if len(value_leaderboard) > 360:
            value_leaderboard = value_leaderboard[:357] + "..."
        value_leaderboard = value_leaderboard.replace(" | ", "<br>")
        paper_rank_leaderboard = str(row["paper_rank_leaderboard"])
        if len(paper_rank_leaderboard) > 260:
            paper_rank_leaderboard = paper_rank_leaderboard[:257] + "..."
        paper_rank_leaderboard = paper_rank_leaderboard.replace(" | ", "<br>")
        lines.append(
            "| `{function}` | `{benchmark}` | `{dataset_scope}` | `{dataset_id}` | `{metric}` | `{direction}` | `{use}` | {count} | {top} | {value_leaderboard} | {paper_rank_leaderboard} |".format(
                function=row["function"],
                benchmark=row["benchmark"],
                dataset_scope=row["dataset_scope"],
                dataset_id=row["dataset_id"],
                metric=row["metric"],
                direction=row["direction"],
                use=row["comparison_use"],
                count=row["target_row_count"],
                top=top,
                value_leaderboard=value_leaderboard,
                paper_rank_leaderboard=paper_rank_leaderboard,
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target-csv",
        type=Path,
        action="append",
        dest="target_csvs",
        help="Target CSV to include. May be supplied more than once. Defaults to all function target CSVs.",
    )
    parser.add_argument("--out-prefix", type=Path, default=OUT_PREFIX)
    args = parser.parse_args()

    target_csvs = args.target_csvs or FUNCTION_TARGET_CSVS
    rows = read_target_rows(target_csvs)
    summary = build_summary(rows)
    output_csv = Path(f"{args.out_prefix}.csv")
    output_json = Path(f"{args.out_prefix}.json")
    output_md = Path(f"{args.out_prefix}.md")

    write_csv(output_csv, summary)
    payload = {
        "schema_version": "core8_dataset_metric_leaderboard_summary.v1",
        "source_target_csvs": [path.as_posix() for path in target_csvs],
        "row_count": len(summary),
        "function_counts": dict(Counter(row["function"] for row in summary)),
        "comparison_use_counts": dict(Counter(row["comparison_use"] for row in summary)),
        "rows": summary,
    }
    output_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown(output_md, summary)

    print(output_csv)
    print(output_json)
    print(output_md)
    print(f"summary_rows={len(summary)}")
    print(dict(Counter(row["function"] for row in summary)))
    print(dict(Counter(row["comparison_use"] for row in summary)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
