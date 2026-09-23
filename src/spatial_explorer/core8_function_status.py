"""Core8 function-level readiness and metric status matrix."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "core8_function_status_matrix.v1"
FUNCTION_ORDER = [
    "quality_control",
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "pathway_enrichment",
    "cell_communication",
    "gene_regulatory_network",
]
BENCHMARK_READY_STATUSES = {
    "representative_benchmark_available",
    "single_function_benchmark_available",
    "bounded_full50_benchmark_available",
    "bounded_benchmark_available",
    "bounded_seqfish_metric_available_merfish_blocked",
    "paper_aligned_benchmark_claim_available",
    "paper_aligned_benchmark_claim_available_plus_bounded_proxy_metric",
}
CURRENT_CORE8_SMOKE_DIR = Path(
    "outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression"
)
LEGACY_CORE8_SMOKE_DIR = Path("outputs/core8_combined_bridge_smoke_script_20260604")


def build_core8_function_status_matrix(root: Path) -> dict[str, Any]:
    root = Path(root)
    contract_path = _first_existing(
        root,
        [
            CURRENT_CORE8_SMOKE_DIR / "core8_result_contract.v1.json",
            LEGACY_CORE8_SMOKE_DIR / "core8_result_contract.v1.json",
        ],
    )
    arbitration_path = _first_existing(
        root,
        [
            CURRENT_CORE8_SMOKE_DIR / "core8_result_arbitration.v1.json",
            LEGACY_CORE8_SMOKE_DIR / "core8_result_arbitration.v1.json",
        ],
    )
    contract = _read_json(contract_path, default={}) if contract_path is not None else {}
    arbitration = _read_json(arbitration_path, default={}) if arbitration_path is not None else {}
    svg_evidence = _read_json(
        root / "data/derived/_audits/svg_selection_evidence_20260603/svg_selection_evidence.v1.json",
        default={},
    )
    svg_expansion_evidence = _read_json(
        root / "data/derived/_audits/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json",
        default={},
    )
    svg_stereo_seq_control_evidence = _read_json(
        root
        / "data/derived/_audits/svg_stereo_seq_control_evidence_20260604/svg_stereo_seq_control_evidence.v1.json",
        default={},
    )
    cell_type_evidence = _read_json(
        root / "data/derived/_audits/cell_type_annotation_trials/cell_type_adapter_evidence.v1.json",
        default={},
    )
    deconv_gt_audit = _read_json(
        root / "data/derived/_audits/deconvolution_trials/deconvolution_gt_audit.v1.json",
        default={},
    )
    deconv_paper_metrics = _read_json(
        root / "data/derived/_audits/deconvolution_trials/deconvolution_paper_metrics.v1.json",
        default={},
    )
    stagate_metric_evidence = _read_json(
        root / "data/derived/_audits/sdd_trials/stagate_sdd_metric_evidence.v1.json",
        default={},
    )
    cci_claim_audit = _read_json(
        root / "data/derived/_audits/cell_communication_trials/cci_claim_readiness_audit.v1.json",
        default={},
    )
    cci_lr_metric_evidence = _read_json(
        root / "data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json",
        default={},
    )
    cellnest_metric_evidence = _read_json(
        root / "data/derived/_audits/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json",
        default={},
    )
    overnight_summary = _read_json(_latest_overnight_summary_path(root), default={})

    contract_rows = {
        row.get("function"): row
        for row in contract.get("results", [])
        if isinstance(row, dict) and row.get("function")
    }
    arbitration_rows = {
        row.get("function"): row
        for row in arbitration.get("selected_results", [])
        if isinstance(row, dict) and row.get("function")
    }

    functions = [
        _function_row(
            function,
            contract_rows.get(function, {}),
            arbitration_rows.get(function, {}),
            svg_evidence=svg_evidence,
            svg_expansion_evidence=svg_expansion_evidence,
            svg_stereo_seq_control_evidence=svg_stereo_seq_control_evidence,
            cell_type_evidence=cell_type_evidence,
            deconv_gt_audit=deconv_gt_audit,
            deconv_paper_metrics=deconv_paper_metrics,
            stagate_metric_evidence=stagate_metric_evidence,
            cci_claim_audit=cci_claim_audit,
            cci_lr_metric_evidence=cci_lr_metric_evidence,
            cellnest_metric_evidence=cellnest_metric_evidence,
            overnight_summary=overnight_summary,
            root=root,
        )
        for function in FUNCTION_ORDER
    ]
    smoke_passed_count = sum(1 for row in functions if row["minimal_bridge_smoke"] == "passed")
    full_benchmark_ready_count = sum(
        1 for row in functions if row["benchmark_status"] in BENCHMARK_READY_STATUSES
    )
    reporting_guardrails = _reporting_guardrails(arbitration, overnight_summary)

    return {
        "schema_version": SCHEMA_VERSION,
        "summary": {
            "function_count": len(functions),
            "minimal_bridge_smoke_passed_count": smoke_passed_count,
            "full_benchmark_ready_count": full_benchmark_ready_count,
            "full_benchmark_ready_count_label": (
                "bounded_or_narrow_claim_ready_function_specific_evidence_not_full_leaderboard"
            ),
            "note": (
                "Core8 has complete bounded bridge smoke evidence, including WT3/WT4 "
                "scANVI bridges with native COMMOT CCI selected 8/8 and six "
                "same-dataset derived-expression LR-coexpression CCI bridges selected 8/8. "
                "Full performance claims remain function-specific and are not represented "
                "by one global metric."
            ),
        },
        "reporting_guardrails": reporting_guardrails,
        "environment_isolation": {
            "sdd_legacy_environment": {
                "status": "separate_large_proven_environment",
                "reported_size": "200GB+",
                "compression_policy": "compress_later_only_after_separate_audit",
                "do_not_mix_with": ["core8_bridge_env", "benchmark_function_envs"],
            },
            "core8_bridge_env": {
                "status": "current_minimal_bridge_smoke_environment",
                "compression_policy": "do_not_compress_until_core8_docs_and_smokes_are_stable",
            },
            "benchmark_function_envs": {
                "status": "future_per_function_isolated_benchmark_environments",
                "compression_policy": "package_after_per_function_metrics_are_validated",
            },
        },
        "functions": functions,
    }


def render_core8_function_status_markdown(matrix: dict[str, Any]) -> str:
    lines = [
        "# Core8 Function Status Matrix",
        "",
        "This matrix separates full-pipeline smoke evidence from function-specific benchmark evidence.",
        "",
        "## Summary",
        "",
        f"- functions: `{matrix['summary']['function_count']}`",
        f"- minimal bridge smoke passed: `{matrix['summary']['minimal_bridge_smoke_passed_count']}`",
        "- functions with bounded or narrow claim-ready function-specific evidence, "
        "not full leaderboard readiness: "
        f"`{matrix['summary']['full_benchmark_ready_count']}`",
        f"- note: {matrix['summary']['note']}",
        "",
        "## Reporting Guardrails",
        "",
    ]
    guardrails = matrix.get("reporting_guardrails") or {}
    labels = guardrails.get("allowed_evidence_labels") or []
    if labels:
        lines.append(f"- evidence labels: `{', '.join(labels)}`")
    lines.append(
        "- core8 evidence summary consumed by reports: "
        f"`{guardrails.get('core8_evidence_summary_report_payload_consumed')}`"
    )
    lines.append(
        "- retained Core8 arbitration label counts: "
        f"`{json.dumps(guardrails.get('retained_core8_arbitration_label_counts') or {}, sort_keys=True)}`"
    )
    lines.extend(
        [
            "",
        "## Environment Isolation",
        "",
        ]
    )
    for name, policy in matrix["environment_isolation"].items():
        lines.append(f"- `{name}`: {policy['status']}; compression `{policy['compression_policy']}`")
    lines.extend(
        [
            "",
            "## Function Matrix",
            "",
            "This Core8 matrix is not the source of truth for current Agent/tool route coverage. "
            "Use `docs/AGENT_TOOL_GAP_MATRIX_20260606.md` for current per-tool Agent-connected counts.",
            "",
            "| function | bridge smoke | evidence label | contracted tool | benchmark status | primary metrics | best current tool | blocker/next gap |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for row in matrix["functions"]:
        lines.append(
            "| {function} | {minimal_bridge_smoke} | `{evidence_label}` | `{contracted_tool}` | {benchmark_status} | {metrics} | `{best}` | {gap} |".format(
                function=row["function"],
                minimal_bridge_smoke=row["minimal_bridge_smoke"],
                evidence_label=row.get("evidence_label") or "",
                contracted_tool=row.get("contracted_tool") or "",
                benchmark_status=row["benchmark_status"],
                metrics=", ".join(row.get("primary_metrics") or []),
                best=row.get("best_current_tool") or "",
                gap=row.get("blocking_reason") or row.get("next_gap") or "",
            )
        )
    return "\n".join(lines) + "\n"


def write_core8_function_status_matrix(
    root: Path,
    *,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> dict[str, Any]:
    matrix = build_core8_function_status_matrix(root)
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(matrix, indent=2, ensure_ascii=False), encoding="utf-8")
    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_core8_function_status_markdown(matrix), encoding="utf-8")
    return matrix


def _function_row(
    function: str,
    contract_row: dict[str, Any],
    arbitration_row: dict[str, Any],
    *,
    svg_evidence: dict[str, Any],
    svg_expansion_evidence: dict[str, Any],
    svg_stereo_seq_control_evidence: dict[str, Any],
    cell_type_evidence: dict[str, Any],
    deconv_gt_audit: dict[str, Any],
    deconv_paper_metrics: dict[str, Any],
    stagate_metric_evidence: dict[str, Any],
    cci_claim_audit: dict[str, Any],
    cci_lr_metric_evidence: dict[str, Any],
    cellnest_metric_evidence: dict[str, Any],
    overnight_summary: dict[str, Any],
    root: Path,
) -> dict[str, Any]:
    tool = contract_row.get("tool")
    arbitration_status = arbitration_row.get("arbitration_status")
    evidence_label = arbitration_row.get("evidence_label")
    if contract_row.get("status") == "passed" and not evidence_label:
        evidence_label = "bridge_smoke"
    if contract_row.get("status") == "passed" and not arbitration_status:
        arbitration_status = "primary_limited"
    base = {
        "function": function,
        "minimal_bridge_smoke": "passed" if contract_row.get("status") == "passed" else "missing",
        "contracted_tool": tool,
        "arbitration_status": arbitration_status,
        "evidence_label": evidence_label,
        "connected_or_smoked_tools": [tool] if tool else [],
        "primary_metrics": [],
        "benchmark_status": "smoke_only",
        "best_current_tool": tool,
        "best_metric_summary": {},
        "evidence_artifacts": [],
        "download_hints": [],
        "blocking_reason": "",
        "next_gap": "validate per-function benchmark metrics and tool selection policy",
    }

    if function == "spatial_domain_detection":
        stagate_metric_valid = _valid_stagate_metric_evidence(stagate_metric_evidence)
        best_metric_summary = {
            "four_representative_ari": [0.6465, 0.5587, 0.6361, 0.4304],
            "four_representative_nmi": [0.7445, 0.6769, 0.6065, 0.5644],
        }
        evidence_artifacts = []
        next_gap = "keep SDD environment isolated before later compression"
        if stagate_metric_valid:
            best_metric_summary["stagate_bounded_metric"] = stagate_metric_evidence.get("metrics")
            best_metric_summary["stagate_bounded_metric_claim_ready"] = stagate_metric_evidence.get(
                "benchmark_claim_ready"
            )
            best_metric_summary["stagate_bounded_metric_evidence_level"] = stagate_metric_evidence.get(
                "evidence_level"
            )
            evidence_artifacts.extend(
                [
                    "data/derived/_audits/sdd_trials/stagate_sdd_metric_evidence.v1.json",
                    "docs/STAGATE_SDD_METRIC_EVIDENCE_20260606.md",
                ]
            )
            next_gap = (
                "keep SDD environment isolated before later compression; STAGATE now has bounded retained-output "
                "ARI/NMI/PAS evidence, but it is not a paper-aligned STAGATE leaderboard run"
            )
        base.update(
            {
                "benchmark_status": "representative_benchmark_available",
                "primary_metrics": ["ARI", "NMI", "PAS"],
                "connected_or_smoked_tools": [
                    "graphst_domains",
                    "banksy_domains",
                    "stagate_domains",
                    "adept",
                    "bass",
                ],
                "contracted_tool": "graphst_domains/banksy_domains/stagate_domains/adept/bass",
                "best_current_tool": "graphst/banksy_by_dataset",
                "best_metric_summary": best_metric_summary,
                "evidence_artifacts": evidence_artifacts,
                "next_gap": next_gap,
            }
        )
    elif function == "spatial_variable_genes":
        overnight_svg = overnight_summary.get("svg_full50_sparkx_moran_100") or {}
        overnight_spanve = overnight_summary.get("svg_full50_spanve_100") or {}
        overnight_nnsvg = overnight_summary.get("svg_full49_nnsvg_100") or {}
        overnight_spatialde = overnight_summary.get("svg_spatialde_visium_mouse_brain_100_20260605") or {}
        overnight_spatialde_partial = overnight_summary.get("svg_spatialde_visium5_partial_100_20260605") or {}
        methods = svg_evidence.get("methods") or {}
        expansion_by_method = svg_expansion_evidence.get("by_method") or {}
        stereo_control_by_method = svg_stereo_seq_control_evidence.get("by_method") or {}
        if overnight_svg.get("summary"):
            summary_by_method = {
                str(row.get("method")): row
                for row in overnight_svg.get("summary") or []
                if isinstance(row, dict) and row.get("method")
            }
            for row in overnight_spanve.get("summary") or []:
                if isinstance(row, dict) and row.get("method"):
                    summary_by_method[str(row["method"])] = row
            best_tool, best_summary = _best_by_metric(summary_by_method, "mean_aupr")
            connected_tools = sorted(set(methods) | set(summary_by_method) | set(expansion_by_method) | {"nnsvg"})
            best_summary = dict(best_summary)
            nnsvg_status = overnight_nnsvg.get("status", "unknown")
            best_summary["nnsvg_full49_status"] = nnsvg_status
            best_summary["nnsvg_completed_result_json_count"] = overnight_nnsvg.get("completed_result_json_count")
            if overnight_spatialde:
                connected_tools.append("spatialde")
                connected_tools = sorted(set(connected_tools))
                best_summary["spatialde_single_dataset_aupr"] = overnight_spatialde.get("aupr")
                best_summary["spatialde_single_dataset_kendall"] = overnight_spatialde.get("kendall")
            if overnight_spatialde_partial:
                connected_tools.append("spatialde")
                connected_tools = sorted(set(connected_tools))
                best_summary["spatialde_partial_completed_count"] = overnight_spatialde_partial.get("completed_count")
                best_summary["spatialde_partial_requested_count"] = overnight_spatialde_partial.get(
                    "dataset_count_requested"
                )
                best_summary["spatialde_partial_mean_aupr_completed"] = overnight_spatialde_partial.get(
                    "mean_aupr_completed"
                )
                best_summary["spatialde_partial_mean_kendall_completed"] = overnight_spatialde_partial.get(
                    "mean_kendall_completed"
                )
            best_summary["platform_policy_json"] = (
                "data/derived/_audits/svg_platform_policy_20260605/svg_platform_policy.v1.json"
            )
            best_summary["default_broad_tool"] = "sparkx"
            best_summary["stereo_seq_kendall_tool"] = "moran_i"
            nnsvg_gap = (
                "nnSVG full49 also completed"
                if nnsvg_status == "completed"
                else "nnSVG full49 is still running"
            )
            base.update(
                {
                    "benchmark_status": "bounded_full50_benchmark_available",
                    "primary_metrics": ["auPRC", "Kendall"],
                    "connected_or_smoked_tools": connected_tools,
                    "best_current_tool": best_tool or "sparkx",
                    "best_metric_summary": best_summary,
                    "evidence_artifacts": [
                        "outputs/overnight_core8_20260604_2224/svg_full50_sparkx_moran_100/svg_trial_metrics.csv",
                        "outputs/overnight_core8_20260604_2224/svg_full50_spanve_100/svg_trial_metrics.csv",
                        overnight_spatialde.get("metrics_json"),
                        overnight_spatialde_partial.get("summary_json"),
                        "data/derived/_audits/svg_platform_policy_20260605/svg_platform_policy.v1.json",
                        "docs/SVG_PLATFORM_AWARE_POLICY_20260605.md",
                        "docs/OVERNIGHT_CORE8_SUMMARY_20260605.md",
                        "docs/SVG_FULL50_RESOURCE_COVERAGE_20260604.md",
                    ],
                    "next_gap": (
                        "SPARK-X and MoranI completed full50 bounded runs; Spanve full50 also completed; "
                        f"{nnsvg_gap}; SpatialDE has bounded partial adapter metrics and a high-CPU limitation signal; "
                        "use the platform-aware policy artifact: default broad/auPRC route is SPARK-X, "
                        "stereo-seq Kendall route is MoranI; keep claim as bounded 100/300-gene evidence, "
                        "not a full 14-method leaderboard"
                    ),
                }
            )
            return base
        if expansion_by_method:
            best_tool, best_summary = _best_by_metric(expansion_by_method, "mean_aupr")
            stereo_aupr_tool, stereo_aupr_summary = _best_by_metric(stereo_control_by_method, "mean_aupr")
            stereo_kendall_tool, stereo_kendall_summary = _best_by_metric(stereo_control_by_method, "mean_kendall")
            connected_tools = sorted(set(methods) | set(expansion_by_method) | set(stereo_control_by_method))
            evidence_artifacts = [
                "docs/SVG_FULL50_RESOURCE_COVERAGE_20260604.md",
                "docs/SVG_EXPANSION_EVIDENCE_20260604.md",
                "data/derived/_audits/svg_full50_resource_coverage_20260604/svg_full50_resource_coverage.json",
                "data/derived/_audits/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json",
                "data/derived/_audits/svg_selection_evidence_20260603/svg_selection_evidence.v1.json",
            ]
            if stereo_control_by_method:
                best_summary = dict(best_summary)
                best_summary["stereo_seq_control_best_by_mean_kendall"] = stereo_kendall_tool
                best_summary["stereo_seq_control_best_mean_kendall"] = (
                    stereo_kendall_summary.get("mean_kendall") if stereo_kendall_summary else None
                )
                best_summary["stereo_seq_control_best_by_mean_aupr"] = stereo_aupr_tool
                best_summary["stereo_seq_control_best_mean_aupr"] = (
                    stereo_aupr_summary.get("mean_aupr") if stereo_aupr_summary else None
                )
                evidence_artifacts.extend(
                    [
                        "docs/SVG_STEREO_SEQ_CONTROL_EVIDENCE_20260604.md",
                        "data/derived/_audits/svg_stereo_seq_control_evidence_20260604/svg_stereo_seq_control_evidence.v1.json",
                    ]
                )
                next_gap = (
                    "use platform-aware SVG selection: SPARK-X remains strongest by bounded mean auPRC, "
                    "while MoranI is preferred for stereo-seq Kendall at max_genes=100; next validate "
                    "larger max_genes or expand controls before any full 50-dataset leaderboard claim"
                )
            else:
                next_gap = (
                    "decide whether to increase max_genes or add nnSVG/Spanve controls "
                    "before expanding SPARK-X toward full 50-dataset SVG leaderboard scope"
                )
        else:
            best_tool, best_summary = _best_by_metric(methods, "mean_aupr")
            connected_tools = sorted(methods) or base["connected_or_smoked_tools"]
            evidence_artifacts = []
            next_gap = "connect remaining SVG tools and expand beyond selected five benchmark datasets"
        base.update(
            {
                "benchmark_status": "single_function_benchmark_available",
                "primary_metrics": ["auPRC", "Kendall"],
                "connected_or_smoked_tools": connected_tools,
                "best_current_tool": best_tool or tool,
                "best_metric_summary": best_summary,
                "evidence_artifacts": evidence_artifacts,
                "next_gap": next_gap,
            }
        )
    elif function == "cell_type_annotation":
        all15_summary = overnight_summary.get("cell_type_recommended_v1_all15") or {}
        cross_slice = overnight_summary.get("cell_type_cross_slice_recommended_v1") or {}
        native_wt3 = overnight_summary.get("core8_retina_wt3_scanvi_native_cci_bridge_contract") or {}
        native_wt4 = overnight_summary.get("core8_retina_wt4_scanvi_native_cci_bridge_contract") or {}
        agent_contracts = _collect_cell_type_agent_contracts(root)
        if all15_summary:
            tool_rows = {
                row.get("tool"): row
                for row in all15_summary.get("by_tool_mean_accuracy") or []
                if isinstance(row, dict) and row.get("tool")
            }
            for agent_tool, contract_info in agent_contracts.items():
                agent_metrics = contract_info.get("metrics") or {}
                tool_rows.setdefault(
                    agent_tool,
                    {
                        "tool": agent_tool,
                        "completed": 1,
                        "mean_accuracy": agent_metrics.get("accuracy"),
                        "mean_macro_f1": agent_metrics.get("macro_f1"),
                        "mean_weighted_f1": agent_metrics.get("weighted_f1"),
                        "mean_joined_cells": agent_metrics.get("n_joined_cells"),
                        "evidence_scope": "single_function_agent_direct_template_retina_dv1",
                    },
                )
            best_tool, best_summary = _best_by_metric(tool_rows, "mean_accuracy")
            macro_tool, macro_summary = _best_by_metric(tool_rows, "mean_macro_f1")
            scanpy_metrics = (agent_contracts.get("scanpy") or {}).get("metrics") or {}
            seurat_metrics = (agent_contracts.get("seurat") or {}).get("metrics") or {}
            sctype_metrics = (agent_contracts.get("sctype") or {}).get("metrics") or {}
            spatialanno_metrics = (agent_contracts.get("spatialanno") or {}).get("metrics") or {}
            celldex_metrics = (agent_contracts.get("celldex") or {}).get("metrics") or {}
            route_tools = ["seurat", "sctype"]
            if "celldex" in agent_contracts:
                route_tools.append("celldex")
            if "spatialanno" in agent_contracts:
                route_tools.append("spatialanno")
            base.update(
                {
                    "contracted_tool": (
                        "celltypist/scanpy/scanvi/" + "/".join(route_tools) + "_by_route"
                    ) if native_wt3 or native_wt4 else tool,
                    "benchmark_status": "bounded_benchmark_available",
                    "primary_metrics": ["Accuracy", "Macro F1", "Weighted F1"],
                    "connected_or_smoked_tools": sorted(tool_rows) or base["connected_or_smoked_tools"],
                    "best_current_tool": "singler/scanvi_by_metric" if best_tool == "singler" else best_tool or tool,
                    "best_metric_summary": {
                        "all15_best_by_mean_accuracy": best_tool,
                        "all15_best_by_mean_macro_f1": macro_tool,
                        "all15_best_accuracy_summary": best_summary,
                        "all15_best_macro_f1_summary": macro_summary,
                        "completed_all15_runs": all15_summary.get("completed_run_count"),
                        "expected_all15_runs": all15_summary.get("expected_run_count"),
                        "failed_or_timeout_all15_runs": all15_summary.get("failed_or_timeout_count"),
                        "trial_count": all15_summary.get("trial_count"),
                        "core8_wt3_scanvi_native_cci_selected_count": native_wt3.get("selected_count"),
                        "core8_wt4_scanvi_native_cci_selected_count": native_wt4.get("selected_count"),
                        "scanpy_retina_dv1_accuracy": scanpy_metrics.get("accuracy"),
                        "scanpy_retina_dv1_macro_f1": scanpy_metrics.get("macro_f1"),
                        "seurat_retina_dv1_accuracy": seurat_metrics.get("accuracy"),
                        "seurat_retina_dv1_macro_f1": seurat_metrics.get("macro_f1"),
                        "sctype_retina_dv1_accuracy": sctype_metrics.get("accuracy"),
                        "sctype_retina_dv1_macro_f1": sctype_metrics.get("macro_f1"),
                        "sctype_retina_dv1_mode": "marker_database_scoring" if "sctype" in agent_contracts else None,
                        "celldex_retina_dv1_accuracy": celldex_metrics.get("accuracy"),
                        "celldex_retina_dv1_macro_f1": celldex_metrics.get("macro_f1"),
                        "celldex_retina_dv1_mode": "celldex_reference_provider_singler"
                        if "celldex" in agent_contracts
                        else None,
                        "spatialanno_retina_dv1_accuracy": spatialanno_metrics.get("accuracy"),
                        "spatialanno_retina_dv1_macro_f1": spatialanno_metrics.get("macro_f1"),
                        "spatialanno_retina_dv1_mode": "marker_derived_annotation"
                        if "spatialanno" in agent_contracts
                        else None,
                    },
                    "evidence_artifacts": [
                        all15_summary.get("summary_json"),
                        all15_summary.get("metrics_csv"),
                        all15_summary.get("summary_md"),
                        native_wt3.get("contract_json"),
                        native_wt4.get("contract_json"),
                    ]
                    + [payload.get("contract_path") for payload in agent_contracts.values()],
                    "next_gap": (
                        "recommended_v1 covers 15 labeled Cell Type trials x 6 connected tools, and retained Scanpy/Seurat/scType/Celldex/SpatialAnno single-function Agent direct-template evidence is available; "
                        "scType is marker-database scoring rather than reference-atlas transfer, so its retina DV1 0.0 metrics are route/output-contract evidence only; "
                        "Celldex is a reference provider used through SingleR, not a standalone annotation algorithm, and its MouseRNAseqData broad-label retina DV1 metrics are route/output-contract evidence only; "
                        "SpatialAnno is marker-derived annotation and its retina DV1 output collapsed to one label with low Macro-F1, so it is route/output-contract evidence only; "
                        "SingleR is the bounded mean-accuracy leader and scANVI is the bounded "
                        "mean Macro-F1 leader; keep this separate from full paper leaderboard claims"
                    ),
                }
            )
            return base
        if cross_slice:
            tool_rows = {
                row.get("tool"): row
                for row in cross_slice.get("by_tool_mean_accuracy") or []
                if isinstance(row, dict) and row.get("tool")
            }
            for agent_tool, contract_info in agent_contracts.items():
                agent_metrics = contract_info.get("metrics") or {}
                tool_rows.setdefault(
                    agent_tool,
                    {
                        "tool": agent_tool,
                        "completed": 1,
                        "mean_accuracy": agent_metrics.get("accuracy"),
                        "mean_macro_f1": agent_metrics.get("macro_f1"),
                        "mean_weighted_f1": agent_metrics.get("weighted_f1"),
                        "mean_joined_cells": agent_metrics.get("n_joined_cells"),
                        "evidence_scope": "single_function_agent_direct_template_retina_dv1",
                    },
                )
            best_tool, best_summary = _best_by_metric(tool_rows, "mean_accuracy")
            sctype_metrics = (agent_contracts.get("sctype") or {}).get("metrics") or {}
            spatialanno_metrics = (agent_contracts.get("spatialanno") or {}).get("metrics") or {}
            celldex_metrics = (agent_contracts.get("celldex") or {}).get("metrics") or {}
            route_tools = ["seurat", "sctype"]
            if "celldex" in agent_contracts:
                route_tools.append("celldex")
            if "spatialanno" in agent_contracts:
                route_tools.append("spatialanno")
            base.update(
                {
                    "contracted_tool": (
                        "celltypist/scanpy/scanvi/" + "/".join(route_tools) + "_by_route"
                    ) if native_wt3 or native_wt4 else tool,
                    "benchmark_status": "bounded_benchmark_available",
                    "primary_metrics": ["Accuracy", "Macro F1", "Weighted F1"],
                    "connected_or_smoked_tools": sorted(tool_rows) or base["connected_or_smoked_tools"],
                    "best_current_tool": "singler/rctd/scanvi_by_dataset" if best_tool == "singler" else best_tool or tool,
                    "best_metric_summary": {
                        "cross_slice_best_by_mean_accuracy": best_tool,
                        "cross_slice_best_summary": best_summary,
                        "completed_cross_slice_runs": cross_slice.get("completed_count"),
                        "failed_cross_slice_runs": cross_slice.get("failed_count"),
                        "core8_wt3_scanvi_native_cci_selected_count": native_wt3.get("selected_count"),
                        "core8_wt4_scanvi_native_cci_selected_count": native_wt4.get("selected_count"),
                        "policy_note": cross_slice.get("policy_note"),
                        "sctype_retina_dv1_accuracy": sctype_metrics.get("accuracy"),
                        "sctype_retina_dv1_macro_f1": sctype_metrics.get("macro_f1"),
                        "sctype_retina_dv1_mode": "marker_database_scoring" if "sctype" in agent_contracts else None,
                        "celldex_retina_dv1_accuracy": celldex_metrics.get("accuracy"),
                        "celldex_retina_dv1_macro_f1": celldex_metrics.get("macro_f1"),
                        "celldex_retina_dv1_mode": "celldex_reference_provider_singler"
                        if "celldex" in agent_contracts
                        else None,
                        "spatialanno_retina_dv1_accuracy": spatialanno_metrics.get("accuracy"),
                        "spatialanno_retina_dv1_macro_f1": spatialanno_metrics.get("macro_f1"),
                        "spatialanno_retina_dv1_mode": "marker_derived_annotation"
                        if "spatialanno" in agent_contracts
                        else None,
                    },
                    "evidence_artifacts": [
                        cross_slice.get("summary_json"),
                        cross_slice.get("manifest_json"),
                        native_wt3.get("contract_json"),
                        native_wt4.get("contract_json"),
                    ]
                    + [payload.get("contract_path") for payload in agent_contracts.values()],
                    "next_gap": (
                        "WT retina now routes through scANVI in bounded Core8 bridges, and scType/Celldex/SpatialAnno have retained bounded Agent route evidence; "
                        "separate bounded cross-slice interface runs from full-scale cell-type benchmark claims"
                    ),
                }
            )
            return base
        summaries = cell_type_evidence.get("tool_summary") or {}
        best_tool, best_summary = _best_by_metric(summaries, "mean_accuracy")
        base.update(
            {
                "benchmark_status": "bounded_benchmark_available",
                "primary_metrics": ["Accuracy", "Macro F1", "Weighted F1"],
                "connected_or_smoked_tools": sorted(summaries) or base["connected_or_smoked_tools"],
                "best_current_tool": best_tool or tool,
                "best_metric_summary": best_summary,
                "next_gap": "separate bounded interface runs from full-scale cell-type benchmark claims",
            }
        )
    elif function == "deconvolution":
        overnight_deconv = overnight_summary.get("deconvolution") or {}
        overnight_rctd = overnight_summary.get("deconvolution_rctd_breast_cancer_bounded_20260605") or {}
        overnight_spotlight = overnight_summary.get("deconvolution_spotlight_breast_cancer_bounded_20260605") or {}
        breast_spotlight_bridge = (
            overnight_summary.get("core8_breast_spotlight_clusterprofiler_pyscenic_bridge_contract_20260605")
            or {}
        )
        breast_rctd_bridge = overnight_summary.get("core8_breast_rctd_fgsea_genie3_bridge_contract_20260605") or {}
        retina_rctd_bridge = (
            overnight_summary.get("core8_retina_wt3_rctd_fgsea_genie3_casefix_bridge_contract_20260605")
            or {}
        )
        retina_native_auto_bridge = (
            overnight_summary.get("core8_retina_wt3_rctd_fgsea_genie3_native_cci_auto_casefix_bridge_contract_20260605")
            or {}
        )
        deconv_gt_deep_reaudit = overnight_summary.get("deconvolution_gt_deep_reaudit_20260605") or {}
        merfish_gt = deconv_gt_audit.get("merfish_20") or {}
        seqfish = deconv_gt_audit.get("seqfish_10000") or {}
        supplemental_seqfish = seqfish.get("supplemental_spatialdwls_gt") or {}
        external_scans = deconv_gt_audit.get("external_resource_scans") or []
        download_hints = []
        for hint in deconv_gt_audit.get("download_hints") or []:
            if isinstance(hint, dict):
                download_hints.append(
                    {
                        "required_file": seqfish.get("required_truth_file", "Out_cell_ratio_1x.csv"),
                        "url": hint.get("url"),
                        "place_under": hint.get("place_under"),
                    }
                )
        status = "paper_baseline_available_recompute_blocked"
        artifacts = [
            "docs/DECONVOLUTION_GT_AUDIT.md",
            "data/derived/_audits/deconvolution_trials/deconvolution_gt_audit.v1.json",
            "data/derived/_audits/deconvolution_trials/deconvolution_adapter_evidence.v1.json",
            "data/derived/_audits/deconvolution_trials/deconvolution_paper_metrics.v1.json",
        ]
        if str(overnight_deconv.get("status", "")).startswith("bounded_adapter_contract_completed"):
            status = "bounded_adapter_contract_available_metrics_blocked"
            artifacts.append(
                "outputs/overnight_core8_20260604_2224/deconv_tangram_breast_cancer_bounded/deconvolution_contract_trial_summary.v1.json"
            )
        connected_tools = ["tangram"]
        if overnight_rctd:
            status = "bounded_adapter_contract_available_metrics_blocked"
            connected_tools.append("rctd")
            for path in (overnight_rctd.get("summary_json"), overnight_rctd.get("result_json")):
                if path:
                    artifacts.append(path)
        if overnight_spotlight:
            status = "bounded_adapter_contract_available_metrics_blocked"
            connected_tools.append("spotlight")
            for path in (overnight_spotlight.get("summary_json"), overnight_spotlight.get("result_json")):
                if path:
                    artifacts.append(path)
        if breast_spotlight_bridge:
            for path in (
                breast_spotlight_bridge.get("contract_json"),
                breast_spotlight_bridge.get("arbitration_json"),
                breast_spotlight_bridge.get("evidence_summary_json"),
            ):
                if path:
                    artifacts.append(path)
        if breast_rctd_bridge:
            for path in (
                breast_rctd_bridge.get("contract_json"),
                breast_rctd_bridge.get("arbitration_json"),
                breast_rctd_bridge.get("evidence_summary_json"),
            ):
                if path:
                    artifacts.append(path)
        if retina_rctd_bridge:
            for path in (
                retina_rctd_bridge.get("contract_json"),
                retina_rctd_bridge.get("arbitration_json"),
                retina_rctd_bridge.get("evidence_summary_json"),
            ):
                if path:
                    artifacts.append(path)
        if retina_native_auto_bridge:
            for path in (
                retina_native_auto_bridge.get("contract_json"),
                retina_native_auto_bridge.get("arbitration_json"),
                retina_native_auto_bridge.get("evidence_summary_json"),
            ):
                if path:
                    artifacts.append(path)
        if deconv_gt_deep_reaudit.get("audit_md"):
            artifacts.append(deconv_gt_deep_reaudit["audit_md"])
        for tool, contract in {
            "card": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_card_bc_tiny_20260606/agent_function_result_contract.v1.json",
            "spatialdwls": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdwls_bc_tiny_20260606/agent_function_result_contract.v1.json",
            "spatialdecon": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdecon_bc_tiny_20260606_fullgenes/agent_function_result_contract.v1.json",
            "destvi": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_destvi_bc_tiny_20260606/agent_function_result_contract.v1.json",
            "cell2location": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_cell2location_bc_tiny_20260606/agent_function_result_contract.v1.json",
            "stdeconvolve": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stdeconvolve_bc_tiny_20260606_spotid/agent_function_result_contract.v1.json",
            "spicemix": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spicemix_seqfish10000_retained_20260606/agent_function_result_contract.v1.json",
            "stereoscope": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stereoscope_seqfish10000_retained_20260606/agent_function_result_contract.v1.json",
            "stride": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stride_seqfish10000_retained_20260606/agent_function_result_contract.v1.json",
            "nmfreg": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_nmfreg_seqfish10000_retained_20260606/agent_function_result_contract.v1.json",
            "dstg": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_dstg_seqfish10000_retained_20260606/agent_function_result_contract.v1.json",
            "berglund": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_berglund_seqfish10000_retained_20260606/agent_function_result_contract.v1.json",
            "sd2": root
            / "outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_sd2_seqfish10000_retained_20260606/agent_function_result_contract.v1.json",
        }.items():
            payload = _read_json(contract, default={})
            if isinstance(payload, dict) and payload.get("status") == "passed":
                if tool not in connected_tools:
                    connected_tools.append(tool)
                artifacts.append(_relative_path(root, contract))
        retained_prediction_tools = [
            tool
            for tool in ["spicemix", "stereoscope", "stride", "nmfreg", "dstg", "berglund", "sd2"]
            if tool in connected_tools
        ]
        deconv_best_summary = dict(deconv_paper_metrics.get("best", {}))
        if retained_prediction_tools:
            deconv_best_summary["retained_prediction_contract_tools"] = retained_prediction_tools
            deconv_best_summary["retained_prediction_contract_mode"] = "retained_prediction_contract"
            deconv_best_summary["retained_prediction_contract_claim"] = (
                "validates and normalizes retained prediction CSVs; does not execute original algorithms"
            )
        if supplemental_seqfish.get("usable_for_real_jsd_rmse"):
            status = "bounded_seqfish_metric_available_merfish_blocked"
            for path in (
                supplemental_seqfish.get("metrics_json"),
                "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.csv",
                "data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv",
                "data/derived/_audits/deconvolution_trials/seqfish10000_rectindex_to_spatialdwls_gt_spot.v1.csv",
            ):
                if path:
                    artifacts.append(path)
        if seqfish:
            deconv_best_summary["seqfish_truth_present"] = seqfish.get("truth_present")
            deconv_best_summary["seqfish_metric_ready"] = seqfish.get("metric_ready")
            deconv_best_summary["seqfish_required_truth_file"] = seqfish.get("required_truth_file")
        if supplemental_seqfish:
            deconv_best_summary["seqfish_supplemental_spatialdwls_gt"] = {
                "usable_for_real_jsd_rmse": supplemental_seqfish.get("usable_for_real_jsd_rmse"),
                "scored_tool_count": supplemental_seqfish.get("scored_tool_count"),
                "coordinate_aligned_tool_count": supplemental_seqfish.get("coordinate_aligned_tool_count"),
                "ordinal_fallback_tool_count": supplemental_seqfish.get("ordinal_fallback_tool_count"),
                "best_by_jsd_coordinate_aligned": supplemental_seqfish.get(
                    "best_by_jsd_coordinate_aligned"
                ),
                "best_by_rmse_coordinate_aligned": supplemental_seqfish.get(
                    "best_by_rmse_coordinate_aligned"
                ),
                "metrics_json": supplemental_seqfish.get("metrics_json"),
            }
        if merfish_gt:
            deconv_best_summary["merfish20_truth_present"] = merfish_gt.get("truth_present")
            deconv_best_summary["merfish20_required_truth_file"] = merfish_gt.get("required_truth_file")
        if external_scans:
            deconv_best_summary["external_gt_scan_roots"] = [scan.get("root") for scan in external_scans]
            deconv_best_summary["external_gt_match_found"] = any(
                bool(scan.get("has_required_truth_match")) for scan in external_scans
            )
        base.update(
            {
                "benchmark_status": status,
                "primary_metrics": ["JSD", "RMSE", "Pearson"],
                "connected_or_smoked_tools": connected_tools,
                "contracted_tool": "/".join(connected_tools),
                "best_current_tool": "/".join(connected_tools) + "_by_route_contract",
                "best_metric_summary": deconv_best_summary,
                "evidence_artifacts": artifacts,
                "download_hints": download_hints,
                "blocking_reason": (
                    "Tangram, RCTD, SPOTlight, CARD, SpatialDWLS, SpatialDecon, DestVI, cell2location, and STdeconvolve adapter/Agent contracts are available, and paper baseline metrics are available; "
                    "SpiceMix, stereoscope, STRIDE, NMFreg, DSTG, Berglund, and SD2 now have retained prediction CSV Agent contract routes; each route validates and normalizes an existing prediction table and does not execute the original algorithm; "
                    "SpatialDecon uses a bounded profile matrix derived from the reference h5ad labels plus a constant low background rather than a GeoMx paper-faithful profile/background bundle; "
                    "STdeconvolve is reference-free topic proportion evidence rather than named cell-type composition; "
                    "supplemental spatialDWLS seqFISH+ spot-level GT now supports a real JSD/RMSE table for 16 retained seqFISH_10000 prediction CSVs, including 9 coordinate-aligned tools and 7 ordinal-location-order fallback tools; "
                    "MERFISH remains blocked by missing simMERFISH_20.RDS/gtSpotTopics and matching MERFISH prediction tables; "
                    "the exact paper file Out_cell_ratio_1x.csv is still absent"
                ),
                "next_gap": "Generic Giotto/scvi framework rows remain support/environment-only; keep seqFISH+ fallback rows clearly labeled and recover MERFISH simMERFISH_20.RDS plus matching prediction tables before MERFISH JSD/RMSE.",
            }
        )
    elif function == "cell_communication":
        cci_claim_ready_runs = int(cci_claim_audit.get("native_claim_ready_run_count") or 0)
        cci_claim_ready_best = [
            row
            for row in cci_claim_audit.get("best_native_by_truth_table") or []
            if isinstance(row, dict) and row.get("benchmark_claim_ready")
        ]
        cci_native = overnight_summary.get("cci_native_commot_bounded") or {}
        cci_topk_stability = overnight_summary.get("cci_native_topk_stability_20260605") or {}
        cci_native_core8 = overnight_summary.get("core8_native_cci_integration_20260605") or {}
        cci_derived_core8 = overnight_summary.get("core8_derived_cci_integration_20260605") or {}
        cci_native_derived_core8 = overnight_summary.get("core8_native_derived_cci_integration_20260605") or {}
        cci_cellphonedb = overnight_summary.get("cci_cellphonedb_bounded_20260605") or {}
        cci_cellphonedb_core8 = overnight_summary.get("core8_breast_cellphonedb_bridge_contract_20260605") or {}
        cci_cellchat = overnight_summary.get("cci_cellchat_bounded_20260605") or {}
        cci_cellchat_core8 = overnight_summary.get("core8_breast_cellchat_bridge_contract_20260605") or {}
        cci_spatialdm = overnight_summary.get("cci_spatialdm_bounded_20260605") or {}
        cci_spatialdm_core8 = overnight_summary.get("core8_breast_spatialdm_bridge_contract_20260605") or {}
        cci_claim_gate = overnight_summary.get("cci_paper_aligned_claim_gate_20260605") or {}
        cci_wide_sensitivity = overnight_summary.get("cci_commot_wide_bounded_sensitivity_20260605") or {}
        cci_retina_native_auto = (
            overnight_summary.get("core8_retina_wt3_rctd_fgsea_genie3_native_cci_auto_casefix_bridge_contract_20260605")
            or {}
        )
        cci_wt3_native = overnight_summary.get("core8_retina_wt3_scanvi_native_cci_bridge_contract") or {}
        cci_wt4_native = overnight_summary.get("core8_retina_wt4_scanvi_native_cci_bridge_contract") or {}
        cci_lr_metric_valid = (
            isinstance(cci_lr_metric_evidence, dict)
            and cci_lr_metric_evidence.get("schema_version") == "commot_lr_coexpression_metric_evidence.v1"
            and cci_lr_metric_evidence.get("tool") == "commot_lr_coexpression"
            and isinstance(cci_lr_metric_evidence.get("metrics"), dict)
        )
        cci_lr_metric_summary = cci_lr_metric_evidence.get("metrics") if cci_lr_metric_valid else None
        cellnest_metric_valid = _valid_cellnest_metric_evidence(cellnest_metric_evidence)
        cci_derived_contracts = [
            overnight_summary.get("core8_retina_wt4_scanvi_derived_cci_bridge_contract") or {},
            overnight_summary.get("core8_retina_wt3_scanvi_derived_cci_bridge_contract") or {},
            overnight_summary.get("core8_retina_dv3_derived_cci_bridge_contract") or {},
            overnight_summary.get("core8_retina_wt2_derived_cci_bridge_contract") or {},
            overnight_summary.get("core8_hypothalamic_slice2_derived_cci_bridge_contract") or {},
            overnight_summary.get("core8_hypothalamic_slice27_derived_cci_bridge_contract") or {},
        ]
        cci_agent_contracts = _collect_agent_function_contracts(root, "cell_communication")
        cci_results = cci_native.get("results") or []
        if cci_results:
            evidence_artifacts = [
                row.get("summary_json")
                for row in cci_results
                if isinstance(row, dict) and row.get("summary_json")
            ]
            for path in (
                cci_wt3_native.get("contract_json"),
                cci_wt3_native.get("arbitration_json"),
                cci_wt4_native.get("contract_json"),
                cci_wt4_native.get("arbitration_json"),
            ):
                if path:
                    evidence_artifacts.append(path)
            for derived in cci_derived_contracts:
                for path in (derived.get("contract_json"), derived.get("arbitration_json")):
                    if path:
                        evidence_artifacts.append(path)
            for path in (cci_topk_stability.get("summary_json"), cci_topk_stability.get("stability_json")):
                if path:
                    evidence_artifacts.append(path)
            claim_gate_check = cci_claim_gate.get("real_commot_s1_gate_check") or {}
            for path in (
                claim_gate_check.get("summary_json"),
                claim_gate_check.get("metrics_json"),
                claim_gate_check.get("prediction_json"),
                claim_gate_check.get("topk_stability_json"),
            ):
                if path:
                    evidence_artifacts.append(path)
            for row in cci_wide_sensitivity.get("runs") or []:
                if isinstance(row, dict) and row.get("summary_json"):
                    evidence_artifacts.append(row["summary_json"])
                if isinstance(row, dict) and row.get("topk_stability_json"):
                    evidence_artifacts.append(row["topk_stability_json"])
            for row in cci_cellphonedb.get("results") or []:
                if isinstance(row, dict) and row.get("summary_json"):
                    evidence_artifacts.append(row["summary_json"])
            for path in (
                cci_cellphonedb.get("adapter_json"),
                cci_cellphonedb_core8.get("contract_json"),
                cci_cellphonedb_core8.get("arbitration_json"),
                cci_cellphonedb_core8.get("evidence_summary_json"),
            ):
                if path:
                    evidence_artifacts.append(path)
            for row in cci_cellchat.get("results") or []:
                if isinstance(row, dict) and row.get("summary_json"):
                    evidence_artifacts.append(row["summary_json"])
            for row in cci_cellchat.get("database_subset_sensitivity") or []:
                if isinstance(row, dict) and row.get("summary_json"):
                    evidence_artifacts.append(row["summary_json"])
            for path in (
                cci_cellchat.get("adapter_json"),
                cci_cellchat_core8.get("contract_json"),
                cci_cellchat_core8.get("arbitration_json"),
                cci_cellchat_core8.get("evidence_summary_json"),
            ):
                if path:
                    evidence_artifacts.append(path)
            for row in cci_spatialdm.get("results") or []:
                if isinstance(row, dict) and row.get("summary_json"):
                    evidence_artifacts.append(row["summary_json"])
            for path in (
                cci_spatialdm.get("adapter_json"),
                cci_spatialdm_core8.get("contract_json"),
                cci_spatialdm_core8.get("arbitration_json"),
                cci_spatialdm_core8.get("evidence_summary_json"),
            ):
                if path:
                    evidence_artifacts.append(path)
            for path in (
                cci_retina_native_auto.get("contract_json"),
                cci_retina_native_auto.get("arbitration_json"),
                cci_retina_native_auto.get("evidence_summary_json"),
            ):
                if path:
                    evidence_artifacts.append(path)
            retina_native_auto_metrics = cci_retina_native_auto.get("key_metrics") or {}
            benchmark_status = "native_core8_route_and_bounded_metric_available_not_claim_ready"
            best_current_tool = "commot_native_spatial_communication"
            cci_claim_ready = False
            cci_blocking_reason = (
                "native COMMOT is available inside Core8 bridge, and same-dataset "
                "derived-expression LR coexpression repaired earlier CCI proxy-blocked "
                "bridges; CellPhoneDB statistical analysis and SpatialDM global z-score are "
                "also contract-adapted and Core8-visible; CellChat spatial probability is "
                "now contract-adapted/Core8-visible but weak in bounded S1-S4 pathway-F1. "
                "Wider bounded COMMOT improves score-only S1/S3 F1 but does not make any CCI "
                "run claim-ready. The scorer now enforces a paper-aligned claim gate; these "
                "bounded score-only/low-resampling bridge outputs still lack paper-level significance filtering, so keep "
                "benchmark_claim_ready=false"
            )
            cci_next_gap = (
                "add paper-aligned statistical/permutation pathway filtering and prioritize "
                "CellChat paper-scale calibration plus SpaCCI-style native adapters before leaderboard comparison; "
                "derived LR coexpression is a bridge fallback, not a CCI performance metric"
            )
            if cci_claim_ready_runs:
                benchmark_status = "paper_aligned_benchmark_claim_available"
                cci_claim_ready = True
                best_current_tool = _best_claim_ready_tool(cci_claim_ready_best) or best_current_tool
                cci_blocking_reason = (
                    "current CCI claim audit has paper-aligned claim-ready artifacts; "
                    "only truth tables/tools explicitly listed in the audit should be reported as benchmark evidence"
                )
                cci_next_gap = (
                    "separate paper-aligned CCI benchmark rows from route-coverage bridge smoke; "
                    "expand claim-ready reproduction beyond the currently passing DLPFC/Table S2 artifacts; "
                    "derived LR coexpression is a bridge fallback, not a CCI performance metric"
                )
            if cci_lr_metric_valid:
                if cci_claim_ready_runs:
                    benchmark_status = "paper_aligned_benchmark_claim_available_plus_bounded_proxy_metric"
                else:
                    benchmark_status = "native_core8_route_and_bounded_proxy_metric_available_not_claim_ready"
                cci_next_gap = (
                    "commot_lr_coexpression has bounded proxy metric evidence; keep it separate from "
                    "paper-aligned claim-ready CCI rows. CellNEST also has bounded route/schema metric evidence; "
                    "prioritize expanded SpaCCI/CellPhoneDB claim-ready reproduction next"
                )
            connected_tools = [
                "commot_native_spatial_communication",
                "commot_import_plus_lr_coexpression_smoke",
                "cellphonedb_statistical",
                "cellchat_spatial_probability",
                "spatialdm_global_zscore",
            ]
            spacci_contract = (
                root
                / "outputs/overnight_agent_tool_integration_20260605/core8_agent_cci_spacci_matched_gmt_20260606/core8_result_contract.v1.json"
            )
            spacci_payload = _read_json(spacci_contract, default={})
            if spacci_payload.get("status") == "passed":
                connected_tools.append("spacci")
                evidence_artifacts.append(_relative_path(root, spacci_contract))
            cci_agent_contract_summary: dict[str, dict[str, Any]] = {}
            for agent_tool, contract_info in cci_agent_contracts.items():
                metrics = contract_info.get("metrics") or {}
                if agent_tool not in connected_tools:
                    connected_tools.append(agent_tool)
                evidence_artifacts.append(contract_info.get("contract_path"))
                cci_agent_contract_summary[agent_tool] = {
                    "contract_path": contract_info.get("contract_path"),
                    "mode": metrics.get("mode"),
                    "n_cells": metrics.get("n_cells"),
                    "n_genes": metrics.get("n_genes"),
                    "n_candidate_interactions": metrics.get("n_candidate_interactions"),
                    "metrics_claim": metrics.get("metrics_claim"),
                }
            if cci_lr_metric_valid:
                evidence_artifacts.append(
                    "data/derived/_audits/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json"
                )
                evidence_artifacts.append("docs/COMMOT_LR_COEXPRESSION_METRIC_EVIDENCE_20260606.md")
            if cellnest_metric_valid:
                evidence_artifacts.append(
                    "data/derived/_audits/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json"
                )
                evidence_artifacts.append("docs/CELLNEST_BOUNDED_METRIC_EVIDENCE_20260606.md")
            base.update(
                {
                    "contracted_tool": "/".join(connected_tools),
                    "benchmark_status": benchmark_status,
                    "primary_metrics": ["Pathway_F1", "Precision", "Recall"],
                    "connected_or_smoked_tools": connected_tools,
                    "best_current_tool": best_current_tool,
                    "best_metric_summary": {
                        "n_truth_tables": len(cci_results),
                        "claim_ready": cci_claim_ready,
                        "claim_audit_status": cci_claim_audit.get("status"),
                        "native_run_count": cci_claim_audit.get("native_run_count"),
                        "native_claim_ready_run_count": cci_claim_ready_runs,
                        "proxy_run_count": cci_claim_audit.get("proxy_run_count"),
                        "best_claim_ready_by_truth_table": cci_claim_ready_best,
                        "best_native_by_truth_table": cci_claim_audit.get("best_native_by_truth_table"),
                        "results": cci_results,
                        "topk_stability_status": cci_topk_stability.get("status"),
                        "topk_stability_not_significance_test": cci_topk_stability.get("not_significance_test"),
                        "topk_stability_unique_pathways": cci_topk_stability.get(
                            "n_stable_positive_unique_pathways"
                        ),
                        "topk_stability_unique_recall": cci_topk_stability.get(
                            "stable_positive_unique_truth_recall"
                        ),
                        "paper_aligned_claim_gate_status": cci_claim_gate.get("evidence_level"),
                        "paper_aligned_claim_gate_summary": claim_gate_check.get("summary_json"),
                        "paper_aligned_claim_gate_commot_s1_f1": claim_gate_check.get("f1"),
                        "paper_aligned_claim_gate_commot_s1_claim_ready": claim_gate_check.get(
                            "benchmark_claim_ready"
                        ),
                        "wide_bounded_sensitivity_status": cci_wide_sensitivity.get("evidence_level"),
                        "wide_bounded_sensitivity_claim_ready": cci_wide_sensitivity.get(
                            "benchmark_claim_ready"
                        ),
                        "wide_bounded_best_by_truth_table": cci_wide_sensitivity.get("best_by_truth_table"),
                        "cellphonedb_status": cci_cellphonedb.get("status"),
                        "cellphonedb_claim_ready": cci_cellphonedb.get("claim_ready"),
                        "cellphonedb_results": cci_cellphonedb.get("results"),
                        "core8_cellphonedb_selected_count": cci_cellphonedb_core8.get("selected_count"),
                        "core8_cellphonedb_blocked_count": cci_cellphonedb_core8.get("blocked_count"),
                        "cellchat_status": cci_cellchat.get("status"),
                        "cellchat_claim_ready": cci_cellchat.get("claim_ready"),
                        "cellchat_results": cci_cellchat.get("results"),
                        "cellchat_database_subset_sensitivity": cci_cellchat.get("database_subset_sensitivity"),
                        "core8_cellchat_selected_count": cci_cellchat_core8.get("selected_count"),
                        "core8_cellchat_blocked_count": cci_cellchat_core8.get("blocked_count"),
                        "spatialdm_status": cci_spatialdm.get("status"),
                        "spatialdm_claim_ready": cci_spatialdm.get("claim_ready"),
                        "spatialdm_results": cci_spatialdm.get("results"),
                        "core8_spatialdm_selected_count": cci_spatialdm_core8.get("selected_count"),
                        "core8_spatialdm_blocked_count": cci_spatialdm_core8.get("blocked_count"),
                        "core8_native_integration_status": cci_native_core8.get("status"),
                        "core8_native_validated_runs": cci_native_core8.get("validated_runs"),
                        "core8_wt3_native_selected_count": cci_wt3_native.get("selected_count"),
                        "core8_wt4_native_selected_count": cci_wt4_native.get("selected_count"),
                        "core8_derived_integration_status": cci_derived_core8.get("status"),
                        "core8_derived_validated_run_count": cci_derived_core8.get("validated_run_count"),
                        "core8_derived_validated_runs": cci_derived_core8.get("validated_runs"),
                        "core8_derived_repaired_proxy_blocked_count": len(
                            cci_derived_core8.get("repaired_previous_cci_proxy_blocked_runs") or []
                        ),
                        "core8_native_derived_integration_status": cci_native_derived_core8.get("status"),
                        "core8_native_derived_validated_run_count": cci_native_derived_core8.get("validated_run_count"),
                        "core8_native_derived_validated_runs": cci_native_derived_core8.get("validated_runs"),
                        "core8_retina_native_auto_selected_count": cci_retina_native_auto.get("selected_count"),
                        "core8_retina_native_auto_blocked_count": cci_retina_native_auto.get("blocked_count"),
                        "core8_retina_native_auto_species": retina_native_auto_metrics.get("cci_species"),
                        "core8_retina_native_auto_species_match_counts": retina_native_auto_metrics.get(
                            "cci_species_match_counts"
                        ),
                        "core8_retina_native_auto_interactions": retina_native_auto_metrics.get(
                            "cci_n_candidate_interactions"
                        ),
                        "single_function_agent_contracts": cci_agent_contract_summary,
                        "commot_lr_coexpression_metric": cci_lr_metric_summary,
                        "commot_lr_coexpression_benchmark_claim_ready": (
                            cci_lr_metric_evidence.get("benchmark_claim_ready") if cci_lr_metric_valid else None
                        ),
                        "commot_lr_coexpression_evidence_level": (
                            cci_lr_metric_evidence.get("evidence_level") if cci_lr_metric_valid else None
                        ),
                        "cellnest_bounded_metric_route_metrics": (
                            cellnest_metric_evidence.get("route_metrics") if cellnest_metric_valid else None
                        ),
                        "cellnest_bounded_metric_schema_metrics": (
                            cellnest_metric_evidence.get("schema_metrics") if cellnest_metric_valid else None
                        ),
                        "cellnest_bounded_metric_score_summary": (
                            cellnest_metric_evidence.get("score_summary") if cellnest_metric_valid else None
                        ),
                        "cellnest_bounded_metric_claim_ready": (
                            cellnest_metric_evidence.get("benchmark_claim_ready") if cellnest_metric_valid else None
                        ),
                        "cellnest_bounded_metric_leaderboard_claim_ready": (
                            cellnest_metric_evidence.get("leaderboard_claim_ready")
                            if cellnest_metric_valid
                            else None
                        ),
                    },
                    "evidence_artifacts": evidence_artifacts
                    + [
                        path
                        for path in (
                            "data/derived/_audits/cell_communication_trials/cci_claim_readiness_audit.v1.json"
                            if cci_claim_audit
                            else None,
                            "docs/CCI_CLAIM_READINESS_AUDIT.md" if cci_claim_audit else None,
                        )
                        if path
                    ],
                    "blocking_reason": cci_blocking_reason,
                    "next_gap": cci_next_gap,
                }
            )
            return base
        base.update(
            {
                "benchmark_status": "partial_metric_available",
                "primary_metrics": ["Pathway_F1", "Precision", "Recall"],
                "best_metric_summary": {"weak_lr_table_s1_f1": 0.7586, "weak_lr_table_s4_f1": 0.3562},
                "blocking_reason": "current LR coexpression smoke is not full Benchmarking-CCI Pathway_F1",
                "next_gap": "implement full pathway-level scoring against curated CCI truth tables",
            }
        )
    elif function == "quality_control":
        qc_downstream = overnight_summary.get("qc_downstream_stability") or {}
        qc_extra = overnight_summary.get("qc_downstream_stability_extra_20260605") or {}
        if qc_downstream:
            metrics = dict(qc_downstream.get("metrics", {}))
            if qc_extra:
                metrics.update(
                    {
                        "extra_run_count": qc_extra.get("run_count"),
                        "extra_stable_or_improved_count": qc_extra.get("stable_or_improved_count"),
                        "extra_mean_ari_shift": qc_extra.get("mean_ari_shift"),
                        "extra_mean_nmi_shift": qc_extra.get("mean_nmi_shift"),
                        "extra_limitation_run_count": len(qc_extra.get("limitation_runs") or []),
                    }
                )
            base.update(
                {
                    "benchmark_status": "bounded_downstream_stability_available",
                    "primary_metrics": ["doublet_rate", "downstream_ARI_shift", "downstream_NMI_shift"],
                    "connected_or_smoked_tools": ["scrublet"],
                    "best_current_tool": "scrublet",
                    "best_metric_summary": metrics,
                    "evidence_artifacts": [
                        qc_downstream.get("result_json"),
                        qc_downstream.get("qc_result_json"),
                        qc_extra.get("summary_json"),
                        qc_extra.get("summary_csv"),
                        qc_extra.get("summary_md"),
                    ],
                    "blocking_reason": (
                        "no doublet ground truth is available; downstream stability is a bounded proxy metric"
                    ),
                    "next_gap": "add spatial-aware QC tools or doublet ground truth before any QC leaderboard claim",
                }
            )
            return base
        base.update(
            {
                "benchmark_status": "smoke_only",
                "primary_metrics": ["doublet_rate", "before_after_qc", "downstream_ARI_shift"],
                "blocking_reason": "no doublet ground truth or downstream ARI-shift benchmark is finalized",
                "next_gap": "score QC by before/after audit and downstream SDD stability",
            }
        )
    elif function == "pathway_enrichment":
        pathway_recovery = overnight_summary.get("pathway_go_bp_recovery_20260605") or {}
        breast_spotlight_bridge = (
            overnight_summary.get("core8_breast_spotlight_clusterprofiler_pyscenic_bridge_contract_20260605")
            or {}
        )
        breast_rctd_bridge = overnight_summary.get("core8_breast_rctd_fgsea_genie3_bridge_contract_20260605") or {}
        retina_rctd_bridge = (
            overnight_summary.get("core8_retina_wt3_rctd_fgsea_genie3_casefix_bridge_contract_20260605")
            or {}
        )
        retina_native_auto_bridge = (
            overnight_summary.get("core8_retina_wt3_rctd_fgsea_genie3_native_cci_auto_casefix_bridge_contract_20260605")
            or {}
        )
        retina_decoupler_bridge = (
            overnight_summary.get("core8_retina_dv2_singler_tangram_decoupler_arboreto_native_cci_auto_bridge_contract_20260605")
            or {}
        )
        decoupler_activity = overnight_summary.get("pathway_decoupler_activity_adapter_20260605") or {}
        breast_decoupler_activity_bridge = (
            overnight_summary.get("core8_breast_decoupler_activity_cellchat_bridge_contract_20260605")
            or {}
        )
        aucell = overnight_summary.get("pathway_aucell_adapter_20260605") or {}
        breast_aucell_bridge = (
            overnight_summary.get("core8_breast_aucell_cellchat_bridge_contract_20260605")
            or {}
        )
        gsva = overnight_summary.get("pathway_gsva_adapter_20260605") or {}
        if pathway_recovery:
            best_run = pathway_recovery.get("best_run") or {}
            connected_tools = pathway_recovery.get("connected_or_smoked_tools") or ["gseapy_prerank_plus_ora"]
            decoupler_rankings = pathway_recovery.get("decoupler_ora_core8_rankings") or {}
            decoupler_activity_representative = decoupler_activity.get("representative_svg_go_bp") or {}
            decoupler_activity_core8 = decoupler_activity.get("core8_breast_bridge") or {}
            aucell_representative = aucell.get("representative_svg_go_bp") or {}
            aucell_core8 = aucell.get("core8_breast_bridge") or {}
            gsva_representative = gsva.get("representative_svg_hallmark") or {}
            gsva_core8 = gsva.get("core8_retina_dv1_go_bp_full8_bridge") or {}
            evidence_artifacts = [
                pathway_recovery.get("canonical_target_table"),
                best_run.get("metrics_json"),
                (pathway_recovery.get("fgsea_go_bp_prerank") or {}).get("metrics_json"),
                (pathway_recovery.get("clusterprofiler_go_bp_gsea") or {}).get("metrics_json"),
                (decoupler_rankings.get("hypothalamic4") or {}).get("result_json"),
                (decoupler_rankings.get("retina_tn2") or {}).get("result_json"),
                decoupler_rankings.get("core8_bridge_contract"),
                decoupler_activity_representative.get("result_json"),
                decoupler_activity_core8.get("result_json"),
                decoupler_activity_core8.get("contract_json"),
                decoupler_activity_core8.get("arbitration_json"),
                decoupler_activity_core8.get("evidence_summary_json"),
                aucell_representative.get("result_json"),
                aucell_core8.get("result_json"),
                aucell_core8.get("contract_json"),
                aucell_core8.get("arbitration_json"),
                aucell_core8.get("evidence_summary_json"),
                gsva_representative.get("result_json"),
                gsva_core8.get("result_json"),
                gsva_core8.get("contract_json"),
                gsva_core8.get("arbitration_json"),
            ]
            if breast_spotlight_bridge:
                evidence_artifacts.extend(
                    [
                        breast_spotlight_bridge.get("contract_json"),
                        breast_spotlight_bridge.get("evidence_summary_json"),
                    ]
                )
            if breast_rctd_bridge:
                evidence_artifacts.extend(
                    [
                        breast_rctd_bridge.get("contract_json"),
                        breast_rctd_bridge.get("evidence_summary_json"),
                    ]
                )
            if retina_rctd_bridge:
                evidence_artifacts.extend(
                    [
                        retina_rctd_bridge.get("contract_json"),
                        retina_rctd_bridge.get("evidence_summary_json"),
                    ]
                )
            if retina_native_auto_bridge:
                evidence_artifacts.extend(
                    [
                        retina_native_auto_bridge.get("contract_json"),
                        retina_native_auto_bridge.get("evidence_summary_json"),
                    ]
                )
            if retina_decoupler_bridge:
                evidence_artifacts.extend(
                    [
                        retina_decoupler_bridge.get("contract_json"),
                        retina_decoupler_bridge.get("evidence_summary_json"),
                    ]
                )
            if breast_decoupler_activity_bridge:
                evidence_artifacts.extend(
                    [
                        breast_decoupler_activity_bridge.get("contract_json"),
                        breast_decoupler_activity_bridge.get("arbitration_json"),
                        breast_decoupler_activity_bridge.get("evidence_summary_json"),
                    ]
                )
            if breast_aucell_bridge:
                evidence_artifacts.extend(
                    [
                        breast_aucell_bridge.get("contract_json"),
                        breast_aucell_bridge.get("arbitration_json"),
                        breast_aucell_bridge.get("evidence_summary_json"),
                    ]
                )
            best_metric_summary = dict(best_run)
            if decoupler_activity:
                best_metric_summary["decoupler_activity_representative_n_activity_pathways"] = (
                    decoupler_activity_representative.get("n_activity_pathways")
                )
                best_metric_summary["decoupler_activity_core8_n_activity_pathways"] = (
                    decoupler_activity_core8.get("n_activity_pathways")
                )
                best_metric_summary["decoupler_activity_core8_selected_count"] = (
                    decoupler_activity_core8.get("selected_count")
                )
                best_metric_summary["decoupler_activity_core8_blocked_count"] = (
                    decoupler_activity_core8.get("blocked_count")
                )
            if aucell:
                best_metric_summary["aucell_representative_n_activity_pathways"] = (
                    aucell_representative.get("n_activity_pathways")
                )
                best_metric_summary["aucell_core8_n_activity_pathways"] = aucell_core8.get(
                    "n_activity_pathways"
                )
                best_metric_summary["aucell_core8_selected_count"] = aucell_core8.get("selected_count")
                best_metric_summary["aucell_core8_blocked_count"] = aucell_core8.get("blocked_count")
            if gsva:
                best_metric_summary["gsva_representative_n_activity_pathways"] = (
                    gsva_representative.get("n_activity_pathways")
                )
                best_metric_summary["gsva_core8_n_activity_pathways"] = gsva_core8.get(
                    "n_activity_pathways"
                )
                best_metric_summary["gsva_core8_selected_count"] = gsva_core8.get("selected_count")
                best_metric_summary["gsva_core8_blocked_count"] = gsva_core8.get("blocked_count")
            base.update(
                {
                    "benchmark_status": "bounded_biological_recovery_available_not_leaderboard",
                    "primary_metrics": ["known_pathway_recovery", "top_pathway_overlap"],
                    "connected_or_smoked_tools": connected_tools,
                    "best_current_tool": "gseapy_prerank_plus_ora_go_bp",
                    "best_metric_summary": best_metric_summary,
                    "evidence_artifacts": [str(path) for path in evidence_artifacts if path],
                    "blocking_reason": (
                        "GO BP prerank recovers known DLPFC myelination and synaptic/neuron themes, "
                        "and decoupler ORA/activity, AUCell, and GSVA/ssGSEA now have bounded adapter and Core8 bridge evidence, "
                        "but target definitions remain not_direct_dataset_leaderboard"
                    ),
                    "next_gap": "define direct pathway benchmark truth before any pathway leaderboard claim",
                }
            )
            return base
        base.update(
            {
                "benchmark_status": "smoke_only",
                "primary_metrics": ["known_pathway_recovery", "top_pathway_overlap"],
                "blocking_reason": "current Hallmark/DLPFC-like recovery remains weak and dataset-dependent",
                "next_gap": "choose dataset-specific pathway truth and gene sets before benchmark claims",
            }
        )
    elif function == "gene_regulatory_network":
        grn_bridge = overnight_summary.get("core8_merfish_retina_mouse_tf_bridge_contract") or {}
        grn_standalone = overnight_summary.get("grn_merfish_retina_mouse_tf_bounded") or {}
        grn_hypothalamic = overnight_summary.get("grn_hypothalamic_mouse_tf_bounded") or {}
        grn_genie3 = overnight_summary.get("grn_genie3_hypothalamic_slice10_mouse_tfs") or {}
        grn_genie3_cross = overnight_summary.get("grn_genie3_cross_input_20260605") or {}
        grn_pyscenic = overnight_summary.get("grn_pyscenic_grnboost2_hypothalamic_slice10_mouse_tfs_20260605") or {}
        breast_pyscenic_bridge = (
            overnight_summary.get("core8_breast_spotlight_clusterprofiler_pyscenic_bridge_contract_20260605")
            or {}
        )
        breast_genie3_bridge = overnight_summary.get("core8_breast_rctd_fgsea_genie3_bridge_contract_20260605") or {}
        retina_genie3_bridge = (
            overnight_summary.get("core8_retina_wt3_rctd_fgsea_genie3_casefix_bridge_contract_20260605")
            or {}
        )
        retina_native_auto_genie3_bridge = (
            overnight_summary.get("core8_retina_wt3_rctd_fgsea_genie3_native_cci_auto_casefix_bridge_contract_20260605")
            or {}
        )
        grn_lightcheck_contracts = [
            Path("outputs/grn_agent_lightcheck_20260607_arboreto_fresh2/agent_function_result_contract.v1.json"),
            Path("outputs/grn_agent_lightcheck_20260607_pyscenic_fresh2/agent_function_result_contract.v1.json"),
            Path("outputs/grn_agent_lightcheck_20260607_genie3_fresh2/agent_function_result_contract.v1.json"),
            Path("outputs/grn_agent_lightcheck_20260607_celloracle_fresh3/agent_function_result_contract.v1.json"),
            Path("outputs/grn_agent_lightcheck_20260607_scing_fresh2/agent_function_result_contract.v1.json"),
            Path("outputs/grn_agent_lightcheck_20260607_dictys_fresh_executable_osmfish2/agent_function_result_contract.v1.json"),
            Path("outputs/grn_agent_lightcheck_20260607_scripro_fresh_executable/agent_function_result_contract.v1.json"),
        ]
        grn_artifacts = [
            grn_bridge.get("contract_json"),
            grn_bridge.get("evidence_summary_json"),
            grn_standalone.get("result_json"),
            grn_standalone.get("edges_csv"),
            grn_hypothalamic.get("result_json"),
            grn_hypothalamic.get("edges_csv"),
            grn_genie3.get("result_json"),
            grn_genie3.get("edges_csv"),
            grn_genie3_cross.get("summary_json"),
            grn_genie3_cross.get("summary_csv"),
            grn_genie3_cross.get("summary_md"),
            grn_pyscenic.get("result_json"),
            grn_pyscenic.get("edges_csv"),
            grn_pyscenic.get("resource_audit_json"),
            breast_pyscenic_bridge.get("contract_json"),
            breast_pyscenic_bridge.get("arbitration_json"),
            breast_pyscenic_bridge.get("evidence_summary_json"),
            breast_genie3_bridge.get("contract_json"),
            breast_genie3_bridge.get("arbitration_json"),
            breast_genie3_bridge.get("evidence_summary_json"),
            retina_genie3_bridge.get("contract_json"),
            retina_genie3_bridge.get("arbitration_json"),
            retina_genie3_bridge.get("evidence_summary_json"),
            retina_native_auto_genie3_bridge.get("contract_json"),
            retina_native_auto_genie3_bridge.get("arbitration_json"),
            retina_native_auto_genie3_bridge.get("evidence_summary_json"),
            *grn_lightcheck_contracts,
        ]
        grn_artifacts = [str(path) for path in grn_artifacts if path]
        best_metric_summary = {}
        if grn_bridge:
            best_metric_summary.update(
                {
                    "merfish_retina_bridge_selected_count": grn_bridge.get("selected_count"),
                    "merfish_retina_bridge_blocked_count": grn_bridge.get("blocked_count"),
                    "merfish_retina_bridge_grn_edges": grn_bridge.get("grn_edges"),
                    "merfish_retina_bridge_tfs_used": grn_bridge.get("grn_tfs_used"),
                }
            )
        if grn_standalone:
            best_metric_summary.update(
                {
                    "standalone_merfish_retina_grn_edges": grn_standalone.get("n_edges"),
                    "standalone_merfish_retina_tfs_used": grn_standalone.get("n_tfs_used"),
                }
            )
        if grn_hypothalamic:
            best_metric_summary.update(
                {
                    "standalone_hypothalamic_grn_edges": grn_hypothalamic.get("n_edges"),
                    "standalone_hypothalamic_tfs_used": grn_hypothalamic.get("n_tfs_used"),
                }
            )
        if grn_genie3:
            best_metric_summary.update(
                {
                    "standalone_genie3_hypothalamic_slice10_edges": grn_genie3.get("n_edges"),
                    "standalone_genie3_hypothalamic_slice10_tfs_used": grn_genie3.get("n_tfs_used"),
                    "standalone_genie3_hypothalamic_slice10_top_edge": grn_genie3.get("top_edge"),
                }
            )
        if grn_genie3_cross:
            best_metric_summary.update(
                {
                    "genie3_cross_input_run_count": grn_genie3_cross.get("run_count"),
                    "genie3_cross_input_completed_count": grn_genie3_cross.get("completed_count"),
                    "genie3_cross_input_failed_count": grn_genie3_cross.get("failed_count"),
                }
            )
        if grn_pyscenic:
            best_metric_summary.update(
                {
                    "pyscenic_grnboost2_hypothalamic_edges": grn_pyscenic.get("n_edges"),
                    "pyscenic_grnboost2_hypothalamic_tfs_used": grn_pyscenic.get("n_tfs_used"),
                    "pyscenic_full_scenic_pipeline_ready": grn_pyscenic.get("full_scenic_pipeline_ready"),
                }
            )
        if breast_pyscenic_bridge:
            bridge_metrics = breast_pyscenic_bridge.get("key_metrics") or {}
            best_metric_summary.update(
                {
                    "breast_pyscenic_bridge_selected_count": breast_pyscenic_bridge.get("selected_count"),
                    "breast_pyscenic_bridge_blocked_count": breast_pyscenic_bridge.get("blocked_count"),
                    "breast_pyscenic_bridge_grn_edges": bridge_metrics.get("grn_n_edges"),
                    "breast_pyscenic_bridge_grn_tfs_used": bridge_metrics.get("grn_n_tfs_used"),
                }
            )
        if breast_genie3_bridge:
            bridge_metrics = breast_genie3_bridge.get("key_metrics") or {}
            best_metric_summary.update(
                {
                    "breast_genie3_bridge_selected_count": breast_genie3_bridge.get("selected_count"),
                    "breast_genie3_bridge_blocked_count": breast_genie3_bridge.get("blocked_count"),
                    "breast_genie3_bridge_grn_edges": bridge_metrics.get("grn_n_edges"),
                    "breast_genie3_bridge_grn_tfs_used": bridge_metrics.get("grn_n_tfs_used"),
                }
            )
        if retina_genie3_bridge:
            bridge_metrics = retina_genie3_bridge.get("key_metrics") or {}
            best_metric_summary.update(
                {
                    "retina_genie3_bridge_selected_count": retina_genie3_bridge.get("selected_count"),
                    "retina_genie3_bridge_blocked_count": retina_genie3_bridge.get("blocked_count"),
                    "retina_genie3_bridge_grn_edges": bridge_metrics.get("grn_n_edges"),
                    "retina_genie3_bridge_grn_tfs_used": bridge_metrics.get("grn_n_tfs_used"),
                }
            )
        if retina_native_auto_genie3_bridge:
            bridge_metrics = retina_native_auto_genie3_bridge.get("key_metrics") or {}
            best_metric_summary.update(
                {
                    "retina_native_auto_genie3_bridge_selected_count": retina_native_auto_genie3_bridge.get("selected_count"),
                    "retina_native_auto_genie3_bridge_blocked_count": retina_native_auto_genie3_bridge.get("blocked_count"),
                    "retina_native_auto_genie3_bridge_grn_edges": bridge_metrics.get("grn_n_edges"),
                    "retina_native_auto_genie3_bridge_grn_tfs_used": bridge_metrics.get("grn_n_tfs_used"),
                }
            )
        base.update(
            {
                "benchmark_status": "interpretation_contract_only",
                "primary_metrics": ["edge_recovery", "AUPRC", "motif_support"],
                "connected_or_smoked_tools": [
                    "arboreto_grnboost2",
                    "genie3",
                    "pyscenic_grnboost2",
                    "celloracle",
                    "scing",
                    "dictys",
                    "scripro",
                ],
                "best_current_tool": (
                    "arboreto_grnboost2/genie3/pyscenic_grnboost2/"
                    "celloracle/scing/dictys/scripro_interpretation_contracts"
                ),
                "best_metric_summary": best_metric_summary,
                "evidence_artifacts": grn_artifacts,
                "blocking_reason": (
                    "current Arboreto/GENIE3/pySCENIC/CellOracle/SCING/Dictys/SCRIPro GRN-only outputs are "
                    "interpretation contracts, not validated GRN leaderboard evidence; Dictys is bounded "
                    "network-reconstruct evidence only, and SCRIPro is bounded RNA/LISA reference-stage evidence only"
                ),
                "next_gap": (
                    "seven GRN tools now provide direct bounded Agent route evidence; SCENIC+ still needs the hg38 cisTarget "
                    "rankings feather, and GRN truth/motif validation is still required before ranking tools"
                ),
            }
        )
    return base


def _reporting_guardrails(arbitration: dict[str, Any], overnight_summary: dict[str, Any]) -> dict[str, Any]:
    report_consumption = overnight_summary.get("core8_report_consumption_20260605_1220") or {}
    label_guardrail = overnight_summary.get("core8_arbitration_evidence_labels_20260605_1226") or {}
    retained = label_guardrail.get("retained_artifacts_rewritten") or {}
    script_label_counts = arbitration.get("evidence_label_counts") or {}
    if not script_label_counts and arbitration.get("selected_results"):
        script_label_counts = {"bridge_smoke": len(arbitration.get("selected_results") or [])}
    return {
        "allowed_evidence_labels": label_guardrail.get("allowed_labels")
        or ["benchmark", "bounded_benchmark", "bridge_smoke", "proxy", "blocked"],
        "core8_evidence_summary_report_payload_consumed": report_consumption.get("status") == "completed",
        "core8_evidence_summary_not_full_benchmark": bool(
            report_consumption.get("not_full_performance_benchmark", True)
        ),
        "script_smoke_arbitration_label_counts": script_label_counts,
        "retained_core8_arbitration_files": retained.get("core8_result_arbitration_files"),
        "retained_core8_arbitration_label_counts": retained.get("label_counts") or {},
        "retained_core8_arbitration_missing_or_invalid_labels": retained.get("missing_or_invalid_labels"),
        "claim_boundary": label_guardrail.get("claim_boundary")
        or "Evidence labels prevent bridge/proxy/block evidence from being over-read as benchmark performance.",
    }


def _best_by_metric(items: dict[str, Any], metric: str) -> tuple[str | None, dict[str, Any]]:
    best_name: str | None = None
    best_value: float | None = None
    for name, payload in items.items():
        if not isinstance(payload, dict):
            continue
        value = payload.get(metric)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if best_value is None or float(value) > best_value:
                best_name = str(name)
                best_value = float(value)
    if best_name is None:
        return None, {}
    return best_name, dict(items[best_name])


def _best_claim_ready_tool(rows: list[dict[str, Any]]) -> str | None:
    best_row: dict[str, Any] | None = None
    for row in rows:
        if best_row is None or float(row.get("f1") or 0.0) > float(best_row.get("f1") or 0.0):
            best_row = row
    if not best_row:
        return None
    tool = best_row.get("tool")
    return str(tool) if tool else None


def _valid_stagate_metric_evidence(payload: dict[str, Any]) -> bool:
    metrics = payload.get("metrics")
    return (
        payload.get("schema_version") == "stagate_sdd_metric_evidence.v1"
        and payload.get("function") == "spatial_domain_detection"
        and payload.get("tool") == "stagate"
        and payload.get("evidence_level") == "bounded_retained_agent_output_metric_table"
        and payload.get("benchmark_claim_ready") is False
        and payload.get("not_full_sdd_leaderboard") is True
        and isinstance(metrics, dict)
        and metrics.get("domain_column") == "stagate_domains"
        and all(key in metrics for key in ("ari", "nmi", "pas"))
    )


def _valid_cellnest_metric_evidence(payload: dict[str, Any]) -> bool:
    return (
        payload.get("schema_version") == "cellnest_bounded_metric_evidence.v1"
        and payload.get("tool") == "cellnest"
        and payload.get("function") == "cell_communication"
        and payload.get("evidence_level") == "bounded_route_schema_metric_table"
        and payload.get("benchmark_claim_ready") is False
        and payload.get("leaderboard_claim_ready") is False
        and payload.get("metrics_claim") == "route_schema_evidence_only"
        and isinstance(payload.get("route_metrics"), dict)
        and isinstance(payload.get("schema_metrics"), dict)
    )


def _collect_cell_type_agent_contracts(root: Path) -> dict[str, dict[str, Any]]:
    return _collect_agent_function_contracts(root, "cell_type_annotation")


def _collect_agent_function_contracts(root: Path, function: str) -> dict[str, dict[str, Any]]:
    base = root / "outputs/overnight_agent_tool_integration_20260605"
    if not base.is_dir():
        return {}
    contracts: dict[str, dict[str, Any]] = {}
    for path in sorted(base.rglob("agent_function_result_contract.v1.json")):
        payload = _read_json(path, default={})
        if payload.get("schema_version") != "agent_function_result_contract.v1":
            continue
        if payload.get("status") != "passed" or payload.get("function") != function:
            continue
        tool = str(payload.get("tool") or "").strip().lower().replace("-", "_")
        if not tool:
            continue
        metrics = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else {}
        contracts[tool] = {
            "contract_path": _relative_path(root, path),
            "metrics": metrics,
        }
    return contracts


def _latest_overnight_summary_path(root: Path) -> Path:
    exact = root / "outputs/overnight_core8_20260604_2224/overnight_core8_summary.v1.json"
    if exact.exists():
        return exact
    candidates = sorted((root / "outputs").glob("overnight_core8_*/overnight_core8_summary.v1.json"))
    return candidates[-1] if candidates else exact


def _first_existing(root: Path, relative_paths: list[Path]) -> Path | None:
    for relative_path in relative_paths:
        path = root / relative_path
        if path.exists():
            return path
    return None


def _read_json(path: Path, *, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default
    return payload if isinstance(payload, dict) else default


def _relative_path(root: Path, path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()
