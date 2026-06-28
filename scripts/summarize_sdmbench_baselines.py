#!/usr/bin/env python3
"""Summarize SDMBench Data ID 1-34 external baseline targets.

The input target matrix is generated from official SDMBench raw source data.
This script aggregates repeated runs by dataset / method / metric, then builds
dataset-level leaderboards for practical benchmark planning.
"""

from __future__ import annotations

import csv
import statistics
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IN_TARGETS = ROOT / "docs/benchmark_target_matrices/sdmbench_data1_34_targets.csv"
OUT_DIR = ROOT / "docs/benchmark_target_matrices"
METHOD_SUMMARY_OUT = OUT_DIR / "sdmbench_data1_34_method_summary.csv"
METRIC_LEADERS_OUT = OUT_DIR / "sdmbench_data1_34_metric_leaders.csv"
DATASET_LEADERBOARD_OUT = OUT_DIR / "sdmbench_data1_34_dataset_leaderboard.csv"
SUMMARY_MD_OUT = OUT_DIR / "SDMBENCH_BASELINE_SUMMARY_20260530.md"

METRICS = [
    "NMI",
    "HOM",
    "COM",
    "CHAOS",
    "PAS",
    "ASW",
    "MoranI",
    "GearyC",
    "time",
    "memory",
]

METRIC_GROUP = {
    "NMI": "accuracy",
    "HOM": "accuracy",
    "COM": "accuracy",
    "CHAOS": "continuity",
    "PAS": "continuity",
    "ASW": "continuity",
    "MoranI": "marker",
    "GearyC": "marker",
    "time": "scalability",
    "memory": "scalability",
}

GROUPS = ["accuracy", "continuity", "marker", "scalability"]

METRIC_DIRECTION = {
    "NMI": "higher_better",
    "HOM": "higher_better",
    "COM": "higher_better",
    "CHAOS": "lower_better",
    "PAS": "lower_better",
    "ASW": "higher_better",
    "MoranI": "higher_better",
    "GearyC": "lower_better",
    "time": "lower_better",
    "memory": "lower_better",
}


def load_targets() -> list[dict[str, str]]:
    with IN_TARGETS.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise RuntimeError(f"No rows found in {IN_TARGETS}")
    return rows


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def fmt(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.6g}"


def average_ranks(items: list[tuple[str, float]], higher_better: bool) -> dict[str, float]:
    """Return average 1-based ranks, with tied values sharing mean rank."""
    items = sorted(items, key=lambda item: item[1], reverse=higher_better)
    ranks: dict[str, float] = {}
    start = 0
    while start < len(items):
        end = start + 1
        while end < len(items) and items[end][1] == items[start][1]:
            end += 1
        rank = ((start + 1) + end) / 2
        for method, _ in items[start:end]:
            ranks[method] = rank
        start = end
    return ranks


