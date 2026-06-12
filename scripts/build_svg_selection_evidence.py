#!/usr/bin/env python3
"""Build current SVG selection evidence from retained contract-trial outputs."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

from spatial_explorer.core5.svg_tool_selection import build_svg_tool_selection_report


def _load_results(paths: list[Path]) -> dict[str, list[dict[str, Any]]]:
    by_method: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for row in payload.get("method_results", []):
            method = row.get("method")
            if not method:
                continue
            by_method[str(method)].append(row)
    return by_method


def _selected_datasets(by_method: dict[str, list[dict[str, Any]]]) -> list[str]:
    datasets = {
        str(row["dataset"])
        for rows in by_method.values()
        for row in rows
        if row.get("dataset") is not None
    }
    return sorted(datasets)


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    completed = [row for row in rows if row.get("status", "completed") == "completed" and row.get("aupr") is not None]
    failed = [row for row in rows if row.get("status") not in {None, "completed"}]
    return {
        "n_results": len(rows),
        "n_completed": len(completed),
        "n_failed": len(failed),
        "mean_aupr": mean(float(row["aupr"]) for row in completed) if completed else None,
        "mean_kendall": mean(float(row["kendall"]) for row in completed if row.get("kendall") is not None)
        if completed
        else None,
        "datasets": [row.get("dataset") for row in rows],
    }


def build_svg_selection_evidence(*, result_paths: list[Path], out_dir: Path) -> tuple[Path, Path]:
    by_method = _load_results(result_paths)
    selected_datasets = _selected_datasets(by_method)
    evidence = {
        "schema_version": "svg_selection_evidence.v1",
        "evidence_level": "bounded_adapter_execution",
        "benchmark_scope": "selected_five_svg_contract_datasets",
        "selected_dataset_count": len(selected_datasets),
        "selected_datasets": selected_datasets,
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/datasets/targets/svg/svg_target_to_beat.csv",
        "notes": [
            "These metrics summarize retained executable adapter runs on the selected five SVG contract datasets.",
            "Do not mix these adapter execution metrics with the full SVG paper supplementary leaderboard targets.",
        ],
        "source_results": [path.as_posix() for path in result_paths],
        "methods": {method: _summarize(rows) for method, rows in sorted(by_method.items())},
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    evidence_path = out_dir / "svg_selection_evidence.v1.json"
    evidence_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")

    report = build_svg_tool_selection_report(
        dataset="svg_contract_trial_selected_five",
        profile={
            "has_spatial": True,
            "benchmark_truth_available": True,
            "evidence_path": evidence_path.as_posix(),
            "evidence_level": evidence["evidence_level"],
            "benchmark_scope": evidence["benchmark_scope"],
            "not_full_paper_leaderboard": True,
            "canonical_target_table": evidence["canonical_target_table"],
        },
        execution_budget="small",
    )
    report["evidence_level"] = evidence["evidence_level"]
    report["benchmark_scope"] = evidence["benchmark_scope"]
    report["not_full_paper_leaderboard"] = True
    report["canonical_target_table"] = evidence["canonical_target_table"]
    report["evidence_summary"] = evidence["methods"]
    report_path = out_dir / "svg_tool_selection_report.v1.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return evidence_path, report_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result-json", nargs="+", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    evidence_path, report_path = build_svg_selection_evidence(result_paths=args.result_json, out_dir=args.out_dir)
    print(f"Wrote {evidence_path}")
    print(f"Wrote {report_path}")


if __name__ == "__main__":
    main()
