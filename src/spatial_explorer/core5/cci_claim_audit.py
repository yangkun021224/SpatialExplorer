"""Audit CCI pathway-F1 claim readiness from retained artifacts."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "cell_communication_claim_readiness_audit.v1"


def audit_cci_claim_readiness(
    root: Path,
    *,
    outputs_root: Path | None = None,
) -> dict[str, Any]:
    """Build a conservative audit of CCI claim readiness.

    The audit summarizes retained Benchmarking-CCI truth tables and existing
    bounded/native pathway-F1 outputs. It deliberately does not re-score or
    promote bridge evidence into benchmark evidence.
    """
    root = Path(root)
    outputs_root = Path(outputs_root) if outputs_root is not None else root / "outputs/overnight_core8_20260604_2224"
    truth_tables = _load_truth_tables(root)
    target_summary = _load_target_summary(root)
    native_runs = _collect_native_runs(root, outputs_root)
    proxy_runs = _collect_proxy_runs(root)

    claim_ready_runs = [run for run in native_runs if run["benchmark_claim_ready"]]
    gate_failure_counts = Counter(
        failure for run in native_runs for failure in run.get("claim_gate_failures", [])
    )
    tool_summary = _summarize_by_tool(native_runs)
    best_native_by_truth_table = _best_by_truth_table(native_runs)
    best_proxy_by_truth_table = _best_by_truth_table(proxy_runs)
    status = "ready_for_benchmark_claim" if claim_ready_runs else "not_claim_ready"

    warnings = [
        "Core8/CCI bridge-smoke evidence must not be reported as Benchmarking-CCI performance.",
        "Pathway F1 values are computed only for retained scorer artifacts; claim readiness depends on the explicit claim gate.",
    ]
    if not claim_ready_runs:
        warnings.append(
            "No retained native/bounded CCI run is benchmark-claim-ready; all current CCI evidence remains bounded, score-only, proxy, or route-coverage evidence."
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "root": root.as_posix(),
        "outputs_root": outputs_root.as_posix(),
        "truth_tables": truth_tables,
        "target_summary": target_summary,
        "scorer_contract": {
            "metrics_schema": "cell_communication_pathway_f1.v1",
            "prediction_must_be_pathway_level": True,
            "not_lr_proxy": True,
            "claim_ready_requires": [
                "paper_aligned=true for every scored prediction row",
                "paper_aligned_dataset_id present for every scored prediction row",
                "paper_aligned_method_config_present=true for every scored prediction row",
                "prediction rows are not marked not_benchmark_method_output",
                "native LR-to-pathway conversion uses paper-scale statistical/significance output, not only score ranking",
            ],
        },
        "native_run_count": len(native_runs),
        "native_claim_ready_run_count": len(claim_ready_runs),
        "native_runs": native_runs,
        "tool_summary": tool_summary,
        "best_native_by_truth_table": best_native_by_truth_table,
        "proxy_run_count": len(proxy_runs),
        "proxy_runs": proxy_runs,
        "best_proxy_by_truth_table": best_proxy_by_truth_table,
        "claim_gate_failure_counts": dict(sorted(gate_failure_counts.items())),
        "next_required_actions": _next_required_actions(claim_ready_runs),
        "warnings": warnings,
    }


def write_cci_claim_readiness_audit(
    root: Path,
    *,
    outputs_root: Path | None = None,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> dict[str, Any]:
    audit = audit_cci_claim_readiness(root, outputs_root=outputs_root)
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_cci_claim_readiness_markdown(audit), encoding="utf-8")
    return audit


def render_cci_claim_readiness_markdown(audit: dict[str, Any]) -> str:
    lines = [
        "# CCI Claim Readiness Audit",
        "",
        f"- schema: `{audit['schema_version']}`",
        f"- status: `{audit['status']}`",
        f"- outputs root: `{audit['outputs_root']}`",
        f"- native/bounded F1 artifacts: `{audit['native_run_count']}`",
        f"- native claim-ready artifacts: `{audit['native_claim_ready_run_count']}`",
        f"- proxy F1 artifacts: `{audit['proxy_run_count']}`",
        "",
        "## Truth Tables",
        "",
        "| truth table | sheet | pathways | positives | file |",
        "|---|---|---:|---:|---|",
    ]
    for row in audit.get("truth_tables", []):
        lines.append(
            "| {truth_table} | {sheet_name} | {pathway_count} | {positive_count} | `{path}` |".format(
                **row
            )
        )

    lines.extend(
        [
            "",
            "## Claim Gate",
            "",
        ]
    )
    for item in audit["scorer_contract"]["claim_ready_requires"]:
        lines.append(f"- {item}")

    target_summary = audit.get("target_summary") or {}
    if target_summary:
        lines.extend(
            [
                "",
                "## Paper Target Summary",
                "",
                f"- target file: `{target_summary.get('path')}`",
                f"- target row count: `{target_summary.get('row_count')}`",
                f"- comparison statuses: `{', '.join(target_summary.get('comparison_statuses', []))}`",
            ]
        )

    lines.extend(
        [
            "",
            "## Best Native/Bounded F1 By Truth Table",
            "",
            "| truth table | tool | run | F1 | precision | recall | claim-ready | failure reasons |",
            "|---|---|---|---:|---:|---:|---|---|",
        ]
    )
    for row in audit.get("best_native_by_truth_table", []):
        lines.append(
            "| {truth_table} | {tool} | `{run_id}` | {f1:.6f} | {precision:.6f} | {recall:.6f} | {benchmark_claim_ready} | {reasons} |".format(
                truth_table=row["truth_table"],
                tool=row["tool"],
                run_id=row["run_id"],
                f1=row["f1"],
                precision=row["precision"],
                recall=row["recall"],
                benchmark_claim_ready=row["benchmark_claim_ready"],
                reasons=", ".join(row.get("claim_gate_failures", [])),
            )
        )

    lines.extend(
        [
            "",
            "## Tool Summary",
            "",
            "| tool | runs | best F1 | claim-ready runs | truth tables |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for row in audit.get("tool_summary", []):
        lines.append(
            "| {tool} | {run_count} | {best_f1:.6f} | {claim_ready_count} | {truth_tables} |".format(
                tool=row["tool"],
                run_count=row["run_count"],
                best_f1=row["best_f1"],
                claim_ready_count=row["claim_ready_count"],
                truth_tables=", ".join(row["truth_tables"]),
            )
        )

    if audit.get("claim_gate_failure_counts"):
        lines.extend(["", "## Claim Gate Failure Counts", ""])
        for key, value in audit["claim_gate_failure_counts"].items():
            lines.append(f"- `{key}`: `{value}`")

    if audit.get("best_proxy_by_truth_table"):
        lines.extend(
            [
                "",
                "## Proxy F1 Rows",
                "",
                "Proxy rows validate scorer plumbing only and are not benchmark method outputs.",
                "",
                "| truth table | run | F1 | precision | recall |",
                "|---|---|---:|---:|---:|",
            ]
        )
        for row in audit["best_proxy_by_truth_table"]:
            lines.append(
                "| {truth_table} | `{run_id}` | {f1:.6f} | {precision:.6f} | {recall:.6f} |".format(
                    **row
                )
            )

    lines.extend(["", "## Next Required Actions", ""])
    for item in audit.get("next_required_actions", []):
        lines.append(f"- {item}")

    if audit.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        for warning in audit["warnings"]:
            lines.append(f"- {warning}")
    return "\n".join(lines) + "\n"


def _load_truth_tables(root: Path) -> list[dict[str, Any]]:
    truth_root = root / "data/derived/_audits/cell_communication_trials"
    rows = []
    for path in sorted(truth_root.glob("table_s*_pathway_truth.v1.json")):
        payload = _read_json(path)
        rows.append(
            {
                "truth_table": _truth_table_id(path, payload),
                "sheet_name": str(payload.get("sheet_name") or ""),
                "pathway_count": int(payload.get("pathway_count") or len(payload.get("pathways") or [])),
                "positive_count": int(payload.get("positive_count") or _positive_count(payload)),
                "path": path.as_posix(),
            }
        )
    return rows


def _load_target_summary(root: Path) -> dict[str, Any]:
    path = root / "data/targets/cell_communication/cell_communication_target_to_beat.json"
    if not path.exists():
        return {}
    payload = _read_json(path)
    rows = payload.get("rows") or payload.get("targets") or []
    statuses = sorted(
        {
            str(row.get("comparison_status"))
            for row in rows
            if isinstance(row, dict) and row.get("comparison_status")
        }
    )
    return {
        "path": path.as_posix(),
        "schema_version": payload.get("schema_version"),
        "row_count": int(payload.get("row_count") or len(rows)),
        "comparison_statuses": statuses,
    }


def _collect_native_runs(root: Path, outputs_root: Path) -> list[dict[str, Any]]:
    runs = []
    if not outputs_root.exists():
        return runs
    for metrics_path in sorted(outputs_root.rglob("native_pathway_f1.v1.json")):
        metrics = _read_json(metrics_path)
        run_dir = metrics_path.parent
        summary_path = run_dir / "cci_native_trial_summary.v1.json"
        prediction_path = _path_from_payload(root, metrics.get("prediction_json")) or (
            run_dir / "native_pathway_predictions.v1.json"
        )
        summary = _read_json(summary_path) if summary_path.exists() else {}
        prediction = _read_json(prediction_path) if prediction_path.exists() else {}
        runs.append(
            _build_run_row(
                root=root,
                run_dir=run_dir,
                metrics_path=metrics_path,
                metrics=metrics,
                summary=summary,
                prediction=prediction,
                summary_path=summary_path if summary_path.exists() else None,
                prediction_path=prediction_path if prediction_path.exists() else None,
                evidence_family="native_or_bounded",
            )
        )
    return runs


def _collect_proxy_runs(root: Path) -> list[dict[str, Any]]:
    proxy_root = root / "data/derived/_audits/cell_communication_trials"
    runs = []
    for metrics_path in sorted(proxy_root.rglob("*proxy_pathway_f1.v1.json")):
        metrics = _read_json(metrics_path)
        prediction_path = _path_from_payload(root, metrics.get("prediction_csv"))
        prediction = {}
        prediction_json = metrics_path.with_name(metrics_path.name.replace("_pathway_f1.v1.json", "_pathway_predictions.v1.json"))
        if prediction_json.exists():
            prediction = _read_json(prediction_json)
        runs.append(
            _build_run_row(
                root=root,
                run_dir=metrics_path.parent,
                metrics_path=metrics_path,
                metrics=metrics,
                summary={},
                prediction=prediction,
                summary_path=None,
                prediction_path=prediction_path if prediction_path and prediction_path.exists() else None,
                evidence_family="proxy",
            )
        )
    return runs


def _next_required_actions(claim_ready_runs: list[dict[str, Any]]) -> list[str]:
    if claim_ready_runs:
        return [
            "Treat only the listed claim-ready runs as Benchmarking-CCI evidence; do not generalize them beyond their audited dataset/truth-table/tool scope.",
            "Compare claim-ready DLPFC/Table S2 SpaCCI and CellPhoneDB artifacts against the paper target table without weakening the scorer gate.",
            "For Table S1/S3/S4 or additional tools, generate new paper-aligned pathway-level predictions with statistical/permutation/significance filtering and dataset/config provenance before making benchmark claims.",
            "Keep COMMOT/SpatialDM/CellChat/LR-coexpression bridge outputs labeled as bounded or route evidence until each run reports benchmark_claim_ready=true.",
        ]
    return [
        "Choose a Benchmarking-CCI dataset/truth table and reproduce a paper-aligned method configuration.",
        "Generate method pathway-level predictions with statistical/permutation/significance filtering and dataset/config provenance.",
        "Run the existing cell_communication_pathway_f1.v1 scorer and require benchmark_claim_ready=true before reporting leaderboard performance.",
        "Keep COMMOT/SpatialDM/CellPhoneDB/CellChat bridge outputs labeled as bounded or route evidence until the claim gate passes.",
    ]


def _build_run_row(
    *,
    root: Path,
    run_dir: Path,
    metrics_path: Path,
    metrics: dict[str, Any],
    summary: dict[str, Any],
    prediction: dict[str, Any],
    summary_path: Path | None,
    prediction_path: Path | None,
    evidence_family: str,
) -> dict[str, Any]:
    claim_gate = metrics.get("claim_gate") or prediction.get("claim_gate") or summary.get("claim_gate") or {}
    benchmark_claim_ready = bool(
        metrics.get("benchmark_claim_ready")
        or prediction.get("benchmark_claim_ready")
        or summary.get("benchmark_claim_ready")
    )
    truth_json = metrics.get("pathway_truth_json") or prediction.get("pathway_truth_json")
    truth_table = _truth_table_id(_path_from_payload(root, truth_json), metrics)
    tool = summary.get("tool") or _infer_tool(run_dir, prediction, metrics)
    failures = _claim_gate_failures(
        claim_gate=claim_gate,
        metrics=metrics,
        prediction=prediction,
        summary=summary,
        benchmark_claim_ready=benchmark_claim_ready,
        evidence_family=evidence_family,
    )
    return {
        "run_id": _relative_to_root(root, run_dir),
        "tool": tool,
        "truth_table": truth_table,
        "truth_sheet_name": str(metrics.get("truth_sheet_name") or ""),
        "dataset_id": summary.get("dataset_id") or prediction.get("dataset_id"),
        "evidence_family": evidence_family,
        "prediction_evidence_level": metrics.get("prediction_evidence_level")
        or prediction.get("evidence_level")
        or summary.get("prediction_evidence_level"),
        "benchmark_claim_ready": benchmark_claim_ready,
        "paper_aligned": bool(metrics.get("paper_aligned") or prediction.get("paper_aligned") or summary.get("paper_aligned")),
        "f1": float(metrics.get("f1") or summary.get("f1") or 0.0),
        "precision": float(metrics.get("precision") or summary.get("precision") or 0.0),
        "recall": float(metrics.get("recall") or summary.get("recall") or 0.0),
        "tp": int(metrics.get("tp") or 0),
        "fp": int(metrics.get("fp") or 0),
        "fn": int(metrics.get("fn") or 0),
        "tn": int(metrics.get("tn") or 0),
        "n_truth_pathways": int(metrics.get("n_truth_pathways") or prediction.get("n_pathway_predictions") or 0),
        "n_matched_truth_pathways": int(metrics.get("n_matched_truth_pathways") or 0),
        "n_predictions": int(metrics.get("n_predictions") or prediction.get("n_pathway_predictions") or 0),
        "n_selected_lr_rows": int(summary.get("n_selected_lr_rows") or prediction.get("n_selected_lr_rows") or 0),
        "n_predicted_positive": int(summary.get("n_predicted_positive") or prediction.get("n_predicted_positive") or 0),
        "selection_rule": prediction.get("selection_rule"),
        "pvalue_column": prediction.get("pvalue_column"),
        "score_column": prediction.get("score_column"),
        "claim_gate": claim_gate,
        "claim_gate_failures": failures,
        "metrics_json": metrics_path.as_posix(),
        "summary_json": summary_path.as_posix() if summary_path else None,
        "prediction_json_or_csv": prediction_path.as_posix() if prediction_path else None,
    }


def _claim_gate_failures(
    *,
    claim_gate: dict[str, Any],
    metrics: dict[str, Any],
    prediction: dict[str, Any],
    summary: dict[str, Any],
    benchmark_claim_ready: bool,
    evidence_family: str,
) -> list[str]:
    if benchmark_claim_ready:
        return []
    failures: list[str] = []
    if evidence_family == "proxy":
        failures.append("proxy_or_lr_derived_prediction")

    paper_aligned = claim_gate.get("paper_aligned_input", claim_gate.get("paper_aligned"))
    if paper_aligned is False or not (metrics.get("paper_aligned") or prediction.get("paper_aligned") or summary.get("paper_aligned")):
        failures.append("missing_paper_aligned_true")

    dataset_present = claim_gate.get("dataset_id_present")
    if dataset_present is False:
        failures.append("missing_paper_aligned_dataset_id")

    method_config_present = claim_gate.get("method_config_present")
    if method_config_present is False:
        failures.append("missing_paper_aligned_method_config")

    not_benchmark = claim_gate.get("not_benchmark_method_output")
    if not_benchmark is True or prediction.get("not_benchmark_method_output") is True or metrics.get("not_benchmark_method_output") is True:
        failures.append("marked_not_benchmark_method_output")

    has_statistical_filter = claim_gate.get("has_statistical_filter")
    if has_statistical_filter is False or prediction.get("pvalue_column") is None:
        failures.append("missing_generic_pvalue_or_qvalue_filter")

    if not claim_gate:
        failures.append("missing_explicit_claim_gate")

    return sorted(set(failures))


def _summarize_by_tool(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in runs:
        grouped[run["tool"]].append(run)
    rows = []
    for tool, items in grouped.items():
        rows.append(
            {
                "tool": tool,
                "run_count": len(items),
                "best_f1": max(float(item["f1"]) for item in items) if items else 0.0,
                "claim_ready_count": sum(1 for item in items if item["benchmark_claim_ready"]),
                "truth_tables": sorted({item["truth_table"] for item in items}),
            }
        )
    return sorted(rows, key=lambda row: (-row["best_f1"], row["tool"]))


def _best_by_truth_table(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    best: dict[str, dict[str, Any]] = {}
    for run in runs:
        table = run["truth_table"]
        if table not in best or float(run["f1"]) > float(best[table]["f1"]):
            best[table] = run
    return sorted(
        [
            {
                "truth_table": table,
                "tool": row["tool"],
                "run_id": row["run_id"],
                "f1": row["f1"],
                "precision": row["precision"],
                "recall": row["recall"],
                "benchmark_claim_ready": row["benchmark_claim_ready"],
                "claim_gate_failures": row.get("claim_gate_failures", []),
            }
            for table, row in best.items()
        ],
        key=lambda row: row["truth_table"],
    )


def _truth_table_id(path: Path | None, payload: dict[str, Any] | None = None) -> str:
    payload = payload or {}
    sheet_name = str(payload.get("truth_sheet_name") or payload.get("sheet_name") or "").strip()
    if sheet_name:
        return sheet_name.lower().replace(" ", "_")
    if path is not None:
        name = path.name.lower()
        for table in ("table_s1", "table_s2", "table_s3", "table_s4"):
            if table in name:
                return table
    return "unknown"


def _positive_count(payload: dict[str, Any]) -> int:
    pathways = payload.get("pathways") or []
    return sum(1 for row in pathways if isinstance(row, dict) and row.get("is_positive"))


def _infer_tool(run_dir: Path, prediction: dict[str, Any], metrics: dict[str, Any]) -> str:
    text = " ".join(
        str(value)
        for value in [
            run_dir.as_posix(),
            prediction.get("lr_csv"),
            metrics.get("prediction_csv"),
        ]
        if value
    ).lower()
    if "cellphonedb" in text:
        return "cellphonedb"
    if "cellchat" in text:
        return "cellchat"
    if "spatialdm" in text:
        return "spatialdm"
    if "commot" in text or "native_topk" in text:
        return "commot"
    return "unknown"


def _path_from_payload(root: Path, value: Any) -> Path | None:
    if not value:
        return None
    path = Path(str(value))
    return path if path.is_absolute() else root / path


def _relative_to_root(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
