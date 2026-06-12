#!/usr/bin/env python3
"""Summarize Core7 real-data smoke rerun outputs."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "core7_real_data_smoke_summary.v1"

CORE7_FUNCTIONS = [
    "quality_control",
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "pathway_enrichment",
    "cell_communication",
]

CSV_FIELDS = [
    "function",
    "tool",
    "evidence_type",
    "status",
    "relative_path",
    "metrics_excerpt",
    "result_json",
    "result_csv",
]


def build_core7_real_data_smoke_summary(root: Path, *, smoke_root: Path) -> dict[str, Any]:
    root = Path(root)
    smoke_root = smoke_root if smoke_root.is_absolute() else root / smoke_root
    rows = _collect_agent_contract_rows(root, smoke_root)
    rows.extend(_collect_pathway_trial_rows(root, smoke_root))
    rows.sort(key=lambda row: (CORE7_FUNCTIONS.index(row["function"]), row["tool"]))

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": "core7_real_data_smoke_rerun_excluding_grn",
        "smoke_root": _relative(root, smoke_root),
        "summary": _build_summary(rows),
        "rows": rows,
        "guardrails": [
            "These are bounded real-data smoke reruns, not full paper-scale leaderboard claims.",
            "Pathway GSEApy evidence is a pathway contract trial, not an agent_function_result_contract row.",
            "CCI commot_lr_coexpression remains route/schema/proxy evidence, not full COMMOT optimal-transport benchmarking.",
            "SpatialDWLS produces normalized spot-by-cell-type proportions, but JSD/RMSE scoring still needs verified spot-level composition ground truth.",
        ],
    }


def _collect_agent_contract_rows(root: Path, smoke_root: Path) -> list[dict[str, Any]]:
    rows = []
    for path in sorted(smoke_root.glob("**/agent_function_result_contract.v1.json")):
        payload = _read_json(path)
        function = str(payload.get("function") or _infer_function(path, smoke_root))
        tool = str(payload.get("tool") or path.parent.name)
        rows.append(
            {
                "function": function,
                "tool": tool,
                "evidence_type": "agent_function_contract",
                "status": str(payload.get("status") or "unknown"),
                "relative_path": _relative(root, path),
                "metrics_excerpt": _metrics_excerpt(function, tool, payload.get("metrics") or {}),
                "result_json": str(payload.get("result_json") or ""),
                "result_csv": str(payload.get("result_csv") or ""),
            }
        )
    return rows


def _collect_pathway_trial_rows(root: Path, smoke_root: Path) -> list[dict[str, Any]]:
    rows = []
    for path in sorted((smoke_root / "pathway_enrichment").glob("*/pathway_*_result.v1.json")):
        payload = _read_json(path)
        rows.append(
            {
                "function": "pathway_enrichment",
                "tool": _normalize_pathway_tool(str(payload.get("tool") or path.parent.name)),
                "evidence_type": "pathway_contract_trial",
                "status": _pathway_status(payload),
                "relative_path": _relative(root, path),
                "metrics_excerpt": _pathway_metrics_excerpt(payload),
                "result_json": _relative(root, path),
                "result_csv": "",
            }
        )
    return rows


def _metrics_excerpt(function: str, tool: str, metrics: dict[str, Any]) -> dict[str, Any]:
    wanted_by_function = {
        "quality_control": [
            "n_scored_cells",
            "n_predicted_doublets",
            "predicted_doublet_rate",
            "median_doublet_score",
        ],
        "spatial_variable_genes": ["n_genes_ranked", "top_genes"],
        "cell_type_annotation": [
            "mode",
            "n_cells_predicted",
            "n_genes_used",
            "accuracy",
            "macro_f1",
            "weighted_f1",
            "metrics_claim",
        ],
        "deconvolution": [
            "mode",
            "n_spots",
            "n_cell_types",
            "n_genes",
            "metrics_claim",
        ],
        "cell_communication": [
            "n_genes",
            "n_candidate_interactions",
            "metrics_claim",
        ],
    }
    excerpt: dict[str, Any] = {}
    for key in wanted_by_function.get(function, []):
        if key not in metrics:
            continue
        value = metrics[key]
        if key == "top_genes" and isinstance(value, list):
            value = value[:5]
        excerpt[key] = value
    if not excerpt:
        excerpt = {key: metrics[key] for key in sorted(metrics)[:6]}
    if tool == "commot_lr_coexpression" and "metrics_claim" not in excerpt:
        excerpt["metrics_claim"] = "route_schema_evidence_only"
    return excerpt


def _pathway_metrics_excerpt(payload: dict[str, Any]) -> dict[str, Any]:
    prerank = payload.get("prerank") or {}
    ora = payload.get("ora") or {}
    activity_status = _flat_pathway_status(payload, "activity")
    excerpt = {
        "prerank_status": str(prerank.get("status") or _flat_pathway_status(payload, "prerank")),
        "ora_status": str(ora.get("status") or _flat_pathway_status(payload, "ora")),
        "prerank_terms": _first_present(
            prerank, ["n_terms", "n_pathways", "n_results"]
        )
        or payload.get("n_prerank_pathways"),
        "ora_terms": _first_present(ora, ["n_terms", "n_pathways", "n_results"])
        or payload.get("n_ora_pathways"),
    }
    if activity_status != "unknown":
        excerpt["activity_status"] = activity_status
        excerpt["activity_terms"] = payload.get("n_activity_pathways")
    return excerpt


def _pathway_status(payload: dict[str, Any]) -> str:
    if str(payload.get("status") or "") in {"completed", "passed"}:
        return "completed"
    statuses = {
        str((payload.get("prerank") or {}).get("status") or _flat_pathway_status(payload, "prerank")),
        str((payload.get("ora") or {}).get("status") or _flat_pathway_status(payload, "ora")),
        _flat_pathway_status(payload, "activity"),
    }
    statuses.discard("")
    statuses.discard("unknown")
    if statuses and statuses <= {"completed", "passed"}:
        return "completed"
    return "unknown" if not statuses else ",".join(sorted(statuses))


def _flat_pathway_status(payload: dict[str, Any], mode: str) -> str:
    if mode == "prerank":
        if payload.get("n_prerank_pathways") is not None or payload.get("prerank_csv"):
            return "completed"
    if mode == "ora":
        if payload.get("n_ora_pathways") is not None or payload.get("ora_csv"):
            return "completed"
    if mode == "activity":
        if (
            payload.get("n_activity_pathways") is not None
            or payload.get("activity_csv")
            or payload.get("auc_csv")
            or payload.get("gsva_csv")
        ):
            return "completed"
    return "unknown"


def _normalize_pathway_tool(tool: str) -> str:
    aliases = {
        "gseapy_prerank_plus_ora": "gseapy",
        "clusterprofiler_gsea": "clusterprofiler",
        "decoupler_ora": "decoupler",
        "decoupler_activity": "decoupler",
        "fgsea_prerank": "fgsea",
        "gsva_ssgsea": "gsva",
    }
    if tool in aliases:
        return aliases[tool]
    if tool.startswith("pathway_"):
        return tool.removeprefix("pathway_").removesuffix("_result")
    if tool == "gseapy_prerank_plus_ora":
        return "gseapy"
    return tool


def _infer_function(path: Path, smoke_root: Path) -> str:
    try:
        return path.relative_to(smoke_root).parts[0]
    except (ValueError, IndexError):
        return "unknown"


def _first_present(payload: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in payload:
            return payload[key]
    return None


def _build_summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    status_counts = Counter(row["status"] for row in rows)
    evidence_counts = Counter(row["evidence_type"] for row in rows)
    return {
        "run_count": len(rows),
        "function_count": len({row["function"] for row in rows}),
        "agent_contract_count": evidence_counts["agent_function_contract"],
        "agent_contract_passed_count": sum(
            1
            for row in rows
            if row["evidence_type"] == "agent_function_contract" and row["status"] == "passed"
        ),
        "pathway_trial_count": evidence_counts["pathway_contract_trial"],
        "pathway_trial_completed_count": sum(
            1
            for row in rows
            if row["evidence_type"] == "pathway_contract_trial" and row["status"] == "completed"
        ),
        "passed_or_completed_count": status_counts["passed"] + status_counts["completed"],
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Core7 Real-Data Smoke Rerun Summary",
        "",
        "This summarizes the fresh bounded smoke reruns under the generated Core7 rerun output directory. GRN is intentionally excluded because it is tracked separately.",
        "",
        "## Summary",
        "",
    ]
    for key, value in summary["summary"].items():
        lines.append(f"- {key}: `{value}`")
    lines.extend(
        [
            "",
            "## Runs",
            "",
            "| function | tool | evidence | status | metrics excerpt | artifact |",
            "|---|---|---|---|---|---|",
        ]
    )
    for row in summary["rows"]:
        metrics = json.dumps(row["metrics_excerpt"], ensure_ascii=False, sort_keys=True)
        lines.append(
            f"| {row['function']} | `{row['tool']}` | `{row['evidence_type']}` | `{row['status']}` | `{metrics}` | `{row['relative_path']}` |"
        )
    lines.extend(["", "## Guardrails", ""])
    for guardrail in summary["guardrails"]:
        lines.append(f"- {guardrail}")
    return "\n".join(lines) + "\n"


def write_csv(summary: dict[str, Any], out_csv: Path) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in summary["rows"]:
            writer.writerow({field: _csv_value(row.get(field)) for field in CSV_FIELDS})


def _csv_value(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if value is None:
        return ""
    return str(value)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--smoke-root", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    args = parser.parse_args()

    summary = build_core7_real_data_smoke_summary(args.root, smoke_root=args.smoke_root)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(render_markdown(summary), encoding="utf-8")
    write_csv(summary, args.out_csv)
    print(
        "smoke_runs={run_count} agent_passed={agent_contract_passed_count} "
        "pathway_completed={pathway_trial_completed_count}".format(**summary["summary"])
    )


if __name__ == "__main__":
    main()
