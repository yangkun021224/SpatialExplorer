"""Dataset intake contract for Core8 function planning.

This module is deterministic. It converts a DataProfile plus optional external
resource paths into function readiness, blocked reasons, and an execution order.
It does not call LLMs and does not execute tools.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agents.planner_agent import AnalysisStep
from spatial_explorer.data_scout.data_profile import DataProfile


CORE8_FUNCTIONS = [
    "quality_control",
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "deconvolution",
    "pathway_enrichment",
    "cell_communication",
    "gene_regulatory_network",
]


@dataclass(frozen=True)
class DatasetIntakeResources:
    reference_h5ad: Path | None = None
    cci_expression_csv: Path | None = None
    pathway_gmt: Path | None = None
    tf_list: Path | None = None
    he_image: Path | None = None


@dataclass(frozen=True)
class FunctionReadiness:
    status: str
    route: str
    reason: str = ""
    selected_tools: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DatasetIntakeContract:
    schema_version: str
    dataset_name: str | None
    platform_guess: str
    capabilities: dict[str, bool]
    functions: dict[str, FunctionReadiness]
    recommended_order: list[str]
    blocked_functions: list[str]
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["functions"] = {
            key: value.to_dict() for key, value in self.functions.items()
        }
        return payload


def _exists(path: Path | None) -> bool:
    return bool(path and Path(path).exists())


def _profile_has_spatial(profile: DataProfile | dict[str, Any]) -> bool:
    if isinstance(profile, DataProfile):
        return bool(profile.spatial_bbox_width > 0 and profile.spatial_bbox_height > 0)
    return bool(
        float(profile.get("spatial_bbox_width", 0) or 0) > 0
        and float(profile.get("spatial_bbox_height", 0) or 0) > 0
    )


def _get(profile: DataProfile | dict[str, Any], key: str, default: Any = None) -> Any:
    if isinstance(profile, DataProfile):
        return getattr(profile, key, default)
    return profile.get(key, default)


def build_dataset_intake_contract(
    profile: DataProfile | dict[str, Any],
    resources: DatasetIntakeResources | None = None,
) -> DatasetIntakeContract:
    resources = resources or DatasetIntakeResources()
    has_spatial = _profile_has_spatial(profile)
    has_reference = bool(_get(profile, "has_reference_scrna", False)) or _exists(resources.reference_h5ad)
    has_cci_csv = _exists(resources.cci_expression_csv)
    has_gmt = _exists(resources.pathway_gmt)
    has_tf_list = _exists(resources.tf_list)
    has_he = bool(_get(profile, "has_he_image", False)) or _exists(resources.he_image)
    n_obs = int(_get(profile, "n_obs", 0) or 0)
    n_vars = int(_get(profile, "n_vars", 0) or 0)

    capabilities = {
        "expression_matrix": n_obs > 0 and n_vars > 0,
        "spatial_coordinates": has_spatial,
        "he_image": has_he,
        "reference_h5ad": has_reference,
        "cci_expression_csv": has_cci_csv,
        "pathway_gmt": has_gmt,
        "tf_list": has_tf_list,
        "enough_cells_for_grn": n_obs >= 50 and n_vars >= 50,
    }

    functions: dict[str, FunctionReadiness] = {}
    functions["quality_control"] = FunctionReadiness(
        status="ready",
        route="scanpy_qc_plus_optional_scrublet",
        selected_tools=["scanpy", "scrublet"],
    )

    if has_spatial:
        functions["spatial_domain_detection"] = FunctionReadiness(
            status="ready",
            route="sdd_tool_selection_contract",
            selected_tools=["graphst", "banksy", "stagate", "spagcn"],
            depends_on=["quality_control"],
        )
        functions["spatial_variable_genes"] = FunctionReadiness(
            status="ready",
            route="svg_adapter_bridge",
            selected_tools=["sparkx", "moran_i", "spanve", "nnsvg"],
            depends_on=["quality_control"],
        )
    else:
        functions["spatial_domain_detection"] = FunctionReadiness(
            status="blocked",
            route="none",
            reason="spatial coordinates are required for spatial domain detection",
            depends_on=["quality_control"],
        )
        functions["spatial_variable_genes"] = FunctionReadiness(
            status="blocked",
            route="none",
            reason="spatial coordinates are required for SVG detection",
            depends_on=["quality_control"],
        )

    if has_reference:
        functions["cell_type_annotation"] = FunctionReadiness(
            status="ready",
            route="cell_type_reference_adapter",
            selected_tools=["rctd", "singler", "celltypist", "scanvi", "tangram"],
            depends_on=["quality_control"],
        )
        functions["deconvolution"] = FunctionReadiness(
            status="ready",
            route="tangram_adapter",
            selected_tools=["tangram", "rctd", "card", "cell2location"],
            depends_on=["quality_control"],
        )
    else:
        reason = "trusted single-cell reference h5ad is required"
        functions["cell_type_annotation"] = FunctionReadiness(
            status="blocked",
            route="celltype_proxy_only",
            reason=reason,
            selected_tools=["celltype_proxy_labels"],
            depends_on=["quality_control"],
        )
        functions["deconvolution"] = FunctionReadiness(
            status="blocked",
            route="no_reference_fallback",
            reason=reason,
            depends_on=["quality_control"],
        )

    pathway_deps = ["spatial_variable_genes"] if has_spatial else ["quality_control"]
    functions["pathway_enrichment"] = FunctionReadiness(
        status="ready" if (has_spatial or has_gmt) else "proxy",
        route="gseapy_from_svg_or_markers" if (has_spatial or has_gmt) else "marker_fallback",
        reason="" if (has_spatial or has_gmt) else "no SVG ranking or gene-set resource detected",
        selected_tools=["gseapy", "fgsea", "clusterprofiler", "decoupler"],
        depends_on=pathway_deps,
    )

    if has_cci_csv:
        functions["cell_communication"] = FunctionReadiness(
            status="ready",
            route="lr_coexpression_adapter",
            selected_tools=["commot_lr_coexpression", "cellchat", "cellphonedb", "spatialdm"],
            depends_on=["quality_control"],
        )
    elif has_spatial:
        functions["cell_communication"] = FunctionReadiness(
            status="proxy",
            route="spatial_contact_proxy",
            reason="trusted LR expression CSV is missing; using inter-domain spatial contacts only",
            selected_tools=["spatial_contact_proxy"],
            depends_on=["spatial_domain_detection"],
        )
    else:
        functions["cell_communication"] = FunctionReadiness(
            status="blocked",
            route="none",
            reason="requires LR expression CSV or spatial coordinates for proxy contact analysis",
            depends_on=["quality_control"],
        )

    if has_tf_list and capabilities["enough_cells_for_grn"]:
        functions["gene_regulatory_network"] = FunctionReadiness(
            status="ready",
            route="arboreto_grnboost2_adapter",
            selected_tools=["arboreto_grnboost2", "pyscenic", "dictys"],
            depends_on=["quality_control"],
        )
    else:
        missing = []
        if not has_tf_list:
            missing.append("TF list")
        if not capabilities["enough_cells_for_grn"]:
            missing.append("sufficient cells/genes")
        functions["gene_regulatory_network"] = FunctionReadiness(
            status="blocked",
            route="none",
            reason=", ".join(missing) + " required for GRN inference",
            selected_tools=["arboreto_grnboost2"],
            depends_on=["quality_control"],
        )

    recommended_order = [
        function
        for function in CORE8_FUNCTIONS
        if functions[function].status in {"ready", "proxy"}
    ]
    blocked_functions = [
        function for function in CORE8_FUNCTIONS if functions[function].status == "blocked"
    ]
    warnings = []
    if any(functions[f].status == "proxy" for f in functions):
        warnings.append("proxy functions are transparent fallbacks, not formal benchmark evidence")

    return DatasetIntakeContract(
        schema_version="dataset_intake_contract.v1",
        dataset_name=_get(profile, "dataset_name", None),
        platform_guess=str(_get(profile, "platform_guess", "unknown") or "unknown"),
        capabilities=capabilities,
        functions=functions,
        recommended_order=recommended_order,
        blocked_functions=blocked_functions,
        warnings=warnings,
    )


def build_core8_plan_steps(contract: DatasetIntakeContract) -> list[AnalysisStep]:
    names = {
        "quality_control": ("Quality Control", "Run QC and prepare count/normalized layers."),
        "spatial_domain_detection": ("Spatial Domain Detection", "Detect spatial domains."),
        "spatial_variable_genes": ("Spatially Variable Genes", "Rank spatially variable genes."),
        "cell_type_annotation": ("Cell Type Annotation", "Annotate cell types using trusted reference evidence."),
        "deconvolution": ("Deconvolution", "Estimate cell-type composition from a trusted reference."),
        "pathway_enrichment": ("Pathway Enrichment", "Run pathway enrichment from SVG or marker ranking."),
        "cell_communication": ("Cell Communication", "Analyze ligand-receptor or spatial-contact communication evidence."),
        "gene_regulatory_network": ("Gene Regulatory Network", "Infer regulatory edges as interpretation evidence."),
    }
    steps: list[AnalysisStep] = []
    for category in contract.recommended_order:
        readiness = contract.functions[category]
        title, goal = names[category]
        steps.append(
            AnalysisStep(
                scale_name=category,
                scale_goal=goal,
                skill_name=title,
                skill_category=category,
                selected_tools=list(readiness.selected_tools),
                prompt_context=f"dataset_intake_route={readiness.route}; status={readiness.status}",
                depends_on=",".join(readiness.depends_on),
                predefined=True,
            )
        )
    return steps