def build_method_summary(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], dict]:
    values: dict[tuple[str, str, str, str], list[float]] = defaultdict(list)
    meta_by_data: dict[tuple[str, str], dict[str, str]] = {}
    source_dataset_by_data: dict[tuple[str, str], str] = {}
    technology_by_data: dict[tuple[str, str], str] = {}

    for row in rows:
        data_key = (row["manifest_data_id"], row["manifest_data_name"])
        method = row["method"]
        metric = row["metric"]
        values[(data_key[0], data_key[1], method, metric)].append(float(row["value"]))
        meta_by_data[data_key] = row
        source_dataset_by_data[data_key] = row["source_data_dataset_id"]
        technology_by_data[data_key] = row["technology"]

    methods_by_data: dict[tuple[str, str], set[str]] = defaultdict(set)
    for data_id, data_name, method, _metric in values:
        methods_by_data[(data_id, data_name)].add(method)

    metric_stats: dict[tuple[str, str, str, str], dict[str, float | int]] = {}
    for key, vals in values.items():
        metric_stats[key] = {
            "mean": mean(vals),
            "median": statistics.median(vals),
            "n": len(vals),
        }

    metric_ranks: dict[tuple[str, str, str, str], float] = {}
    for data_key, methods in methods_by_data.items():
        data_id, data_name = data_key
        for metric in METRICS:
            items = []
            for method in methods:
                stat = metric_stats.get((data_id, data_name, method, metric))
                if stat:
                    items.append((method, float(stat["mean"])))
            ranks = average_ranks(items, METRIC_DIRECTION[metric] == "higher_better")
            for method, rank in ranks.items():
                metric_ranks[(data_id, data_name, method, metric)] = rank

    method_rows: list[dict[str, str]] = []
    for data_key in sorted(methods_by_data, key=lambda item: int(item[0])):
        data_id, data_name = data_key
        for method in sorted(methods_by_data[data_key]):
            out = {
                "manifest_data_id": data_id,
                "manifest_data_name": data_name,
                "source_data_dataset_id": source_dataset_by_data[data_key],
                "technology": technology_by_data[data_key],
                "method": method,
            }
            all_ranks = []
            group_ranks: dict[str, list[float]] = defaultdict(list)
            for metric in METRICS:
                stat = metric_stats.get((data_id, data_name, method, metric))
                if stat:
                    rank = metric_ranks[(data_id, data_name, method, metric)]
                    out[f"mean_{metric}"] = fmt(float(stat["mean"]))
                    out[f"median_{metric}"] = fmt(float(stat["median"]))
                    out[f"n_{metric}"] = str(stat["n"])
                    out[f"rank_{metric}"] = fmt(rank)
                    all_ranks.append(rank)
                    group_ranks[METRIC_GROUP[metric]].append(rank)
                else:
                    out[f"mean_{metric}"] = ""
                    out[f"median_{metric}"] = ""
                    out[f"n_{metric}"] = "0"
                    out[f"rank_{metric}"] = ""
            for group in GROUPS:
                ranks = group_ranks.get(group, [])
                out[f"{group}_avg_rank"] = fmt(mean(ranks)) if ranks else ""
            out["overall_avg_rank_10m"] = fmt(mean(all_ranks)) if all_ranks else ""
            out["metrics_covered"] = str(len(all_ranks))
            method_rows.append(out)

    context = {
        "meta_by_data": meta_by_data,
        "methods_by_data": methods_by_data,
        "metric_stats": metric_stats,
        "metric_ranks": metric_ranks,
        "source_dataset_by_data": source_dataset_by_data,
        "technology_by_data": technology_by_data,
    }
    return method_rows, context


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def row_float(row: dict[str, str], key: str) -> float:
    value = row.get(key, "")
    if value == "":
        return float("inf")
    return float(value)


