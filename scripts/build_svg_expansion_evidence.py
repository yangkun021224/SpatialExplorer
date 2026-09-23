#!/usr/bin/env python3
"""Build bounded SVG expansion evidence from adapter batch outputs."""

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
DEFAULT_OUT_DIR = ROOT / "data" / "derived" / "_audits" / "svg_expansion_evidence_20260604"
DEFAULT_DOC_OUT = ROOT / "docs" / "SVG_EXPANSION_EVIDENCE_20260604.md"


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _load_trial_rows(paths: list[Path]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        batch_scope = path.parent.name
        for row in payload.get("method_results", []):
            copied = dict(row)
            copied["source_result_json"] = _rel(path)
            copied["batch_scope"] = batch_scope
            rows.append(copied)
    return rows


def _load_dataset_context(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(row["dataset_id"]): row
        for row in payload.get("dataset_coverage", [])
        if row.get("dataset_id")
    }


def _prefer_current_result_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    current: dict[tuple[str, str], dict[str, Any]] = {}
    order: list[tuple[str, str]] = []
    for row in rows:
        key = (str(row.get("method") or row.get("tool") or ""), str(row.get("dataset") or ""))
        if key not in current:
            current[key] = row
            order.append(key)
            continue
        previous = current[key]
        previous_completed = previous.get("status", "completed") == "completed"
        row_completed = row.get("status", "completed") == "completed"
        if row_completed or not previous_completed:
            current[key] = row
    return [current[key] for key in order]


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


def build_svg_expansion_evidence(
    *,
    result_jsons: list[Path],
    coverage_json: Path | None = DEFAULT_COVERAGE_JSON,
    evidence_scope: str = "sparkx_missing_platforms_expansion_100genes",
) -> dict[str, Any]:
    rows = _prefer_current_result_rows(_load_trial_rows(result_jsons))
    context = _load_dataset_context(coverage_json)
    enriched_rows: list[dict[str, Any]] = []
    for row in rows:
        dataset = str(row.get("dataset", ""))
        dataset_context = context.get(dataset, {})
        leaders = dataset_context.get("target_leaders", {})
        enriched = {
            "batch_scope": row.get("batch_scope"),
            "source_result_json": row.get("source_result_json"),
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
            "result_json": row.get("result_json"),
            "adapter_csv": row.get("adapter_csv"),
            "kendall_paper_leader": leaders.get("Kendall", {}).get("leader_method"),
            "kendall_paper_target": leaders.get("Kendall", {}).get("target_value"),
            "auprc_paper_leader": leaders.get("auPRC", {}).get("leader_method"),
            "auprc_paper_target": leaders.get("auPRC", {}).get("target_value"),
            "error": row.get("error"),
        }
        enriched_rows.append(enriched)

    by_method: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_batch: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in enriched_rows:
        by_method[str(row.get("method"))].append(row)
        by_batch[str(row.get("batch_scope"))].append(row)

    all_completed = _completed(enriched_rows)
    payload = {
        "schema_version": "svg_expansion_evidence.v1",
        "evidence_level": "bounded_adapter_execution",
        "evidence_scope": evidence_scope,
        "benchmark_scope": "svg_selected_five_plus_missing_platforms_expansion",
        "not_full_paper_leaderboard": True,
        "full_paper_dataset_count": 50,
        "canonical_target_table": "data/targets/svg/svg_target_to_beat.csv",
        "coverage_context": _rel(coverage_json) if coverage_json else None,
        "source_results": [_rel(path) for path in result_jsons],
        "notes": [
            "These rows summarize bounded adapter execution outputs only.",
            "The current SPARK-X expansion uses max_genes=100 and must not be compared as a full-paper leaderboard run.",
            "Paper target leader fields are context from the target table, not claims that this bounded run beat those values.",
        ],
        "summary": {
            **_summarize(enriched_rows),
            "completed_dataset_count": len({row["dataset"] for row in all_completed}),
            "completed_platform_count": len({row.get("platform") for row in all_completed if row.get("platform")}),
        },
        "by_method": {method: _summarize(rows) for method, rows in sorted(by_method.items())},
        "by_batch": {batch: _summarize(rows) for batch, rows in sorted(by_batch.items())},
        "runs": enriched_rows,
    }
    return payload


def _write_runs_csv(path: Path, payload: dict[str, Any]) -> None:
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
        "result_json",
        "adapter_csv",
        "error",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in payload["runs"]:
            writer.writerow({field: row.get(field) for field in fieldnames})


def _format_float(value: Any) -> str:
    if value is None:
        return ""
    return f"{float(value):.6f}"


def _write_markdown(path: Path, payload: dict[str, Any], out_dir: Path) -> None:
    summary = payload["summary"]
    lines = [
        "# SVG Expansion Evidence",
        "",
        "Updated: 2026-06-06",
        "",
        "## Scope",
        "",
        "This document summarizes bounded SVG adapter execution after the full-50 resource coverage audit. It does not replace the SVG paper target table and is not a full 50-dataset leaderboard claim.",
        "",
        "## Summary",
        "",
        f"- Evidence level: `{payload['evidence_level']}`",
        f"- Evidence scope: `{payload['evidence_scope']}`",
        f"- Benchmark scope: `{payload['benchmark_scope']}`",
        f"- Completed results: {summary['n_completed']}/{summary['n_results']}",
        f"- Completed datasets: {summary['completed_dataset_count']}/{payload['full_paper_dataset_count']}",
        f"- Completed platforms: {summary['completed_platform_count']}",
        f"- Mean auPRC: {_format_float(summary['mean_aupr'])}",
        f"- Mean Kendall: {_format_float(summary['mean_kendall'])}",
        f"- Mean ranked genes: {_format_float(summary['mean_ranked_genes'])}",
        f"- Full paper leaderboard claim: `false`",
        "",
        "## Batch Summary",
        "",
        "| batch | completed | datasets | platforms | mean auPRC | mean Kendall |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for batch, row in payload["by_batch"].items():
        lines.append(
            f"| {batch} | {row['n_completed']}/{row['n_results']} | {row['dataset_count']} | {', '.join(row['platforms'])} | {_format_float(row['mean_aupr'])} | {_format_float(row['mean_kendall'])} |"
        )
    lines.extend(
        [
            "",
            "## Per-Dataset Results",
            "",
            "| dataset | platform | method | auPRC | Kendall | joined rows | paper Kendall leader | paper auPRC leader |",
            "|---|---|---|---:|---:|---:|---|---|",
        ]
    )
    for row in payload["runs"]:
        lines.append(
            "| {dataset} | {platform} | {method} | {aupr} | {kendall} | {joined} | {k_leader} ({k_target}) | {a_leader} ({a_target}) |".format(
                dataset=row["dataset"],
                platform=row.get("platform") or "",
                method=row["method"],
                aupr=_format_float(row.get("aupr")),
                kendall=_format_float(row.get("kendall")),
                joined=row.get("n_joined_rows") or "",
                k_leader=row.get("kendall_paper_leader") or "",
                k_target=_format_float(row.get("kendall_paper_target")),
                a_leader=row.get("auprc_paper_leader") or "",
                a_target=_format_float(row.get("auprc_paper_target")),
            )
        )
    lines.extend(
        [
            "",
            "## Output Files",
            "",
            f"- `{_rel(out_dir / 'svg_expansion_evidence.v1.json')}`",
            f"- `{_rel(out_dir / 'svg_expansion_runs.v1.csv')}`",
            "",
            "## Boundaries",
            "",
            "- The SPARK-X expansion used `max_genes=100`; it is adapter-contract evidence, not the paper's full method configuration.",
            "- Current completed coverage is useful for platform breadth, not enough for a full 50-dataset SVG leaderboard.",
            "- The target-to-beat table remains `data/targets/svg/svg_target_to_beat.csv`.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_svg_expansion_evidence(
    payload: dict[str, Any],
    *,
    out_dir: Path,
    doc_out: Path | None = DEFAULT_DOC_OUT,
) -> tuple[Path, Path, Path | None]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "svg_expansion_evidence.v1.json"
    csv_path = out_dir / "svg_expansion_runs.v1.csv"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_runs_csv(csv_path, payload)
    if doc_out is not None:
        _write_markdown(doc_out, payload, out_dir)
    return json_path, csv_path, doc_out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result-json", nargs="+", type=Path, required=True)
    parser.add_argument("--coverage-json", type=Path, default=DEFAULT_COVERAGE_JSON)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--doc-out", type=Path, default=DEFAULT_DOC_OUT)
    parser.add_argument("--evidence-scope", default="sparkx_missing_platforms_expansion_100genes")
    args = parser.parse_args()

    payload = build_svg_expansion_evidence(
        result_jsons=args.result_json,
        coverage_json=args.coverage_json,
        evidence_scope=args.evidence_scope,
    )
    json_path, csv_path, doc_path = write_svg_expansion_evidence(
        payload,
        out_dir=args.out_dir,
        doc_out=args.doc_out,
    )
    print(f"Wrote {_rel(json_path)}")
    print(f"Wrote {_rel(csv_path)}")
    if doc_path is not None:
        print(f"Wrote {_rel(doc_path)}")
    print(
        "completed={completed}/{total} mean_aupr={aupr:.6f} mean_kendall={kendall:.6f}".format(
            completed=payload["summary"]["n_completed"],
            total=payload["summary"]["n_results"],
            aupr=float(payload["summary"]["mean_aupr"] or 0.0),
            kendall=float(payload["summary"]["mean_kendall"] or 0.0),
        )
    )
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
