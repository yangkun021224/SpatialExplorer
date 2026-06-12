#!/usr/bin/env python3
"""Build Cell Type Annotation adapter evidence from retained batch outputs."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from typing import Any


def _load_runs(paths: list[Path]) -> list[dict[str, Any]]:
    runs: list[dict[str, Any]] = []
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        for run in payload.get("runs", []):
            if run.get("status") == "completed" and run.get("metrics"):
                row = {
                    "source_json": path.as_posix(),
                    "trial_id": run.get("trial_id"),
                    "dataset": run.get("dataset"),
                    "tool": run.get("tool"),
                    **run["metrics"],
                }
                runs.append(row)
    return runs


def _selected_datasets(runs: list[dict[str, Any]]) -> list[str]:
    return sorted({str(run["dataset"]) for run in runs if run.get("dataset") is not None})


def build_cell_type_adapter_evidence(*, batch_jsons: list[Path], out_json: Path, out_csv: Path) -> tuple[Path, Path]:
    runs = _load_runs(batch_jsons)
    by_tool: dict[str, list[dict[str, Any]]] = {}
    for run in runs:
        by_tool.setdefault(str(run["tool"]), []).append(run)
    summary = {
        tool: {
            "n_completed": len(rows),
            "mean_accuracy": mean(float(row["accuracy"]) for row in rows),
            "mean_macro_f1": mean(float(row["macro_f1"]) for row in rows),
            "mean_weighted_f1": mean(float(row["weighted_f1"]) for row in rows),
            "total_joined_cells": sum(int(row["n_joined_cells"]) for row in rows),
        }
        for tool, rows in sorted(by_tool.items())
    }
    selected_datasets = _selected_datasets(runs)
    payload = {
        "schema_version": "cell_type_adapter_evidence.v1",
        "evidence_level": "bounded_benchmark_adapter_execution",
        "benchmark_scope": "selected_merfish_hypothalamic_and_retina_contract_trials",
        "selected_dataset_count": len(selected_datasets),
        "selected_datasets": selected_datasets,
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/datasets/targets/cell_type_annotation/cell_type_annotation_target_to_beat.csv",
        "notes": [
            "These metrics summarize retained bounded and budget-ladder adapter runs.",
            "Do not mix these local execution metrics with paper baseline target-to-beat rows.",
        ],
        "source_results": [path.as_posix() for path in batch_jsons],
        "run_count": len(runs),
        "tool_summary": summary,
        "runs": runs,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["source_json", "trial_id", "dataset", "tool", "accuracy", "macro_f1", "weighted_f1", "n_joined_cells"]
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for run in runs:
            writer.writerow({field: run.get(field) for field in fieldnames})
    return out_json, out_csv


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-json", nargs="+", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    args = parser.parse_args()
    out_json, out_csv = build_cell_type_adapter_evidence(
        batch_jsons=args.batch_json,
        out_json=args.out_json,
        out_csv=args.out_csv,
    )
    print(f"Wrote {out_json}")
    print(f"Wrote {out_csv}")


if __name__ == "__main__":
    main()
