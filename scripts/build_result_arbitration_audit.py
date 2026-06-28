#!/usr/bin/env python
"""Build Result Arbiter audit artifacts for retained representative runs."""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
from pathlib import Path
from typing import Any


DEFAULT_OUTPUTS = [
    "outputs/contract_direct_sdd_smoke_sdmbench_09_151673_20260602/result.json",
    "outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602/result.json",
    "outputs/contract_direct_sdd_smoke_istbench_starmap_20260602/result.json",
    "outputs/contract_direct_sdd_smoke_benchmarkst_mhypo_0_04_20260602/result.json",
]


def _load_arbitrate_result_json():
    module_path = Path(__file__).resolve().parents[1] / "src" / "spatial_explorer" / "result_arbitration.py"
    spec = importlib.util.spec_from_file_location("_spatial_explorer_result_arbitration", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load result arbitration module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.arbitrate_result_json


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="docs/tool_strategy")
    parser.add_argument("--date-tag", default="20260602")
    parser.add_argument("result_json", nargs="*", default=DEFAULT_OUTPUTS)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    arbitrate_result_json = _load_arbitrate_result_json()
    reports = [arbitrate_result_json(path) for path in args.result_json]

    json_path = output_dir / f"result_arbitration_four_rep_{args.date_tag}.json"
    csv_path = output_dir / f"result_arbitration_four_rep_{args.date_tag}.csv"
    md_path = output_dir / f"RESULT_ARBITRATION_FOUR_REP_AUDIT_{args.date_tag}.md"

    json_path.write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_csv(csv_path, reports)
    _write_markdown(md_path, reports, json_path, csv_path)
    print(f"Wrote {json_path}")
    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")
    return 0


def _write_csv(path: Path, reports: list[dict[str, Any]]) -> None:
    rows = []
    for report in reports:
        primary = report.get("selected_primary") or {}
        metrics = primary.get("metrics") or {}
        rows.append(
            {
                "dataset_id": report.get("dataset_id"),
                "task": report.get("task"),
                "strategy": (report.get("decision_basis") or {}).get("strategy"),
                "primary_column": primary.get("column"),
                "primary_status": primary.get("status"),
                "rank": primary.get("rank"),
                "ari": metrics.get("ari"),
                "nmi": metrics.get("nmi"),
                "pas": metrics.get("pas"),
                "n_domains": primary.get("n_domains"),
                "secondary_count": len(report.get("secondary_results") or []),
                "rejected_count": len(report.get("rejected_results") or []),
                "source_result_path": report.get("source_result_path"),
            }
        )

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_markdown(
    path: Path,
    reports: list[dict[str, Any]],
    json_path: Path,
    csv_path: Path,
) -> None:
    lines = [
        "# Result Arbitration Four Representative Audit",
        "",
        "Updated: 2026-06-02",
        "",
        "## Scope",
        "",
        "This audit applies `result_arbitration_report.v1` to the four retained contract direct-SDD representative outputs.",
        "It is a post-hoc result selection layer: it does not rerun tools and does not change Planner/Orchestrator behavior.",
        "",
        "## Decision Rule",
        "",
        "- With GT metrics present: primary ordering is ARI, then NMI, then lower PAS.",
        "- Without GT metrics: selection uses persisted output evidence and lower PAS-like spatial discontinuity.",
        "- Candidate columns not confirmed by `column_persistence_audit` are rejected before metric ranking.",
        "",
        "## Results",
        "",
        "| Dataset | Primary | ARI | NMI | PAS | Secondary | Rejected | Strategy |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for report in reports:
        primary = report.get("selected_primary") or {}
        metrics = primary.get("metrics") or {}
        lines.append(
            "| {dataset} | `{column}` | {ari} | {nmi} | {pas} | {secondary} | {rejected} | {strategy} |".format(
                dataset=report.get("dataset_id"),
                column=primary.get("column"),
                ari=_fmt(metrics.get("ari")),
                nmi=_fmt(metrics.get("nmi")),
                pas=_fmt(metrics.get("pas")),
                secondary=len(report.get("secondary_results") or []),
                rejected=len(report.get("rejected_results") or []),
                strategy=(report.get("decision_basis") or {}).get("strategy"),
            )
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- `sdmbench_09_151673` keeps `graphst_domains` as primary and `banksy_domains` as secondary because GraphST has much higher ARI/NMI despite BANKSY having slightly lower PAS.",
            "- The other three retained representative runs each produced one persisted SDD candidate, so the arbiter marks that candidate as primary.",
            "- This closes the immediate gap between running multiple SDD tools and exposing a single canonical primary result for downstream report generation.",
            "",
            "## Artifacts",
            "",
            f"- JSON: `{json_path}`",
            f"- CSV: `{csv_path}`",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.6g}"
    if value is None:
        return ""
    return str(value)


if __name__ == "__main__":
    raise SystemExit(main())
