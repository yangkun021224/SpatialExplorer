#!/usr/bin/env python3
"""Build a Core7 real-data tool authenticity audit from the Agent matrix.

This audit is stricter than the Agent gap matrix.  The gap matrix answers
"does a retained Agent/bridge/contract route exist?".  This file answers
"what kind of evidence is that route, and should we trust it as a real
algorithm-on-real-data execution?".
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "core7_tool_authenticity_audit.v1"

CORE7_FUNCTIONS = [
    "quality_control",
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "pathway_enrichment",
    "cell_communication",
]

RETAINED_PREDICTION_DECONV_TOOLS = {
    "berglund",
    "dstg",
    "nmfreg",
    "sd2",
    "spicemix",
    "stereoscope",
    "stride",
}
DECONV_ORIGINAL_EVIDENCE_OVERRIDES = {
    "nmfreg": {
        "path": "outputs/overnight_20260609_fresh_full70/deconvolution/nmfreg/agent_function_result_contract.v1.json",
        "mode": "nmfreg_nmf_nnls_original",
        "note": "Fresh bounded Agent run executed the NMFreg tutorial core NMF+NNLS algorithm and wrote deconvolution_result.v1.",
    },
    "stereoscope": {
        "path": "outputs/overnight_20260609_fresh_full70/deconvolution/stereoscope/agent_function_result_contract.v1.json",
        "mode": "stereoscope_original",
        "note": "Fresh bounded Agent run executed the local stereoscope stsc.run entrypoint and wrote deconvolution_result.v1.",
    },
    "stride": {
        "path": "outputs/overnight_20260609_fresh_full70/deconvolution/stride/agent_function_result_contract.v1.json",
        "mode": "stride_topic_model_original",
        "note": "Fresh bounded Agent run executed the local STRIDE topic-model Deconvolve entrypoint and wrote deconvolution_result.v1.",
    },
}

CELL_TYPE_ROUTE_ONLY_TOOLS = {"celldex", "sctype", "spatialanno"}
CCI_SCHEMA_ONLY_TOOLS = {"cellnest"}
CCI_BRIDGE_PROXY_METRIC_TOOLS = {"commot_lr_coexpression"}
SDD_BOUNDED_CAVEAT_TOOLS = {"mender", "spaceflow", "stlearn"}
SUPPORT_OR_RESOURCE_ROWS = {
    ("spatial_variable_genes", "spatialexperiment"),
    ("spatial_variable_genes", "squidpy"),
    ("deconvolution", "giotto"),
    ("deconvolution", "scvi"),
    ("pathway_enrichment", "msigdbr"),
}
EXTERNAL_RESOURCE_BLOCKERS = {
    ("cell_type_annotation", "azimuth"): [
        "Azimuth reference bundle containing ref.Rds and idx.annoy, or a local AzimuthData reference"
    ],
    ("spatial_domain_detection", "nicheformer"): [
        "baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt",
        "Ensembl-aligned input h5ad or reliable gene-symbol-to-Ensembl mapping",
    ],
}
SEMANTIC_MISMATCH_ROWS = {
    ("spatial_domain_detection", "bayestme"):
        "Installed BayesTME API exposes deconvolution/spatial transcriptional programs, not native SDD domain clustering."
}


CSV_FIELDS = [
    "function",
    "tool",
    "agent_connected",
    "gap_matrix_status",
    "authenticity_status",
    "real_algorithm_execution",
    "real_data_input",
    "bounded_subset",
    "from_raw_input_to_output",
    "metric_evidence_level",
    "needs_user_resource",
    "rerun_priority",
    "risk_flags",
    "required_resources",
    "primary_evidence",
]


def build_core7_authenticity_audit(root: Path, *, matrix_path: Path) -> dict[str, Any]:
    root = Path(root)
    matrix_path = matrix_path if matrix_path.is_absolute() else root / matrix_path
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))

    rows = []
    for matrix_row in matrix.get("rows") or []:
        function = str(matrix_row.get("function") or "")
        if function not in CORE7_FUNCTIONS:
            continue
        rows.append(_audit_row(matrix_row, root=root))

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": "core7_real_data_tool_authenticity_audit_excluding_grn",
        "source_matrix": _relative(root, matrix_path),
        "summary": _build_summary(rows),
        "functions": _summarize_functions(rows),
        "rows": rows,
        "guardrails": [
            "Agent-connected is not automatically equivalent to full original-algorithm execution.",
            "Retained prediction CSV contracts validate existing prediction tables and require separate original-algorithm reruns.",
            "Coordinate-mapping, route/schema, bridge/proxy-metric, support/resource, and semantic-mismatch rows are explicitly separated.",
            "External downloads expected to take more than two minutes should be requested from the user rather than started automatically.",
        ],
    }


def _audit_row(row: dict[str, Any], *, root: Path | None = None) -> dict[str, Any]:
    function = str(row.get("function") or "")
    tool = str(row.get("tool") or "")
    key = (function, tool)
    gap_status = str(row.get("status") or "")
    agent_connected = bool(row.get("agent_connected"))
    metric_available = bool(row.get("metric_evidence_available"))
    reason = str(row.get("reason") or "")
    primary_evidence = _primary_evidence(row)

    audit = {
        "function": function,
        "tool": tool,
        "agent_connected": agent_connected,
        "metric_evidence_available": metric_available,
        "gap_matrix_status": gap_status,
        "gap_matrix_reason": reason,
        "authenticity_status": "",
        "real_algorithm_execution": "unknown",
        "real_data_input": "unknown",
        "bounded_subset": "unknown",
        "from_raw_input_to_output": "unknown",
        "metric_evidence_level": "none",
        "benchmark_claim_ready": False,
        "leaderboard_claim_ready": False,
        "needs_user_resource": False,
        "required_resources": [],
        "rerun_priority": "none",
        "risk_flags": [],
        "primary_evidence": primary_evidence,
        "agent_evidence": row.get("agent_evidence") or [],
        "agent_blocked_evidence": row.get("agent_blocked_evidence") or [],
        "metric_evidence": row.get("metric_evidence") or [],
        "notes": [],
    }

    if gap_status == "proxy_or_fallback_not_counted":
        _set(
            audit,
            authenticity_status="proxy_or_fallback_not_counted",
            real_algorithm_execution="no_proxy_or_fallback",
            real_data_input="not_claimed",
            bounded_subset="not_claimed",
            from_raw_input_to_output="no",
            metric_evidence_level="none",
            rerun_priority="do_not_count_without_native_route",
            risk_flags=["proxy_or_fallback"],
        )
        audit["notes"].append("Tracked for provenance only; excluded from real-tool counts.")
        return audit

    if key in SUPPORT_OR_RESOURCE_ROWS:
        _set(
            audit,
            authenticity_status="support_or_resource_not_independent_tool",
            real_algorithm_execution="not_independent_tool",
            real_data_input="not_applicable",
            bounded_subset="not_applicable",
            from_raw_input_to_output="not_applicable",
            metric_evidence_level="none",
            rerun_priority="not_a_standalone_rerun_target",
            risk_flags=["support_or_resource_row"],
        )
        audit["notes"].append("Support/resource/framework row; do not force-count as an independent tool.")
        return audit

    if key in SEMANTIC_MISMATCH_ROWS:
        _set(
            audit,
            authenticity_status="semantic_mismatch_not_counted",
            real_algorithm_execution="not_applicable_to_claimed_function",
            real_data_input="not_applicable",
            bounded_subset="not_applicable",
            from_raw_input_to_output="no",
            metric_evidence_level="none",
            rerun_priority="blocked_semantic_decision",
            risk_flags=["semantic_mismatch"],
        )
        audit["notes"].append(SEMANTIC_MISMATCH_ROWS[key])
        return audit

    if key in EXTERNAL_RESOURCE_BLOCKERS:
        _set(
            audit,
            authenticity_status="blocked_missing_external_resource",
            real_algorithm_execution="blocked_before_native_output",
            real_data_input="resource_blocked",
            bounded_subset="planned_bounded",
            from_raw_input_to_output="no",
            metric_evidence_level="none",
            needs_user_resource=True,
            required_resources=EXTERNAL_RESOURCE_BLOCKERS[key],
            rerun_priority="needs_user_resource_then_rerun",
            risk_flags=["missing_external_resource"],
        )
        return audit

    original_override = _deconvolution_original_evidence_override(root or Path("."), function, tool)
    if original_override:
        _set(
            audit,
            authenticity_status="bounded_real_data_algorithm_execution",
            real_algorithm_execution="yes_bounded_original_adapter",
            real_data_input="real_spatial_reference_subset",
            bounded_subset="yes",
            from_raw_input_to_output="yes_bounded",
            metric_evidence_level="bounded_original_agent_contract_evidence",
            rerun_priority="low_or_medium_expand_scale",
            risk_flags=["bounded_not_full_leaderboard"],
            primary_evidence=original_override["path"],
        )
        audit["notes"].append(original_override["note"])
        audit["agent_evidence"] = list(audit["agent_evidence"]) + [original_override["path"]]
        return audit

    if tool in RETAINED_PREDICTION_DECONV_TOOLS and function == "deconvolution":
        _set(
            audit,
            authenticity_status="retained_prediction_validation_only",
            real_algorithm_execution="no_current_original_algorithm_execution",
            real_data_input="retained_prediction_csv",
            bounded_subset="seqfish10000_retained_predictions",
            from_raw_input_to_output="no",
            metric_evidence_level="real_gt_rescoring_of_retained_predictions" if metric_available else "none",
            rerun_priority="high_original_algorithm_rerun",
            risk_flags=["retained_prediction_csv", "not_original_algorithm_rerun"],
        )
        audit["notes"].append("Validates and normalizes existing prediction tables; does not prove current original tool execution.")
        return audit

    if function == "cell_type_annotation" and tool == "celltrek":
        _set(
            audit,
            authenticity_status="coordinate_mapping_evidence_only",
            real_algorithm_execution="bounded_coordinate_mapping_route",
            real_data_input="real_reference_and_spatial_subset",
            bounded_subset="yes",
            from_raw_input_to_output="partial",
            metric_evidence_level="coordinate_mapping_no_spot_label_metric",
            rerun_priority="medium_full_celltrek_workflow_if_needed",
            risk_flags=["not_spot_label_accuracy", "coordinate_mapping_not_classification"],
        )
        audit["notes"].append("CellTrek maps scRNA cells to spatial coordinates; do not compare as spot label Accuracy/F1.")
        return audit

    if function == "cell_type_annotation" and tool in CELL_TYPE_ROUTE_ONLY_TOOLS:
        _set(
            audit,
            authenticity_status="bounded_route_output_metric_low_claim",
            real_algorithm_execution="bounded_adapter_execution",
            real_data_input="real_merfish_retina_subset",
            bounded_subset="yes",
            from_raw_input_to_output="yes_bounded",
            metric_evidence_level="bounded_truth_label_metric_not_leaderboard" if metric_available else "route_only",
            rerun_priority="medium_quality_rerun_or_reference_alignment",
            risk_flags=["weak_label_space_match", "not_leaderboard_claim"],
        )
        return audit

    if function == "cell_communication" and tool in CCI_SCHEMA_ONLY_TOOLS:
        _set(
            audit,
            authenticity_status="bounded_route_schema_evidence",
            real_algorithm_execution="bounded_adapter_execution",
            real_data_input="real_or_retained_bounded_subset",
            bounded_subset="yes",
            from_raw_input_to_output="partial",
            metric_evidence_level="route_schema_metric_table" if metric_available else "route_schema_only",
            rerun_priority="medium_full_workflow_or_benchmark_rerun",
            risk_flags=["not_full_leaderboard", "route_schema_evidence_only"],
        )
        return audit

    if function == "cell_communication" and tool in CCI_BRIDGE_PROXY_METRIC_TOOLS:
        _set(
            audit,
            authenticity_status="bounded_bridge_or_proxy_metric_evidence",
            real_algorithm_execution="bridge_execution_not_full_native_algorithm",
            real_data_input="real_or_retained_bounded_subset",
            bounded_subset="yes",
            from_raw_input_to_output="partial",
            metric_evidence_level="bounded_proxy_pathway_recovery_metric" if metric_available else "route_only",
            rerun_priority="medium_native_algorithm_rerun",
            risk_flags=["bridge_proxy_metric", "not_full_native_algorithm"],
        )
        return audit

    if function == "spatial_domain_detection" and tool in SDD_BOUNDED_CAVEAT_TOOLS:
        _set(
            audit,
            authenticity_status="bounded_real_data_algorithm_execution_with_caveat",
            real_algorithm_execution="bounded_or_partial_native_execution",
            real_data_input="real_benchmarkst_subset",
            bounded_subset="yes",
            from_raw_input_to_output="yes_bounded_with_caveat",
            metric_evidence_level="bounded_retained_output_metric" if metric_available else "route_only",
            rerun_priority="medium_full_workflow_rerun",
            risk_flags=["bounded_caveat"],
        )
        return audit

    if agent_connected:
        _set(
            audit,
            authenticity_status="bounded_real_data_algorithm_execution",
            real_algorithm_execution="yes_bounded",
            real_data_input=_real_data_label(function),
            bounded_subset="yes",
            from_raw_input_to_output="yes_bounded",
            metric_evidence_level="bounded_metric_or_contract_evidence" if metric_available else "route_schema_only",
            rerun_priority="low_or_medium_expand_scale",
            risk_flags=["bounded_not_full_leaderboard"],
        )
        if function == "quality_control":
            audit["metric_evidence_level"] = "bounded_qc_contract_metric_no_gt_leaderboard"
        if function == "pathway_enrichment":
            audit["metric_evidence_level"] = "bounded_pathway_recovery_or_contract_metric"
        return audit

    _set(
        audit,
        authenticity_status="unconnected_or_unclassified",
        real_algorithm_execution="no_retained_agent_execution",
        real_data_input="unknown",
        bounded_subset="unknown",
        from_raw_input_to_output="no",
        metric_evidence_level="none",
        rerun_priority="triage",
        risk_flags=["unclassified"],
    )
    return audit


def _deconvolution_original_evidence_override(root: Path, function: str, tool: str) -> dict[str, Any] | None:
    if function != "deconvolution":
        return None
    override = DECONV_ORIGINAL_EVIDENCE_OVERRIDES.get(tool)
    if not override:
        return None
    path = root / override["path"]
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if payload.get("status") != "passed":
        return None
    metrics = payload.get("metrics") or {}
    if metrics.get("mode") != override["mode"]:
        return None
    return override


def _set(audit: dict[str, Any], **updates: Any) -> None:
    for key, value in updates.items():
        audit[key] = value


def _real_data_label(function: str) -> str:
    return {
        "quality_control": "real_raw_or_spatial_count_subset",
        "spatial_domain_detection": "real_benchmarkst_or_dlpfc_subset",
        "spatial_variable_genes": "real_spatial_expression_subset",
        "cell_type_annotation": "real_merfish_retina_or_reference_subset",
        "deconvolution": "real_spatial_reference_subset",
        "pathway_enrichment": "real_expression_plus_gene_sets",
        "cell_communication": "real_or_retained_cci_dataset_subset",
    }.get(function, "unknown")


def _primary_evidence(row: dict[str, Any]) -> str:
    for key in ("agent_evidence", "metric_evidence", "agent_blocked_evidence"):
        values = row.get(key) or []
        if values:
            return str(values[0])
    return ""


def _build_summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    statuses = Counter(row["authenticity_status"] for row in rows)
    return {
        "function_count": len({row["function"] for row in rows}),
        "tool_row_count": len(rows),
        "agent_connected_count": sum(1 for row in rows if row["agent_connected"]),
        "bounded_real_data_algorithm_execution_count": statuses["bounded_real_data_algorithm_execution"],
        "bounded_real_data_algorithm_execution_with_caveat_count": statuses[
            "bounded_real_data_algorithm_execution_with_caveat"
        ],
        "retained_prediction_validation_only_count": statuses["retained_prediction_validation_only"],
        "bounded_route_schema_evidence_count": statuses["bounded_route_schema_evidence"],
        "bounded_bridge_or_proxy_metric_evidence_count": statuses["bounded_bridge_or_proxy_metric_evidence"],
        "coordinate_mapping_evidence_only_count": statuses["coordinate_mapping_evidence_only"],
        "proxy_or_fallback_not_counted_count": statuses["proxy_or_fallback_not_counted"],
        "support_or_resource_not_independent_tool_count": statuses["support_or_resource_not_independent_tool"],
        "blocked_missing_external_resource_count": statuses["blocked_missing_external_resource"],
        "semantic_mismatch_not_counted_count": statuses["semantic_mismatch_not_counted"],
        "needs_user_resource_count": sum(1 for row in rows if row["needs_user_resource"]),
        "high_original_algorithm_rerun_count": sum(
            1 for row in rows if row["rerun_priority"] == "high_original_algorithm_rerun"
        ),
    }


def _summarize_functions(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_function: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_function[row["function"]].append(row)
    summary = []
    for function in CORE7_FUNCTIONS:
        function_rows = by_function.get(function, [])
        if not function_rows:
            continue
        statuses = Counter(row["authenticity_status"] for row in function_rows)
        summary.append(
            {
                "function": function,
                "tool_count": len(function_rows),
                "agent_connected_count": sum(1 for row in function_rows if row["agent_connected"]),
                "bounded_real_execution_count": statuses["bounded_real_data_algorithm_execution"]
                + statuses["bounded_real_data_algorithm_execution_with_caveat"],
                "retained_prediction_validation_only_count": statuses["retained_prediction_validation_only"],
                "needs_user_resource_count": sum(1 for row in function_rows if row["needs_user_resource"]),
                "proxy_or_fallback_not_counted_count": statuses["proxy_or_fallback_not_counted"],
                "support_or_semantic_not_counted_count": statuses["support_or_resource_not_independent_tool"]
                + statuses["semantic_mismatch_not_counted"],
            }
        )
    return summary


def render_markdown(audit: dict[str, Any]) -> str:
    summary = audit["summary"]
    lines = [
        "# Core7 Tool Authenticity Audit",
        "",
        "This audit is stricter than Agent route coverage. It separates true bounded real-data execution from retained prediction validation, proxy/fallback, support/resource rows, and missing external resources.",
        "",
        "## Summary",
        "",
    ]
    for key, value in summary.items():
        lines.append(f"- {key}: `{value}`")
    lines.extend(
        [
            "",
            "## Function Summary",
            "",
            "| function | tools | Agent | bounded real execution | retained prediction only | needs user resource | proxy | support/semantic not counted |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in audit["functions"]:
        lines.append(
            "| {function} | {tool_count} | {agent_connected_count} | {bounded_real_execution_count} | {retained_prediction_validation_only_count} | {needs_user_resource_count} | {proxy_or_fallback_not_counted_count} | {support_or_semantic_not_counted_count} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## Tool Rows",
            "",
            "| function | tool | Agent | authenticity | algorithm | data | metric level | rerun priority | risk flags |",
            "|---|---|---:|---|---|---|---|---|---|",
        ]
    )
    for row in audit["rows"]:
        lines.append(
            "| {function} | `{tool}` | {agent} | `{auth}` | `{algo}` | `{data}` | `{metric}` | `{priority}` | {flags} |".format(
                function=row["function"],
                tool=row["tool"],
                agent="yes" if row["agent_connected"] else "no",
                auth=row["authenticity_status"],
                algo=row["real_algorithm_execution"],
                data=row["real_data_input"],
                metric=row["metric_evidence_level"],
                priority=row["rerun_priority"],
                flags=", ".join(row["risk_flags"]),
            )
        )
    lines.extend(
        [
            "",
            "## User Resource Requests",
            "",
            "| function | tool | required resources | evidence |",
            "|---|---|---|---|",
        ]
    )
    for row in audit["rows"]:
        if row["needs_user_resource"]:
            lines.append(
                "| {function} | `{tool}` | {resources} | {evidence} |".format(
                    function=row["function"],
                    tool=row["tool"],
                    resources="<br>".join(row["required_resources"]),
                    evidence=row["primary_evidence"],
                )
            )
    return "\n".join(lines) + "\n"


def write_csv(audit: dict[str, Any], out_csv: Path) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in audit["rows"]:
            writer.writerow(
                {
                    field: _csv_value(row.get(field))
                    for field in CSV_FIELDS
                }
            )


def _csv_value(value: Any) -> str:
    if isinstance(value, list):
        return "; ".join(str(item) for item in value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    return str(value)


def _relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--matrix", type=Path, default=Path("docs/agent_tool_gap_matrix_20260606.v1.json"))
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    args = parser.parse_args()

    audit = build_core7_authenticity_audit(args.root, matrix_path=args.matrix)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(render_markdown(audit), encoding="utf-8")
    write_csv(audit, args.out_csv)

    summary = audit["summary"]
    print(
        "core7_rows={tool_row_count} agent_connected={agent_connected_count} "
        "bounded_real={bounded_real_data_algorithm_execution_count} "
        "retained_prediction_only={retained_prediction_validation_only_count} "
        "needs_user_resource={needs_user_resource_count}".format(**summary)
    )


if __name__ == "__main__":
    main()
