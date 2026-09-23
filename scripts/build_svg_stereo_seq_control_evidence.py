#!/usr/bin/env python3
"""Build SVG stereo-seq low-Kendall control evidence across adapters."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_COVERAGE_JSON = (
    ROOT
    / "data"
    / "derived"
    / "_audits"
    / "svg_full50_resource_coverage_20260604"
    / "svg_full50_resource_coverage.json"
)
DEFAULT_OUT_DIR = ROOT / "data" / "derived" / "_audits" / "svg_stereo_seq_control_evidence_20260604"
DEFAULT_DOC_OUT = ROOT / "docs" / "SVG_STEREO_SEQ_CONTROL_EVIDENCE_20260604.md"


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_dataset_context(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    payload = _load_json(path)
    return {
        str(row["dataset_id"]): row
        for row in payload.get("dataset_coverage", [])
        if row.get("dataset_id")
    }


def _load_rows(result_jsons: list[Path], context: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in result_jsons:
        payload = _load_json(path)
        batch_scope = path.parent.name
        for row in payload.get("method_results", []):
            dataset = str(row.get("dataset", ""))
            dataset_context = context.get(dataset, {})
            leaders = dataset_context.get("target_leaders", {})
            rows.append(
                {
                    "batch_scope": batch_scope,
                    "source_result_json": _rel(path),
                    "method": row.get("method"),
                    "dataset": dataset,
                    "platform": dataset_context.get("platform"),
                    "status": row.get("status", "completed"),
                    "n_genes_ranked": row.get("n_genes_ranked"),
                    "join_key": row.get("join_key"),
                    "n_joined_rows": row.get("n_joined_rows"),
                    "aupr": row.get("aupr"),
                    "kendall": row.get("kendall"),
                    "truth_csv": row.get("truth_csv"),
                    "adapter_csv": row.get("adapter_csv"),
                    "result_json": row.get("result_json"),
                    "kendall_paper_leader": leaders.get("Kendall", {}).get("leader_method"),
                    "kendall_paper_target": leaders.get("Kendall", {}).get("target_value"),
                    "auprc_paper_leader": leaders.get("auPRC", {}).get("leader_method"),
                    "auprc_paper_target": leaders.get("auPRC", {}).get("target_value"),
                    "error": row.get("error"),
                }
            )
    return rows


def _completed(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if row.get("status", "completed") == "completed" and row.get("aupr") is not None
    ]


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    completed = _completed(rows)
    failed = [row for row in rows if row.get("status", "completed") != "completed"]
    datasets = sorted({str(row["dataset"]) for row in rows if row.get("dataset")})
    platforms = sorted({str(row["platform"]) for row in rows if row.get("platform")})
    return {
        "n_results": len(rows),
        "n_completed": len(completed),
        "n_failed": len(failed),
        "dataset_count": len(datasets),
        "datasets": datasets,
        "platforms": platforms,
        "mean_aupr": mean(float(row["aupr"]) for row in completed) if completed else None,
        "mean_kendall": mean(float(row["kendall"]) for row in completed if row.get("kendall") is not None)
        if completed
        else None,
        "mean_joined_rows": mean(int(row["n_joined_rows"]) for row in completed)
        if completed
        else None,
        "mean_ranked_genes": mean(int(row["n_genes_ranked"]) for row in completed)
        if completed
        else None,
    }


def _best_method(summary_by_method: dict[str, dict[str, Any]], metric: str) -> str | None:
    best_name: str | None = None
    best_value: float | None = None
    for method, summary in summary_by_method.items():
        value = summary.get(metric)
        if value is None:
            continue
        if best_value is None or float(value) > best_value:
            best_name = method
            best_value = float(value)
    return best_name


def build_svg_stereo_seq_control_evidence(
    *,
    result_jsons: list[Path],
    coverage_json: Path = DEFAULT_COVERAGE_JSON,
) -> dict[str, Any]:
    context = _load_dataset_context(coverage_json)
    rows = _load_rows(result_jsons, context)

    by_method: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_dataset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_method[str(row.get("method"))].append(row)
        by_dataset[str(row.get("dataset"))].append(row)

    method_summary = {method: _summarize(method_rows) for method, method_rows in sorted(by_method.items())}
    dataset_best = {}
    for dataset, dataset_rows in sorted(by_dataset.items()):
        completed = _completed(dataset_rows)
        best_aupr = max(completed, key=lambda row: float(row["aupr"])) if completed else None
        best_kendall = max(completed, key=lambda row: float(row["kendall"])) if completed else None
        dataset_best[dataset] = {
            "best_by_aupr": best_aupr.get("method") if best_aupr else None,
            "best_aupr": float(best_aupr["aupr"]) if best_aupr else None,
            "best_by_kendall": best_kendall.get("method") if best_kendall else None,
            "best_kendall": float(best_kendall["kendall"]) if best_kendall else None,
        }

    return {
        "schema_version": "svg_stereo_seq_control_evidence.v1",
        "evidence_level": "bounded_adapter_control_execution",
        "evidence_scope": "stereo_seq_low_kendall_controls_100genes",
        "benchmark_scope": "four_stereo_seq_svg_paper_datasets",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/targets/svg/svg_target_to_beat.csv",
        "coverage_context": _rel(coverage_json),
        "source_results": [_rel(path) for path in result_jsons],
        "notes": [
            "This evidence compares adapters on the four stereo-seq datasets where bounded SPARK-X Kendall was weak.",
            "All adapter runs use max_genes=100; MoranI additionally uses n_perms=20.",
            "Each adapter is scored against its corresponding paper benchmark output CSV, so cross-method values are bounded adapter-vs-paper-output controls, not full paper leaderboard claims.",
            "Current result JSON warnings fields are empty; future reruns should persist adapter stderr/log diagnostics if Spanve runtime warnings need to be audited.",
        ],
        "summary": {
            **_summarize(rows),
            "best_method_by_mean_aupr": _best_method(method_summary, "mean_aupr"),
            "best_method_by_mean_kendall": _best_method(method_summary, "mean_kendall"),
        },
        "by_method": method_summary,
        "by_dataset_best": dataset_best,
        "runs": rows,
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "batch_scope",
        "method",
        "dataset",
        "platform",
        "status",
        "n_genes_ranked",
        "join_key",
        "n_joined_rows",
        "aupr",
        "kendall",
        "kendall_paper_leader",
        "kendall_paper_target",
        "auprc_paper_leader",
        "auprc_paper_target",
        "source_result_json",
        "truth_csv",
        "adapter_csv",
        "result_json",
        "error",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field) for field in fieldnames})


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    return f"{float(value):.6f}"


def _write_markdown(path: Path, payload: dict[str, Any], out_dir: Path) -> None:
    summary = payload["summary"]
    lines = [
        "# SVG Stereo-Seq Control Evidence",
        "",
        "Date: 2026-06-04",
        "",
        "## Scope",
        "",
        "This evidence compares nnSVG, Spanve, MoranI, and SPARK-X on the same four stereo-seq SVG datasets that showed weak bounded SPARK-X Kendall. It is not a full 50-dataset SVG paper leaderboard claim.",
        "",
        "## Summary",
        "",
        f"- Evidence level: `{payload['evidence_level']}`",
        f"- Evidence scope: `{payload['evidence_scope']}`",
        f"- Completed results: {summary['n_completed']}/{summary['n_results']}",
        f"- Datasets: {summary['dataset_count']}",
        f"- Best mean auPRC: `{summary['best_method_by_mean_aupr']}`",
        f"- Best mean Kendall: `{summary['best_method_by_mean_kendall']}`",
        f"- Full paper leaderboard claim: `false`",
        "",
        "## Method Summary",
        "",
        "| method | completed | mean auPRC | mean Kendall | mean joined rows |",
        "|---|---:|---:|---:|---:|",
    ]
    for method, row in payload["by_method"].items():
        lines.append(
            f"| {method} | {row['n_completed']}/{row['n_results']} | {_fmt(row['mean_aupr'])} | {_fmt(row['mean_kendall'])} | {_fmt(row['mean_joined_rows'])} |"
        )
    lines.extend(
        [
            "",
            "## Per-Dataset Results",
            "",
            "| dataset | method | auPRC | Kendall | joined rows | join key | paper Kendall leader | paper auPRC leader |",
            "|---|---|---:|---:|---:|---|---|---|",
        ]
    )
    for row in payload["runs"]:
        lines.append(
            "| {dataset} | {method} | {aupr} | {kendall} | {joined} | {join_key} | {k_leader} ({k_target}) | {a_leader} ({a_target}) |".format(
                dataset=row["dataset"],
                method=row["method"],
                aupr=_fmt(row.get("aupr")),
                kendall=_fmt(row.get("kendall")),
                joined=row.get("n_joined_rows") or "",
                join_key=row.get("join_key") or "",
                k_leader=row.get("kendall_paper_leader") or "",
                k_target=_fmt(row.get("kendall_paper_target")),
                a_leader=row.get("auprc_paper_leader") or "",
                a_target=_fmt(row.get("auprc_paper_target")),
            )
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- MoranI has the strongest mean Kendall on this low-score stereo-seq control set.",
            "- SPARK-X remains competitive by mean auPRC, but it is not the best Kendall choice for this stereo-seq subset at `max_genes=100`.",
            "- Spanve completed all runs; the current result JSON does not persist adapter warning diagnostics, so warning-frequency claims require a logged rerun.",
            "- These controls argue for platform-aware SVG tool selection instead of a single global SVG adapter choice.",
            "",
            "## Output Files",
            "",
            f"- `{_rel(out_dir / 'svg_stereo_seq_control_evidence.v1.json')}`",
            f"- `{_rel(out_dir / 'svg_stereo_seq_control_runs.v1.csv')}`",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_svg_stereo_seq_control_evidence(
    payload: dict[str, Any],
    *,
    out_dir: Path,
    doc_out: Path | None = DEFAULT_DOC_OUT,
) -> tuple[Path, Path, Path | None]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "svg_stereo_seq_control_evidence.v1.json"
    csv_path = out_dir / "svg_stereo_seq_control_runs.v1.csv"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_csv(csv_path, payload["runs"])
    if doc_out is not None:
        _write_markdown(doc_out, payload, out_dir)
    return json_path, csv_path, doc_out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result-json", nargs="+", type=Path, required=True)
    parser.add_argument("--coverage-json", type=Path, default=DEFAULT_COVERAGE_JSON)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--doc-out", type=Path, default=DEFAULT_DOC_OUT)
    args = parser.parse_args()

    payload = build_svg_stereo_seq_control_evidence(
        result_jsons=args.result_json,
        coverage_json=args.coverage_json,
    )
    json_path, csv_path, doc_path = write_svg_stereo_seq_control_evidence(
        payload,
        out_dir=args.out_dir,
        doc_out=args.doc_out,
    )
    print(f"Wrote {_rel(json_path)}")
    print(f"Wrote {_rel(csv_path)}")
    if doc_path is not None:
        print(f"Wrote {_rel(doc_path)}")
    print(
        "completed={completed}/{total} best_aupr={best_aupr} best_kendall={best_kendall}".format(
            completed=payload["summary"]["n_completed"],
            total=payload["summary"]["n_results"],
            best_aupr=payload["summary"]["best_method_by_mean_aupr"],
            best_kendall=payload["summary"]["best_method_by_mean_kendall"],
        )
    )
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
