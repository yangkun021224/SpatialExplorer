#!/usr/bin/env python3
"""Build a Core7 real-data rerun plan from the authenticity audit."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "core7_real_data_rerun_plan.v1"

DEFAULT_PATHS = {
    "qc_h5ad": "data/derived/unpacked_benchmarks/SDMBench/001_SDMBench_10x_visium_datasets_43f813eb44/151673.h5ad",
    "qc_raw_h5": "data/derived/unpacked_benchmarks/BenchmarkST/012_BenchmarkST_DLPFC_dataset_for_ST_studies_660b5bdd43/DLPFC12__extracted_1b9e953ff4/DLPFC12/151673/151673_raw_feature_bc_matrix.h5",
    "sdd_mvc_h5ad": "outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602/data/adata_cache.h5ad",
    "svg_mouse_brain_h5ad": "data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/simulation_data/01_10x_Visium_mouse_brain.h5ad",
    "celltype_spatial_h5ad": "data/derived/cell_type_annotation_trial_assets/MERFISH_retina/spatial/DV1.h5ad",
    "celltype_reference_h5ad": "data/derived/cell_type_annotation_trial_assets/MERFISH_retina/scRNA/mouse_LD_P60.h5ad",
    "celltype_truth_csv": "data/derived/cell_type_annotation_trials/truth/MERFISH_retina_DV1_truth.csv",
    "deconv_spatial_h5ad": "data/derived/unpacked_benchmarks/BenchmarkST/021_BenchmarkST_data_cd7895abe0/data/visium_human_breast_cancer/human_bc_spatial_CID4290.h5ad",
    "deconv_reference_h5ad": "data/derived/unpacked_benchmarks/BenchmarkST/021_BenchmarkST_data_cd7895abe0/data/visium_human_breast_cancer/human_bc_scrna.h5ad",
    "cci_h5ad": "outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/data/cellnest_context.h5ad",
    "cci_expression_csv": "data/datasets/Cell_Communication/data/IPMN_LG1_exprsn_df.csv",
    "pathway_svg_csv": "outputs/svg_contract_trial_20260603_execute/moran_i_01_mouse_brain/moran_i.csv",
}

DECONV_ORIGINAL_RUNNER_NEEDED = {
    "berglund",
    "dstg",
    "sd2",
    "spicemix",
}
DO_NOT_RERUN_STATUSES = {
    "support_or_resource_not_independent_tool",
    "semantic_mismatch_not_counted",
    "proxy_or_fallback_not_counted",
}
SPECIAL_CAVEAT_STATUSES = {
    "bounded_real_data_algorithm_execution_with_caveat",
    "bounded_route_schema_evidence",
    "bounded_bridge_or_proxy_metric_evidence",
    "coordinate_mapping_evidence_only",
    "bounded_route_output_metric_low_claim",
}

CSV_FIELDS = [
    "function",
    "tool",
    "priority_rank",
    "action",
    "local_dataset_ready",
    "estimated_download_required",
    "download_policy",
    "command",
    "notes",
    "required_resources",
]


def build_core7_real_data_rerun_plan(root: Path, *, audit_path: Path) -> dict[str, Any]:
    root = Path(root)
    audit_path = audit_path if audit_path.is_absolute() else root / audit_path
    audit = json.loads(audit_path.read_text(encoding="utf-8"))

    rows = [_plan_row(root, row) for row in audit.get("rows") or []]
    rows.sort(key=lambda row: (row["priority_rank"], row["function"], row["tool"]))
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": "core7_real_data_rerun_plan_excluding_grn",
        "source_audit": _relative(root, audit_path),
        "summary": _build_summary(rows),
        "functions": _summarize_functions(rows),
        "rows": rows,
        "guardrails": [
            "Do not start downloads expected to take more than two minutes; request user download links/resources instead.",
            "Retained prediction CSV tools require original runner implementation before they can become fresh algorithm reruns.",
            "Support/resource rows and semantic mismatches should not be forced into standalone reruns.",
        ],
    }


def _plan_row(root: Path, audit_row: dict[str, Any]) -> dict[str, Any]:
    function = str(audit_row.get("function") or "")
    tool = str(audit_row.get("tool") or "")
    authenticity = str(audit_row.get("authenticity_status") or "")
    needs_resource = bool(audit_row.get("needs_user_resource"))
    required_resources = list(audit_row.get("required_resources") or [])

    if needs_resource:
        action = "needs_user_resource"
        priority_rank = 20
        command = ""
        notes = "User-provided resource is required before a real rerun is scientifically valid."
        download_policy = "user_download_required_if_over_2_min"
    elif function == "deconvolution" and tool in DECONV_ORIGINAL_RUNNER_NEEDED:
        action = "needs_original_runner_implementation"
        priority_rank = 10
        command = ""
        notes = "Current evidence validates retained prediction CSV only; implement/connect the original method runner before rerunning."
        download_policy = "no_download_until_runner_gap_is_resolved"
    elif authenticity in DO_NOT_RERUN_STATUSES:
        action = "do_not_rerun_as_independent_tool"
        priority_rank = 90
        command = ""
        notes = "Not an independent valid rerun target under current function semantics."
        download_policy = "not_applicable"
    elif authenticity in SPECIAL_CAVEAT_STATUSES:
        action = "fresh_bounded_rerun_available_with_caveat"
        priority_rank = 30
        command = _command_for(function, tool)
        notes = "Fresh bounded rerun is possible, but the audit caveat remains unless a fuller workflow is implemented."
        download_policy = "no_external_download_expected"
    else:
        action = "fresh_bounded_rerun_available"
        priority_rank = 40
        command = _command_for(function, tool)
        notes = "Fresh bounded rerun can use existing local real-data resources."
        download_policy = "no_external_download_expected"

    local_paths = _local_paths_for(function, tool)
    local_dataset_ready = bool(local_paths) and all((root / path).exists() for path in local_paths)
    if action in {"needs_original_runner_implementation", "needs_user_resource", "do_not_rerun_as_independent_tool"}:
        local_dataset_ready = False if action == "needs_user_resource" else local_dataset_ready
    estimated_download_required = "yes_user_resource" if needs_resource else "no_known_download"

    return {
        "function": function,
        "tool": tool,
        "authenticity_status": authenticity,
        "priority_rank": priority_rank,
        "action": action,
        "local_dataset_ready": local_dataset_ready,
        "local_dataset_paths": local_paths,
        "estimated_download_required": estimated_download_required,
        "download_policy": download_policy,
        "required_resources": required_resources,
        "command": command,
        "notes": notes,
        "audit_risk_flags": audit_row.get("risk_flags") or [],
    }


def _local_paths_for(function: str, tool: str) -> list[str]:
    if function == "quality_control":
        paths = [DEFAULT_PATHS["qc_h5ad"]]
        if tool == "cellbender":
            paths.append(DEFAULT_PATHS["qc_raw_h5"])
        return paths
    if function == "spatial_domain_detection":
        return [DEFAULT_PATHS["sdd_mvc_h5ad"]]
    if function == "spatial_variable_genes":
        return [DEFAULT_PATHS["svg_mouse_brain_h5ad"]]
    if function == "cell_type_annotation":
        return [
            DEFAULT_PATHS["celltype_spatial_h5ad"],
            DEFAULT_PATHS["celltype_reference_h5ad"],
            DEFAULT_PATHS["celltype_truth_csv"],
        ]
    if function == "deconvolution":
        return [DEFAULT_PATHS["deconv_spatial_h5ad"], DEFAULT_PATHS["deconv_reference_h5ad"]]
    if function == "pathway_enrichment":
        return [DEFAULT_PATHS["pathway_svg_csv"]]
    if function == "cell_communication":
        return [DEFAULT_PATHS["cci_h5ad"], DEFAULT_PATHS["cci_expression_csv"]]
    return []


def _command_for(function: str, tool: str) -> str:
    tag = f"core7_realdata_rerun_20260608/{function}/{tool}"
    if function == "quality_control":
        cmd = (
            f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_qc_contract.py "
            f"--tool {tool} --h5ad-path {DEFAULT_PATHS['qc_h5ad']} "
            f"--out-dir outputs/{tag} --max-obs 240 --max-vars 600"
        )
        if tool == "cellbender":
            cmd += f" --cellbender-raw-h5 {DEFAULT_PATHS['qc_raw_h5']}"
        return cmd
    if function == "spatial_domain_detection":
        max_obs = 640 if tool == "novae" else 160
        return (
            f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_sdd_contract.py "
            f"--tool {tool} --h5ad-path {DEFAULT_PATHS['sdd_mvc_h5ad']} "
            f"--out-dir outputs/{tag} --dataset-name core7_mvc_realdata --max-obs {max_obs} --max-vars 300"
        )
    if function == "spatial_variable_genes":
        return (
            f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_svg_contract.py "
            f"--tool {tool} --h5ad-path {DEFAULT_PATHS['svg_mouse_brain_h5ad']} "
            f"--out-dir outputs/{tag} --max-obs 120 --max-vars 200 --max-genes 60 --n-perms 20"
        )
    if function == "cell_type_annotation":
        return (
            f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_cell_type_contract.py "
            f"--tool {tool} --spatial-h5ad {DEFAULT_PATHS['celltype_spatial_h5ad']} "
            f"--reference-h5ad {DEFAULT_PATHS['celltype_reference_h5ad']} "
            f"--truth-csv {DEFAULT_PATHS['celltype_truth_csv']} --truth-column celltype "
            f"--out-dir outputs/{tag} --label-column celltype --max-obs 120 --max-vars 700 "
            f"--max-genes 400 --max-reference-cells 1000"
        )
    if function == "deconvolution":
        if tool == "rctd":
            return (
                f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_deconvolution_contract.py "
                f"--tool {tool} --spatial-h5ad {DEFAULT_PATHS['deconv_spatial_h5ad']} "
                f"--reference-h5ad {DEFAULT_PATHS['deconv_reference_h5ad']} "
                f"--out-dir outputs/{tag} --label-column celltype_subset --max-obs 120 --max-vars 0 "
                f"--max-spots 120 --max-genes 300 --max-reference-cells 800"
            )
        if tool == "stdeconvolve":
            return (
                f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_deconvolution_contract.py "
                f"--tool {tool} --spatial-h5ad {DEFAULT_PATHS['deconv_spatial_h5ad']} "
                f"--reference-h5ad {DEFAULT_PATHS['deconv_reference_h5ad']} "
                f"--out-dir outputs/{tag} --label-column celltype_subset --max-obs 80 --max-vars 0 "
                f"--max-spots 80 --max-genes 500 --max-reference-cells 0"
            )
        return (
            f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_deconvolution_contract.py "
            f"--tool {tool} --spatial-h5ad {DEFAULT_PATHS['deconv_spatial_h5ad']} "
            f"--reference-h5ad {DEFAULT_PATHS['deconv_reference_h5ad']} "
            f"--out-dir outputs/{tag} --label-column celltype_subset --max-obs 30 --max-vars 200 "
            f"--max-spots 30 --max-genes 160 --max-reference-cells 800"
        )
    if function == "pathway_enrichment":
        pathway_tool = {
            "gseapy": "gseapy_dual",
            "clusterprofiler": "clusterprofiler_gsea",
            "decoupler": "decoupler_ora",
        }.get(tool, tool)
        return (
            f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_pathway_contract_trial.py "
            f"--tool {pathway_tool} --svg-csv {DEFAULT_PATHS['pathway_svg_csv']} "
            f"--out-dir outputs/{tag} --top-n 100 --permutations 20"
        )
    if function == "cell_communication":
        return (
            f"/home/indulge/envs/spatial-explorer/bin/python scripts/run_agent_function_cci_contract.py "
            f"--tool {tool} --h5ad-path {DEFAULT_PATHS['cci_h5ad']} "
            f"--expression-csv {DEFAULT_PATHS['cci_expression_csv']} "
            f"--out-dir outputs/{tag} --max-obs 48 --max-vars 128 --max-cells 48 "
            f"--max-genes 128 --max-interactions 60 --num-epoch 1 --timeout-seconds 900"
        )
    return ""


def _build_summary(rows: list[dict[str, Any]]) -> dict[str, int]:
    actions = Counter(row["action"] for row in rows)
    return {
        "tool_row_count": len(rows),
        "fresh_bounded_rerun_available_count": actions["fresh_bounded_rerun_available"],
        "fresh_bounded_rerun_available_with_caveat_count": actions[
            "fresh_bounded_rerun_available_with_caveat"
        ],
        "needs_original_runner_implementation_count": actions["needs_original_runner_implementation"],
        "needs_user_resource_count": actions["needs_user_resource"],
        "do_not_rerun_as_independent_tool_count": actions["do_not_rerun_as_independent_tool"],
        "local_dataset_ready_count": sum(1 for row in rows if row["local_dataset_ready"]),
    }


def _summarize_functions(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_function: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_function[row["function"]].append(row)
    summaries = []
    for function, function_rows in sorted(by_function.items()):
        actions = Counter(row["action"] for row in function_rows)
        summaries.append(
            {
                "function": function,
                "tool_count": len(function_rows),
                "fresh_bounded_rerun_available_count": actions["fresh_bounded_rerun_available"],
                "fresh_bounded_rerun_available_with_caveat_count": actions[
                    "fresh_bounded_rerun_available_with_caveat"
                ],
                "needs_original_runner_implementation_count": actions["needs_original_runner_implementation"],
                "needs_user_resource_count": actions["needs_user_resource"],
                "do_not_rerun_as_independent_tool_count": actions["do_not_rerun_as_independent_tool"],
            }
        )
    return summaries


def render_markdown(plan: dict[str, Any]) -> str:
    summary = plan["summary"]
    lines = [
        "# Core7 Real-Data Rerun Plan",
        "",
        "This plan is generated from the Core7 authenticity audit. It identifies what can be rerun immediately on local real-data resources, what needs original runner implementation, and what needs user-provided resources.",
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
            "| function | tools | fresh rerun | caveat rerun | needs runner | needs resource | do not rerun |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in plan["functions"]:
        lines.append(
            "| {function} | {tool_count} | {fresh_bounded_rerun_available_count} | {fresh_bounded_rerun_available_with_caveat_count} | {needs_original_runner_implementation_count} | {needs_user_resource_count} | {do_not_rerun_as_independent_tool_count} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## High Priority Runner Gaps",
            "",
            "| function | tool | action | notes |",
            "|---|---|---|---|",
        ]
    )
    for row in plan["rows"]:
        if row["action"] in {"needs_original_runner_implementation", "needs_user_resource"}:
            lines.append(
                f"| {row['function']} | `{row['tool']}` | `{row['action']}` | {row['notes']} |"
            )
    lines.extend(
        [
            "",
            "## Immediate Local Rerun Commands",
            "",
            "| function | tool | action | local data | command |",
            "|---|---|---|---:|---|",
        ]
    )
    for row in plan["rows"]:
        if row["command"]:
            command = row["command"].replace("|", "\\|")
            lines.append(
                f"| {row['function']} | `{row['tool']}` | `{row['action']}` | {'yes' if row['local_dataset_ready'] else 'no'} | `{command}` |"
            )
    return "\n".join(lines) + "\n"


def write_csv(plan: dict[str, Any], out_csv: Path) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in plan["rows"]:
            writer.writerow({field: _csv_value(row.get(field)) for field in CSV_FIELDS})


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
    parser.add_argument("--audit", type=Path, default=Path("docs/core7_tool_authenticity_audit_20260608.v1.json"))
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    parser.add_argument("--out-csv", type=Path, required=True)
    args = parser.parse_args()

    plan = build_core7_real_data_rerun_plan(args.root, audit_path=args.audit)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(render_markdown(plan), encoding="utf-8")
    write_csv(plan, args.out_csv)

    summary = plan["summary"]
    print(
        "rerun_rows={tool_row_count} fresh={fresh_bounded_rerun_available_count} "
        "caveat={fresh_bounded_rerun_available_with_caveat_count} "
        "needs_runner={needs_original_runner_implementation_count} "
        "needs_resource={needs_user_resource_count}".format(**summary)
    )


if __name__ == "__main__":
    main()
