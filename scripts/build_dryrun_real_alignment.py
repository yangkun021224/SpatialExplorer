#!/usr/bin/env python3
"""Align dry-run tool-selection rankings with representative real workflows."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPRESENTATIVE_CSV = (
    ROOT / "docs/validation_audits/representative_execution_table_20260602.csv"
)
DEFAULT_OUT_CSV = (
    ROOT / "docs/tool_strategy/dryrun_vs_representative_alignment_20260602.csv"
)
DEFAULT_OUT_MD = (
    ROOT / "docs/tool_strategy/DRYRUN_VS_REPRESENTATIVE_ALIGNMENT_20260602.md"
)
DEFAULT_REAL_PROFILE_OUT_CSV = (
    ROOT / "docs/tool_strategy/real_profile_dryrun_vs_representative_alignment_20260602.csv"
)
DEFAULT_REAL_PROFILE_OUT_MD = (
    ROOT / "docs/tool_strategy/REAL_PROFILE_DRYRUN_VS_REPRESENTATIVE_ALIGNMENT_20260602.md"
)


DRYRUN_REPORTS = {
    "sdmbench_09_151673": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_sdmbench_09_151673.json",
    "benchmarkst_mvc": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_benchmarkst_mvc.json",
    "istbench_starmap": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_istbench_starmap.json",
    "benchmarkst_mhypo_0_04": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_benchmarkst_mhypo_0_04.json",
}

REAL_PROFILE_DRYRUN_REPORTS = {
    "sdmbench_09_151673": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_sdmbench_09_151673.json",
    "benchmarkst_mvc": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json",
    "istbench_starmap": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_istbench_starmap.json",
    "benchmarkst_mhypo_0_04": ROOT / "docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mhypo_0_04.json",
}


FIELDS = [
    "dataset",
    "benchmark",
    "platform",
    "real_best_tool",
    "real_best_col",
    "real_best_ari",
    "real_best_nmi",
    "real_best_pas",
    "dryrun_top1_tool",
    "dryrun_top1_score",
    "dryrun_top3_tools",
    "top1_matches_real_best",
    "real_best_rank_in_dryrun",
    "interpretation",
]


def _tool_from_domain_col(column: str) -> str:
    for suffix in ("_domains", "_domain", "_labels"):
        if column.endswith(suffix):
            return column[: -len(suffix)]
    return column


def _read_real_rows(path: Path) -> dict[str, dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return {row["dataset"]: row for row in csv.DictReader(fh)}


def _read_dryrun_sdd(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        report = json.load(fh)
    for function_report in report["function_reports"]:
        if function_report["function"] == "spatial_domain_detection":
            return function_report["candidate_tools"]
    raise ValueError(f"missing spatial_domain_detection report in {path}")


def build_alignment_rows(
    representative_csv: Path | str = DEFAULT_REPRESENTATIVE_CSV,
    dryrun_reports: dict[str, Path] | None = None,
) -> list[dict[str, Any]]:
    real_rows = _read_real_rows(Path(representative_csv))
    reports = dryrun_reports or DRYRUN_REPORTS
    rows: list[dict[str, Any]] = []

    for dataset, report_path in reports.items():
        real = real_rows[dataset]
        candidates = _read_dryrun_sdd(report_path)
        dry_tools = [candidate["tool_id"] for candidate in candidates]
        real_best_tool = _tool_from_domain_col(real["best_domain_col"])
        rank = dry_tools.index(real_best_tool) + 1 if real_best_tool in dry_tools else None
        top1 = candidates[0]
        matches = top1["tool_id"] == real_best_tool
        if matches:
            interpretation = "aligned_top1"
        elif rank is not None and rank <= 3:
            interpretation = "aligned_top3_needs_weight_check"
        elif rank is not None:
            interpretation = "real_best_present_but_low_rank"
        else:
            interpretation = "real_best_missing_from_dryrun_candidates"

        rows.append(
            {
                "dataset": dataset,
                "benchmark": real["benchmark"],
                "platform": real["platform"],
                "real_best_tool": real_best_tool,
                "real_best_col": real["best_domain_col"],
                "real_best_ari": real["best_ari"],
                "real_best_nmi": real["best_nmi"],
                "real_best_pas": real["best_pas"],
                "dryrun_top1_tool": top1["tool_id"],
                "dryrun_top1_score": top1["selector_score"],
                "dryrun_top3_tools": ";".join(dry_tools[:3]),
                "top1_matches_real_best": matches,
                "real_best_rank_in_dryrun": rank if rank is not None else "",
                "interpretation": interpretation,
            }
        )

    return rows


def build_real_profile_alignment_rows(
    representative_csv: Path | str = DEFAULT_REPRESENTATIVE_CSV,
) -> list[dict[str, Any]]:
    return build_alignment_rows(
        representative_csv=representative_csv,
        dryrun_reports=REAL_PROFILE_DRYRUN_REPORTS,
    )


def write_csv(rows: list[dict[str, Any]], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def render_markdown(rows: list[dict[str, Any]]) -> str:
    match_count = sum(1 for row in rows if row["top1_matches_real_best"])
    lines = [
        "# Dry-run vs Representative Alignment",
        "",
        "Updated: 2026-06-02",
        "",
        "This audit compares profile-level dry-run SDD rankings against four guarded representative real workflows. It does not execute tools and does not change runtime selection.",
        "",
        "## Summary",
        "",
        f"- Rows: `{len(rows)}`",
        f"- Dry-run top1 matches representative best tool: `{match_count}/{len(rows)}`",
        "",
        "| dataset | platform | real best | dry-run top3 | match | ARI | NMI | PAS | interpretation |",
        "|---|---|---|---|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            "| `{dataset}` | {platform} | `{real_best_tool}` | `{dryrun_top3_tools}` | {top1_matches_real_best} | {real_best_ari} | {real_best_nmi} | {real_best_pas} | {interpretation} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- `aligned_top1` means the dry-run ranking chooses the same primary SDD tool as the representative real workflow.",
            "- This is a scoring sanity check, not proof that the score generalizes to all datasets.",
            "- Runtime Planner integration should still wait for dataset-derived profiles, LLM review boundaries, and result arbitration tests.",
            "",
            "CSV companion: `docs/tool_strategy/dryrun_vs_representative_alignment_20260602.csv`",
        ]
    )
    return "\n".join(lines) + "\n"


def render_real_profile_markdown(rows: list[dict[str, Any]]) -> str:
    text = render_markdown(rows)
    text = text.replace(
        "# Dry-run vs Representative Alignment",
        "# Real DataProfile Dry-run vs Representative Alignment",
        1,
    )
    text = text.replace(
        "This audit compares profile-level dry-run SDD rankings against four guarded representative real workflows. It does not execute tools and does not change runtime selection.",
        "This audit compares real DataProfiler-derived dry-run SDD rankings against four guarded representative real workflows. It does not execute tools and does not change runtime selection.",
        1,
    )
    text = text.replace(
        "CSV companion: `docs/tool_strategy/dryrun_vs_representative_alignment_20260602.csv`",
        "CSV companion: `docs/tool_strategy/real_profile_dryrun_vs_representative_alignment_20260602.csv`",
        1,
    )
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--representative-csv", type=Path, default=DEFAULT_REPRESENTATIVE_CSV)
    parser.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    parser.add_argument(
        "--real-profile-reports",
        action="store_true",
        help="Use reports generated from real DataProfiler JSON inputs.",
    )
    args = parser.parse_args()

    if args.real_profile_reports:
        rows = build_real_profile_alignment_rows(args.representative_csv)
        out_csv = args.out_csv if args.out_csv != DEFAULT_OUT_CSV else DEFAULT_REAL_PROFILE_OUT_CSV
        out_md = args.out_md if args.out_md != DEFAULT_OUT_MD else DEFAULT_REAL_PROFILE_OUT_MD
        markdown = render_real_profile_markdown(rows)
    else:
        rows = build_alignment_rows(args.representative_csv)
        out_csv = args.out_csv
        out_md = args.out_md
        markdown = render_markdown(rows)
    write_csv(rows, out_csv)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(markdown, encoding="utf-8")
    print(f"wrote {out_csv}")
    print(f"wrote {out_md}")


if __name__ == "__main__":
    main()