def build_metric_leaders(method_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    rows_by_data: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in method_rows:
        rows_by_data[(row["manifest_data_id"], row["manifest_data_name"])].append(row)

    leaders = []
    for data_key in sorted(rows_by_data, key=lambda item: int(item[0])):
        candidates = rows_by_data[data_key]
        for metric in METRICS:
            ranked = sorted(candidates, key=lambda row: row_float(row, f"rank_{metric}"))
            best = ranked[0]
            runner_up = ranked[1] if len(ranked) > 1 else None
            leaders.append(
                {
                    "manifest_data_id": best["manifest_data_id"],
                    "manifest_data_name": best["manifest_data_name"],
                    "source_data_dataset_id": best["source_data_dataset_id"],
                    "technology": best["technology"],
                    "metric": metric,
                    "metric_group": METRIC_GROUP[metric],
                    "metric_direction": METRIC_DIRECTION[metric],
                    "best_method": best["method"],
                    "best_mean_value": best[f"mean_{metric}"],
                    "best_median_value": best[f"median_{metric}"],
                    "best_rank": best[f"rank_{metric}"],
                    "runner_up_method": runner_up["method"] if runner_up else "",
                    "runner_up_mean_value": runner_up[f"mean_{metric}"] if runner_up else "",
                    "methods_compared": str(len(candidates)),
                }
            )
    return leaders


def build_dataset_leaderboard(method_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    rows_by_data: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in method_rows:
        rows_by_data[(row["manifest_data_id"], row["manifest_data_name"])].append(row)

    out = []
    for data_key in sorted(rows_by_data, key=lambda item: int(item[0])):
        rows = rows_by_data[data_key]
        overall = sorted(rows, key=lambda row: row_float(row, "overall_avg_rank_10m"))
        nmi = sorted(rows, key=lambda row: row_float(row, "rank_NMI"))
        accuracy = sorted(rows, key=lambda row: row_float(row, "accuracy_avg_rank"))
        continuity = sorted(rows, key=lambda row: row_float(row, "continuity_avg_rank"))
        marker = sorted(rows, key=lambda row: row_float(row, "marker_avg_rank"))
        scalability = sorted(rows, key=lambda row: row_float(row, "scalability_avg_rank"))

        def top5(key: str) -> str:
            return "; ".join(
                f"{idx + 1}:{row['method']}({row[key]})"
                for idx, row in enumerate(sorted(rows, key=lambda row: row_float(row, key))[:5])
            )

        best = overall[0]
        best_nmi = nmi[0]
        out.append(
            {
                "manifest_data_id": best["manifest_data_id"],
                "manifest_data_name": best["manifest_data_name"],
                "source_data_dataset_id": best["source_data_dataset_id"],
                "technology": best["technology"],
                "methods_compared": str(len(rows)),
                "primary_nmi_best_method": best_nmi["method"],
                "primary_nmi_best_mean": best_nmi["mean_NMI"],
                "primary_nmi_best_rank": best_nmi["rank_NMI"],
                "overall_best_method": best["method"],
                "overall_best_avg_rank_10m": best["overall_avg_rank_10m"],
                "accuracy_best_method": accuracy[0]["method"],
                "accuracy_best_avg_rank": accuracy[0]["accuracy_avg_rank"],
                "continuity_best_method": continuity[0]["method"],
                "continuity_best_avg_rank": continuity[0]["continuity_avg_rank"],
                "marker_best_method": marker[0]["method"],
                "marker_best_avg_rank": marker[0]["marker_avg_rank"],
                "scalability_best_method": scalability[0]["method"],
                "scalability_best_avg_rank": scalability[0]["scalability_avg_rank"],
                "overall_top5_methods": top5("overall_avg_rank_10m"),
                "nmi_top5_methods": top5("rank_NMI"),
            }
        )
    return out


def write_summary_md(
    method_rows: list[dict[str, str]],
    metric_leaders: list[dict[str, str]],
    dataset_leaderboard: list[dict[str, str]],
) -> None:
    method_count = Counter()
    for row in dataset_leaderboard:
        method_count[row["overall_best_method"]] += 1
    nmi_count = Counter(row["primary_nmi_best_method"] for row in dataset_leaderboard)
    metric_leader_count = Counter(row["best_method"] for row in metric_leaders)

    lines = [
        "# SDMBench Baseline Summary - 2026-05-30",
        "",
        "Derived from `sdmbench_data1_34_targets.csv` to answer: for each SDMBench Data ID 1-34, which external published baseline to beat, and the default top-5 tool candidates.",
        "",
        "## Outputs",
        "",
        f"- `{METHOD_SUMMARY_OUT.relative_to(ROOT)}`: per Data ID x method, the 10-metric mean, median, and rank.",
        f"- `{METRIC_LEADERS_OUT.relative_to(ROOT)}`: per Data ID x metric, the leading method and value.",
        f"- `{DATASET_LEADERBOARD_OUT.relative_to(ROOT)}`: per Data ID, the NMI leader, 10-metric overall leader, and top-5 candidates.",
        "",
        "## Computation conventions",
        "",
        "- Input uses only the `raw_source_data` target matrix generated from the official SDMBench raw source data.",
        "- Multiple replicates for the same Data ID / method / metric are averaged first; the best replicate is not used, to avoid cherry-picking.",
        "- `NMI,HOM,COM,ASW,MoranI` are ranked higher-is-better; `CHAOS,PAS,GearyC,time,memory` are ranked lower-is-better.",
        "- `primary_nmi_best_mean` is the most direct external accuracy target; `overall_avg_rank_10m` is the average rank across the 10 main metrics, used mainly to pick the default top-5 tool candidates.",
        "- This is a benchmark planning table derived from the official source data; it is not the single official overall ranking from the SDMBench paper.",
        "",
        "## Overview",
        "",
        f"- Data ID coverage: {len(dataset_leaderboard)} / 34",
        f"- Method summary rows: {len(method_rows)}",
        f"- Metric leader rows: {len(metric_leaders)}",
        f"- 10-metric overall leader frequency: {', '.join(f'{k}={v}' for k, v in method_count.most_common())}",
        f"- NMI leader frequency: {', '.join(f'{k}={v}' for k, v in nmi_count.most_common())}",
        f"- Single-metric leader total frequency: {', '.join(f'{k}={v}' for k, v in metric_leader_count.most_common())}",
        "",
        "## Per-dataset baseline target",
        "",
        "| Data ID | Data name | Technology | NMI target | NMI value | 10m overall leader | Overall avg rank | Default top-5 by 10m rank |",
        "|---:|---|---|---|---:|---|---:|---|",
    ]
    for row in dataset_leaderboard:
        lines.append(
            "| {manifest_data_id} | {manifest_data_name} | {technology} | "
            "{primary_nmi_best_method} | {primary_nmi_best_mean} | "
            "{overall_best_method} | {overall_best_avg_rank_10m} | {overall_top5_methods} |".format(
                **row
            )
        )

    lines += [
        "",
        "## Usage recommendations",
        "",
        "1. When comparing against the main tables of published papers, first use each Data ID's `primary_nmi_best_mean` as the accuracy baseline target; also report supplementary metrics such as `HOM/COM` to avoid a single-metric narrative.",
        "2. For the agent's default `n=5` tool candidates, prefer `overall_top5_methods`, since it jointly considers accuracy, continuity, marker, and scalability.",
        "3. If the goal is purely chasing clustering accuracy, refer to `nmi_top5_methods` or the NMI/HOM/COM rows of `sdmbench_data1_34_metric_leaders.csv`.",
        "4. When our agent's results are later written into comparison tables, always separately note the run environment, replicate convention, and whether GT was used to select the best; GT may be used only for benchmark evaluation, never for the agent's internal prior model selection.",
    ]

    SUMMARY_MD_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    rows = load_targets()
    if {row["value_type"] for row in rows} != {"raw_source_data"}:
        raise RuntimeError("Expected only raw_source_data rows in target matrix")

    method_rows, _context = build_method_summary(rows)
    metric_leaders = build_metric_leaders(method_rows)
    dataset_leaderboard = build_dataset_leaderboard(method_rows)

    method_fields = [
        "manifest_data_id",
        "manifest_data_name",
        "source_data_dataset_id",
        "technology",
        "method",
    ]
    for metric in METRICS:
        method_fields += [
            f"mean_{metric}",
            f"median_{metric}",
            f"n_{metric}",
            f"rank_{metric}",
        ]
    method_fields += [
        "accuracy_avg_rank",
        "continuity_avg_rank",
        "marker_avg_rank",
        "scalability_avg_rank",
        "overall_avg_rank_10m",
        "metrics_covered",
    ]

    metric_leader_fields = [
        "manifest_data_id",
        "manifest_data_name",
        "source_data_dataset_id",
        "technology",
        "metric",
        "metric_group",
        "metric_direction",
        "best_method",
        "best_mean_value",
        "best_median_value",
        "best_rank",
        "runner_up_method",
        "runner_up_mean_value",
        "methods_compared",
    ]

    dataset_fields = [
        "manifest_data_id",
        "manifest_data_name",
        "source_data_dataset_id",
        "technology",
        "methods_compared",
        "primary_nmi_best_method",
        "primary_nmi_best_mean",
        "primary_nmi_best_rank",
        "overall_best_method",
        "overall_best_avg_rank_10m",
        "accuracy_best_method",
        "accuracy_best_avg_rank",
        "continuity_best_method",
        "continuity_best_avg_rank",
        "marker_best_method",
        "marker_best_avg_rank",
        "scalability_best_method",
        "scalability_best_avg_rank",
        "overall_top5_methods",
        "nmi_top5_methods",
    ]

    write_csv(METHOD_SUMMARY_OUT, method_rows, method_fields)
    write_csv(METRIC_LEADERS_OUT, metric_leaders, metric_leader_fields)
    write_csv(DATASET_LEADERBOARD_OUT, dataset_leaderboard, dataset_fields)
    write_summary_md(method_rows, metric_leaders, dataset_leaderboard)

    print(f"Wrote {METHOD_SUMMARY_OUT.relative_to(ROOT)}")
    print(f"Wrote {METRIC_LEADERS_OUT.relative_to(ROOT)}")
    print(f"Wrote {DATASET_LEADERBOARD_OUT.relative_to(ROOT)}")
    print(f"Wrote {SUMMARY_MD_OUT.relative_to(ROOT)}")
    print(f"Dataset leaderboards: {len(dataset_leaderboard)}/34")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
