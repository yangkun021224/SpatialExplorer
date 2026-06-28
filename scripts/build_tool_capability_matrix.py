#!/usr/bin/env python3
"""Build a conservative tool capability matrix from tools.json.

This is a documentation/audit generator, not a runtime selector. It converts
the current natural-language registry into a CSV that Tool Selector design can
review before any execution-path integration.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TOOLS_JSON = ROOT / "src/spatial_explorer/tool_registry/tools.json"
DEFAULT_OUT = ROOT / "docs/tool_strategy/tool_capability_matrix.csv"
DEFAULT_AUDIT = ROOT / "docs/tool_strategy/TOOL_CAPABILITY_MATRIX_AUDIT_20260602.md"


FIELDS = [
    "tool_id",
    "tool_name",
    "registry_category",
    "functional_group",
    "functional_subgroup",
    "primary_task",
    "secondary_tasks",
    "selection_role",
    "input_level",
    "requires_spatial_coordinates",
    "requires_expression_matrix",
    "requires_image",
    "requires_he_image",
    "requires_reference_scrna",
    "requires_cell_type_labels",
    "requires_ground_truth",
    "requires_batch_labels",
    "requires_multi_slice",
    "requires_molecule_coordinates",
    "requires_cancer_context",
    "requires_velocity_layers",
    "requires_prior_network",
    "requires_genomic_positions",
    "requires_histology_tiles",
    "supports_spot_level",
    "supports_cell_level",
    "supports_molecule_level",
    "supports_image_level",
    "supports_platforms",
    "supports_species",
    "output_contract",
    "output_location",
    "expected_artifacts",
    "runtime_class",
    "memory_class",
    "gpu_required",
    "environment_route",
    "availability_status",
    "benchmark_prior",
    "project_prior",
    "failure_risk",
    "supporting_tool",
    "needs_manual_review",
    "notes",
]


CATEGORY_META: dict[str, dict[str, Any]] = {
    "core_framework": {
        "group": "data_foundation",
        "subgroup": "core_framework",
        "task": "data_container_and_preprocessing",
        "role": "infrastructure",
        "input_level": "spot|cell|molecule|image|multi_slice",
        "output_contract": "validated data object or data transformation",
        "output_location": "AnnData/spatialdata object",
        "artifacts": "h5ad|zarr|summary",
        "runtime": "short",
        "memory": "medium",
    },
    "quality_control": {
        "group": "data_foundation",
        "subgroup": "quality_control",
        "task": "quality_control",
        "role": "primary_executable",
        "input_level": "spot|cell",
        "output_contract": "QC summary with before/after counts and modified layers or labels",
        "output_location": "csv/qc_summary.csv; adata.obs/layers",
        "artifacts": "csv|h5ad|figure",
        "runtime": "medium",
        "memory": "medium",
    },
    "imputation": {
        "group": "data_foundation",
        "subgroup": "imputation",
        "task": "expression_imputation",
        "role": "primary_executable",
        "input_level": "spot|cell",
        "output_contract": "imputed expression matrix with provenance",
        "output_location": "adata.layers['<tool>_imputed']",
        "artifacts": "h5ad|csv",
        "runtime": "medium",
        "memory": "medium",
    },
    "visualization": {
        "group": "data_foundation",
        "subgroup": "visualization",
        "task": "visualization",
        "role": "supporting",
        "input_level": "spot|cell|image|multi_slice",
        "output_contract": "figure or interactive visualization with source data reference",
        "output_location": "figures/",
        "artifacts": "png|html|napari_project",
        "runtime": "short",
        "memory": "low",
    },
    "multi_omics": {
        "group": "data_foundation",
        "subgroup": "multi_omics",
        "task": "multi_modal_data_container",
        "role": "infrastructure",
        "input_level": "spot|cell|multi_slice",
        "output_contract": "multi-modal data object with modality provenance",
        "output_location": "MuData object",
        "artifacts": "h5mu|h5ad",
        "runtime": "short",
        "memory": "medium",
    },
    "spatial_domain_detection": {
        "group": "spatial_structure",
        "subgroup": "spatial_domain_detection",
        "task": "spatial_domain_detection",
        "role": "primary_executable",
        "input_level": "spot|cell",
        "output_contract": "canonical spatial domain labels",
        "output_location": "adata.obs['<tool>_domains']",
        "artifacts": "h5ad|csv|figure",
        "runtime": "medium",
        "memory": "high",
    },
    "svg_detection": {
        "group": "spatial_structure",
        "subgroup": "spatially_variable_genes",
        "task": "spatially_variable_gene_detection",
        "role": "primary_executable",
        "input_level": "spot|cell",
        "output_contract": "ranked spatially variable gene table with scores",
        "output_location": "csv/spatial_variable_genes.csv",
        "artifacts": "csv|figure",
        "runtime": "medium",
        "memory": "medium",
    },
    "spatial_statistics": {
        "group": "spatial_structure",
        "subgroup": "spatial_statistics",
        "task": "spatial_statistics",
        "role": "primary_or_supporting",
        "input_level": "spot|cell",
        "output_contract": "spatial statistic table or graph in AnnData",
        "output_location": "adata.uns/obsp; csv/",
        "artifacts": "h5ad|csv|figure",
        "runtime": "medium",
        "memory": "medium",
    },
    "spatial_alignment": {
        "group": "spatial_structure",
        "subgroup": "spatial_alignment",
        "task": "spatial_alignment",
        "role": "primary_executable",
        "input_level": "multi_slice|image",
        "output_contract": "alignment transform or aligned coordinates",
        "output_location": "adata.obsm['<tool>_aligned_spatial']; csv/alignment_transform.csv",
        "artifacts": "h5ad|csv|figure",
        "runtime": "long",
        "memory": "high",
    },
    "cell_type_annotation": {
        "group": "cell_identity_and_composition",
        "subgroup": "cell_type_annotation",
        "task": "cell_type_annotation",
        "role": "primary_executable",
        "input_level": "cell|spot",
        "output_contract": "cell type labels or explicitly marked proxy labels",
        "output_location": "adata.obs['<tool>_cell_type']",
        "artifacts": "h5ad|csv",
        "runtime": "medium",
        "memory": "medium",
    },
    "deconvolution": {
        "group": "cell_identity_and_composition",
        "subgroup": "deconvolution",
        "task": "cell_type_deconvolution",
        "role": "primary_executable",
        "input_level": "spot",
        "output_contract": "cell type proportion matrix",
        "output_location": "adata.obsm['<tool>_proportions']; csv/cell_type_proportions.csv",
        "artifacts": "h5ad|csv|figure",
        "runtime": "long",
        "memory": "high",
    },
    "cell_segmentation": {
        "group": "cell_identity_and_composition",
        "subgroup": "cell_segmentation",
        "task": "cell_segmentation",
        "role": "primary_executable",
        "input_level": "image|molecule",
        "output_contract": "segmentation masks or cell boundaries with coordinate provenance",
        "output_location": "spatialdata labels/shapes; masks/",
        "artifacts": "mask|geojson|zarr|figure",
        "runtime": "long",
        "memory": "high",
    },
    "cell_communication": {
        "group": "spatial_biology",
        "subgroup": "cell_communication",
        "task": "cell_cell_communication",
        "role": "primary_or_proxy_executable",
        "input_level": "spot|cell",
        "output_contract": "interaction table with source/target and ligand-receptor or proxy score",
        "output_location": "csv/cell_communication.csv",
        "artifacts": "csv|figure",
        "runtime": "long",
        "memory": "medium",
    },
    "spatial_interaction": {
        "group": "spatial_biology",
        "subgroup": "spatial_interaction",
        "task": "spatial_interaction_modeling",
        "role": "primary_or_proxy_executable",
        "input_level": "spot|cell",
        "output_contract": "spatial interaction model outputs and coefficients",
        "output_location": "csv/spatial_interactions.csv",
        "artifacts": "csv|figure",
        "runtime": "long",
        "memory": "medium",
    },
    "enrichment_analysis": {
        "group": "spatial_biology",
        "subgroup": "pathway_enrichment",
        "task": "pathway_enrichment",
        "role": "primary_executable",
        "input_level": "spot|cell",
        "output_contract": "enrichment table with term, score, adjusted p-value, gene set source",
        "output_location": "csv/pathway_enrichment.csv",
        "artifacts": "csv|figure",
        "runtime": "medium",
        "memory": "low",
    },
    "gene_network": {
        "group": "spatial_biology",
        "subgroup": "gene_network",
        "task": "gene_network_inference",
        "role": "primary_executable",
        "input_level": "cell|spot",
        "output_contract": "network edge table with regulator/target/score",
        "output_location": "csv/gene_network.csv",
        "artifacts": "csv|figure",
        "runtime": "long",
        "memory": "high",
    },
    "regulatory_analysis": {
        "group": "spatial_biology",
        "subgroup": "regulatory_analysis",
        "task": "regulatory_activity_analysis",
        "role": "primary_executable",
        "input_level": "cell|spot",
        "output_contract": "regulatory activity table with regulator, target set, score",
        "output_location": "csv/regulatory_activity.csv",
        "artifacts": "csv|figure",
        "runtime": "long",
        "memory": "high",
    },
    "knowledge_database": {
        "group": "spatial_biology",
        "subgroup": "knowledge_database",
        "task": "knowledge_lookup",
        "role": "supporting",
        "input_level": "external_knowledge",
        "output_contract": "knowledge lookup table with source/provenance",
        "output_location": "csv/knowledge_lookup.csv",
        "artifacts": "csv|json",
        "runtime": "short",
        "memory": "low",
    },
    "batch_correction": {
        "group": "multi_sample_temporal_genomic",
        "subgroup": "batch_correction",
        "task": "batch_correction",
        "role": "primary_executable",
        "input_level": "multi_slice|spot|cell",
        "output_contract": "batch-corrected embedding or identity/no-op report when no batch exists",
        "output_location": "adata.obsm['<tool>_embedding']; csv/batch_integration_summary.csv",
        "artifacts": "h5ad|csv|figure",
        "runtime": "medium",
        "memory": "medium",
    },
    "trajectory_analysis": {
        "group": "multi_sample_temporal_genomic",
        "subgroup": "trajectory_analysis",
        "task": "trajectory_analysis",
        "role": "primary_executable",
        "input_level": "cell|spot|multi_slice",
        "output_contract": "pseudotime/trajectory labels with assumptions",
        "output_location": "adata.obs['<tool>_pseudotime']; csv/trajectory.csv",
        "artifacts": "h5ad|csv|figure",
        "runtime": "long",
        "memory": "medium",
    },
    "cnv_analysis": {
        "group": "multi_sample_temporal_genomic",
        "subgroup": "cnv_analysis",
        "task": "cnv_analysis",
        "role": "primary_executable",
        "input_level": "cell|spot",
        "output_contract": "CNV segment or cell-level CNV state table",
        "output_location": "csv/cnv_calls.csv; adata.obs/uns",
        "artifacts": "csv|h5ad|figure",
        "runtime": "long",
        "memory": "high",
    },
    "wsi_analysis": {
        "group": "image_and_foundation_models",
        "subgroup": "wsi_analysis",
        "task": "image_feature_extraction",
        "role": "primary_or_supporting",
        "input_level": "image",
        "output_contract": "image features, morphology summary, or tile-level predictions with provenance",
        "output_location": "csv/image_features.csv; figures/",
        "artifacts": "csv|png|embedding",
        "runtime": "long",
        "memory": "high",
    },
    "deep_learning": {
        "group": "image_and_foundation_models",
        "subgroup": "deep_learning",
        "task": "specialized_deep_learning_analysis",
        "role": "primary_or_specialized",
        "input_level": "spot|cell|image|molecule",
        "output_contract": "model-specific output with provenance and input contract",
        "output_location": "adata.obs/obsm/uns or csv/",
        "artifacts": "h5ad|csv|figure|model_output",
        "runtime": "long",
        "memory": "high",
    },
    "rest_api": {
        "group": "external_knowledge_and_literature",
        "subgroup": "rest_api",
        "task": "external_knowledge_lookup",
        "role": "supporting",
        "input_level": "external_knowledge",
        "output_contract": "API response summary with source URL and timestamp",
        "output_location": "json/api_<tool>.json; csv/api_summary.csv",
        "artifacts": "json|csv",
        "runtime": "short",
        "memory": "low",
    },
    "literature_search": {
        "group": "external_knowledge_and_literature",
        "subgroup": "literature_search",
        "task": "literature_search",
        "role": "supporting",
        "input_level": "external_knowledge",
        "output_contract": "literature evidence table with citation/provenance",
        "output_location": "csv/literature_evidence.csv",
        "artifacts": "csv|json",
        "runtime": "short",
        "memory": "low",
    },
}


REFERENCE_DECONV = {"cell2location", "rctd", "tangram", "card", "cytospace"}
MOLECULE_SEGMENTERS = {"baysor", "proseg"}
IMAGE_SEGMENTERS = {"cellpose", "instanseg", "mesmer", "stardist"}
VELOCITY_TOOLS = {"scvelo"}
PRIOR_NETWORK_TOOLS = {
    "decoupler", "pyscenic", "scenicplus", "celloracle", "deeplinc", "dictys",
}
GENOMIC_POSITION_TOOLS = {"infercnvpy", "numbat"}
GPU_HEAVY_HINTS = {
    "graphst", "stagate", "deepst", "ccst", "const", "sedr", "spaceflow",
    "novae", "nicheformer", "cellcharter", "scvi_tools", "cell2location",
    "cellpose", "stardist", "mesmer", "fm_conch_v1_5", "fm_h_optimus_0",
    "fm_hibou_l", "fm_loki", "fm_plip", "fm_titan", "fm_uni2h", "fm_virchow2",
}


def yn(value: bool) -> str:
    return "true" if value else "false"


def joined(value: Any) -> str:
    if value is None:
        return "unknown"
    if isinstance(value, (list, tuple, set)):
        return "|".join(str(v) for v in value) if value else "unknown"
    return str(value)


def platforms(tool: dict[str, Any]) -> str:
    fm = tool.get("data_feature_match") or {}
    vals = fm.get("platform_compatibility")
    return joined(vals if vals else "any_or_unknown")


def species(tool: dict[str, Any]) -> str:
    fm = tool.get("data_feature_match") or {}
    vals = fm.get("supports_species")
    return joined(vals if vals else "any_or_unknown")


def env_route(tool: dict[str, Any]) -> str:
    if tool.get("runner"):
        return str(tool.get("runner"))
    if tool.get("conda_env"):
        return f"conda:{tool['conda_env']}"
    install = tool.get("install") or {}
    method = install.get("method")
    layer = install.get("layer")
    if method and layer is not None:
        return f"{method}:layer{layer}"
    if method:
        return str(method)
    return "unknown"


def infer_requirements(tool: dict[str, Any], meta: dict[str, Any]) -> dict[str, bool]:
    tid = str(tool["id"]).lower()
    cat = tool.get("category", "")

    needs_spatial = cat in {
        "spatial_domain_detection", "svg_detection", "spatial_statistics",
        "spatial_alignment", "cell_communication", "spatial_interaction",
    }
    needs_expr = cat not in {"rest_api", "literature_search", "knowledge_database"}
    needs_image = cat in {"wsi_analysis"} or tid in IMAGE_SEGMENTERS
    needs_he = cat == "wsi_analysis"
    needs_ref = tid in REFERENCE_DECONV or cat == "cell_type_annotation"
    needs_cell_types = cat in {"cell_communication", "spatial_interaction"}
    needs_batch = cat == "batch_correction"
    needs_multi = cat == "spatial_alignment"
    needs_molecule = tid in MOLECULE_SEGMENTERS
    needs_cancer = cat == "cnv_analysis"
    needs_velocity = tid in VELOCITY_TOOLS
    needs_prior_network = tid in PRIOR_NETWORK_TOOLS
    needs_genomic_positions = tid in GENOMIC_POSITION_TOOLS
    needs_histology_tiles = cat == "wsi_analysis"

    if tid == "spagcn":
        needs_image = True
        needs_he = True
    if tid == "infercnvpy":
        needs_cell_types = True

    # data_feature_match hard requirements override or augment conservative defaults.
    hard = (tool.get("data_feature_match") or {}).get("hard_requirements", {})
    if hard.get("requires_he_image"):
        needs_he = True
        needs_image = True
    if hard.get("requires_reference_scrna"):
        needs_ref = True
    if hard.get("requires_spatial_coordinates"):
        needs_spatial = True

    return {
        "requires_spatial_coordinates": needs_spatial,
        "requires_expression_matrix": needs_expr,
        "requires_image": needs_image,
        "requires_he_image": needs_he,
        "requires_reference_scrna": needs_ref,
        "requires_cell_type_labels": needs_cell_types,
        "requires_ground_truth": False,
        "requires_batch_labels": needs_batch,
        "requires_multi_slice": needs_multi,
        "requires_molecule_coordinates": needs_molecule,
        "requires_cancer_context": needs_cancer,
        "requires_velocity_layers": needs_velocity,
        "requires_prior_network": needs_prior_network,
        "requires_genomic_positions": needs_genomic_positions,
        "requires_histology_tiles": needs_histology_tiles,
    }


def infer_support(tool: dict[str, Any], meta: dict[str, Any], req: dict[str, bool]) -> dict[str, bool]:
    cat = tool.get("category", "")
    input_level = str(meta["input_level"])
    if input_level == "external_knowledge":
        return {
            "supports_spot_level": False,
            "supports_cell_level": False,
            "supports_molecule_level": False,
            "supports_image_level": False,
        }
    return {
        "supports_spot_level": "spot" in input_level,
        "supports_cell_level": "cell" in input_level,
        "supports_molecule_level": "molecule" in input_level,
        "supports_image_level": "image" in input_level or req["requires_image"],
    }


def risk(tool: dict[str, Any], meta: dict[str, Any], req: dict[str, bool]) -> tuple[str, bool, str]:
    tid = str(tool["id"]).lower()
    cat = tool.get("category", "")
    reasons: list[str] = []
    manual = False

    if cat in {"rest_api", "literature_search", "knowledge_database"}:
        return "low", False, "supporting evidence tool"
    availability_only = False
    if tool.get("availability_status") not in {"verified_linux", "verified"}:
        reasons.append("availability_status_not_verified_linux")
        availability_only = True
    if req["requires_reference_scrna"]:
        reasons.append("requires_reference_or_model")
    if req["requires_image"] or req["requires_molecule_coordinates"]:
        reasons.append("input_modality_sensitive")
    if tid in GPU_HEAVY_HINTS or tool.get("gpu_required"):
        reasons.append("gpu_or_deep_learning_sensitive")
    if cat in {"deep_learning", "wsi_analysis", "gene_network", "regulatory_analysis", "trajectory_analysis", "cnv_analysis"}:
        reasons.append("specialized_assumptions")
        manual = True

    if availability_only and len(reasons) == 1:
        manual = False

    if len(reasons) >= 2:
        return "high", manual, ";".join(reasons)
    if reasons:
        return "medium", manual, ";".join(reasons)
    return "low", manual, "conservative default"


def build_row(tool: dict[str, Any]) -> dict[str, str]:
    cat = tool.get("category", "unknown")
    meta = CATEGORY_META.get(cat, {
        "group": "unknown",
        "subgroup": cat,
        "task": cat,
        "role": "unknown",
        "input_level": "unknown",
        "output_contract": "needs manual output contract",
        "output_location": "unknown",
        "artifacts": "unknown",
        "runtime": "unknown",
        "memory": "unknown",
    })
    req = infer_requirements(tool, meta)
    support = infer_support(tool, meta, req)
    failure_risk, needs_manual, notes = risk(tool, meta, req)
    tid = str(tool["id"]).lower()
    gpu_required = bool(tool.get("gpu_required")) or tid in GPU_HEAVY_HINTS

    secondary = []
    if cat == "spatial_domain_detection":
        secondary = ["visualization", "downstream_grouping"]
    elif cat == "rest_api":
        secondary = ["report_evidence", "annotation_support"]
    elif cat == "wsi_analysis":
        secondary = ["morphology_evidence", "prediction_rendering_support"]
    elif cat == "visualization":
        secondary = ["prediction_rendering_support"]

    return {
        "tool_id": tool.get("id", ""),
        "tool_name": tool.get("name", ""),
        "registry_category": cat,
        "functional_group": meta["group"],
        "functional_subgroup": meta["subgroup"],
        "primary_task": meta["task"],
        "secondary_tasks": joined(secondary),
        "selection_role": meta["role"],
        "input_level": meta["input_level"],
        **{k: yn(v) for k, v in req.items()},
        **{k: yn(v) for k, v in support.items()},
        "supports_platforms": platforms(tool),
        "supports_species": species(tool),
        "output_contract": meta["output_contract"],
        "output_location": meta["output_location"],
        "expected_artifacts": meta["artifacts"],
        "runtime_class": meta["runtime"],
        "memory_class": "very_high" if cat == "wsi_analysis" else meta["memory"],
        "gpu_required": yn(gpu_required),
        "environment_route": env_route(tool),
        "availability_status": str(tool.get("availability_status", "unknown")),
        "benchmark_prior": joined((tool.get("data_feature_match") or {}).get("ground_truth_benchmark")),
        "project_prior": "see validation_audits and representative_execution_table",
        "failure_risk": failure_risk,
        "supporting_tool": yn(meta["role"] in {"supporting", "infrastructure"}),
        "needs_manual_review": yn(needs_manual or cat not in CATEGORY_META),
        "notes": notes,
    }


def write_csv(rows: list[dict[str, str]], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_audit(rows: list[dict[str, str]], tools: list[dict[str, Any]], audit_path: Path) -> None:
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    cat_counts = Counter(r["registry_category"] for r in rows)
    group_counts = Counter(r["functional_group"] for r in rows)
    risk_counts = Counter(r["failure_risk"] for r in rows)
    role_counts = Counter(r["selection_role"] for r in rows)
    manual_count = sum(r["needs_manual_review"] == "true" for r in rows)
    supporting_flag_count = sum(r["supporting_tool"] == "true" for r in rows)
    output_blank = [r["tool_id"] for r in rows if not r["output_contract"] or r["output_contract"] == "needs manual output contract"]
    duplicate_ids = [
        tid for tid, n in Counter(r["tool_id"] for r in rows).items() if n > 1
    ]
    data_feature_count = sum(1 for t in tools if t.get("data_feature_match"))

    lines = [
        "# Tool Capability Matrix Audit",
        "",
        f"Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Summary",
        "",
        f"- Source registry tools: `{len(tools)}`",
        f"- Matrix rows: `{len(rows)}`",
        f"- Unique tool IDs: `{len(set(r['tool_id'] for r in rows))}`",
        f"- Duplicate tool IDs: `{len(duplicate_ids)}`",
        f"- Tools with `data_feature_match`: `{data_feature_count}`",
        f"- Rows requiring manual review: `{manual_count}`",
        f"- Rows marked `supporting_tool=true`: `{supporting_flag_count}`",
        f"- Rows missing output contract: `{len(output_blank)}`",
        "",
        "## Registry Categories",
        "",
        "| category | count |",
        "|---|---:|",
    ]
    for cat, n in sorted(cat_counts.items()):
        lines.append(f"| {cat} | {n} |")
    lines.extend(["", "## Functional Groups", "", "| group | count |", "|---|---:|"])
    for group, n in sorted(group_counts.items()):
        lines.append(f"| {group} | {n} |")
    lines.extend(["", "## Selection Roles", "", "| role | count |", "|---|---:|"])
    for role, n in sorted(role_counts.items()):
        lines.append(f"| {role} | {n} |")
    lines.extend(["", "## Failure Risk", "", "| risk | count |", "|---|---:|"])
    for risk_name, n in sorted(risk_counts.items()):
        lines.append(f"| {risk_name} | {n} |")
    lines.extend([
        "",
        "## Quality Gates",
        "",
        "| gate | status | detail |",
        "|---|---|---|",
        f"| row_count_matches_registry | {'PASS' if len(rows) == len(tools) else 'FAIL'} | rows={len(rows)}, tools={len(tools)} |",
        f"| unique_tool_ids | {'PASS' if not duplicate_ids else 'FAIL'} | duplicates={', '.join(duplicate_ids) if duplicate_ids else 'none'} |",
        f"| output_contract_coverage | {'PASS' if not output_blank else 'FAIL'} | missing={', '.join(output_blank[:20]) if output_blank else 'none'} |",
        f"| category_coverage | {'PASS' if len(cat_counts) == len(set(t.get('category') for t in tools)) else 'FAIL'} | categories={len(cat_counts)} |",
        "",
        "## Interpretation",
        "",
        "This matrix is a conservative first-pass capability map. It is safe for planning and review, but it is not yet a runtime hard-filter source. Runtime integration should wait until high-risk and manual-review rows have been reviewed against tool documentation and representative trials.",
        "",
        f"The registry description now matches the actual {len(tools)}-tool count. Keep this metadata guarded by schema tests so future registry growth does not leave stale counts in `tools.json`.",
        "",
    ])
    audit_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tools-json", type=Path, default=DEFAULT_TOOLS_JSON)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args()

    data = json.loads(args.tools_json.read_text(encoding="utf-8"))
    tools = data.get("tools", [])
    rows = [build_row(tool) for tool in tools]
    write_csv(rows, args.out)
    write_audit(rows, tools, args.audit)
    print(f"wrote {len(rows)} rows to {args.out}")
    print(f"wrote audit to {args.audit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
