"""No-execution Core8 pipeline blueprint for general Agent planning."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.selection_policy import (
    OUTPUT_CONTRACT_BY_FUNCTION,
    select_candidate_tools,
)
from spatial_explorer.agent_runtime.taxonomy import CORE8_FUNCTIONS
from spatial_explorer.agents.planner_agent import AnalysisStep
from spatial_explorer.data_scout.data_profile import DataProfile


CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION = "agent_runtime_core8_pipeline_blueprint.v1"

CORE8_DAG_ORDER = list(CORE8_FUNCTIONS)

CORE8_DEPENDENCIES = {
    "quality_control": [],
    "spatial_domain_detection": ["quality_control"],
    "spatial_variable_genes": ["quality_control"],
    "cell_type_annotation": ["quality_control"],
    "deconvolution": ["quality_control", "cell_type_annotation"],
    "pathway_enrichment": ["spatial_variable_genes"],
    "cell_communication": [
        "quality_control",
        "spatial_domain_detection",
        "cell_type_annotation",
    ],
    "gene_regulatory_network": ["quality_control"],
}

CORE8_STEP_LABELS = {
    "quality_control": (
        "Quality Control",
        "Validate and normalize the input matrix, compute QC metrics, and prepare clean AnnData layers.",
    ),
    "spatial_domain_detection": (
        "Spatial Domain Detection",
        "Detect spatial domains from expression and spatial coordinates.",
    ),
    "spatial_variable_genes": (
        "Spatially Variable Genes",
        "Rank genes by spatial variability for downstream interpretation.",
    ),
    "cell_type_annotation": (
        "Cell Type Annotation",
        "Assign cell-type labels using reference or marker evidence.",
    ),
    "deconvolution": (
        "Deconvolution",
        "Estimate spot-level cell-type composition from reference evidence.",
    ),
    "pathway_enrichment": (
        "Pathway Enrichment",
        "Run gene-set enrichment from SVG, marker, or differential ranking evidence.",
    ),
    "cell_communication": (
        "Cell Communication",
        "Analyze ligand-receptor or spatial-contact communication evidence.",
    ),
    "gene_regulatory_network": (
        "Gene Regulatory Network",
        "Infer regulatory edges or modules from expression and optional chromatin resources.",
    ),
}


@dataclass(frozen=True)
class Core8PipelineResources:
    reference_h5ad: Path | None = None
    ligand_receptor_resource: Path | None = None
    pathway_gmt: Path | None = None
    tf_list: Path | None = None
    atac_fragments: Path | None = None
    peak_matrix: Path | None = None
    cis_target_resource: Path | None = None
    he_image: Path | None = None


@dataclass(frozen=True)
class Core8SelectedTool:
    tool_id: str
    runtime_tool_id: str
    rank: int
    selector_score: float
    selection_reason: str
    expected_output_contract: str
    selection_source: str
    selection_basis: str = ""
    capability_audit: dict[str, Any] = field(default_factory=dict)
    risks: list[str] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False

    def __post_init__(self) -> None:
        if self.executes_tools or self.would_execute:
            raise ValueError("Core8SelectedTool must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Core8FunctionBlueprint:
    function: str
    status: str
    route: str
    depends_on: list[str]
    input_requirements: dict[str, str]
    selected_tools: list[Core8SelectedTool] = field(default_factory=list)
    blocked_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False

    def __post_init__(self) -> None:
        if self.status not in {"ready", "proxy", "blocked"}:
            raise ValueError("Core8FunctionBlueprint.status is invalid")
        if self.executes_tools or self.would_execute:
            raise ValueError("Core8FunctionBlueprint must remain non-executable")

    def to_dict(self) -> dict[str, Any]:
        return {
            "function": self.function,
            "status": self.status,
            "route": self.route,
            "depends_on": list(self.depends_on),
            "input_requirements": dict(self.input_requirements),
            "selected_tools": [tool.to_dict() for tool in self.selected_tools],
            "blocked_reasons": list(self.blocked_reasons),
            "warnings": list(self.warnings),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
        }


@dataclass(frozen=True)
class Core8PipelineBlueprint:
    dataset_name: str
    platform_guess: str
    capabilities: dict[str, bool]
    functions: dict[str, Core8FunctionBlueprint]
    top_n: int = 4
    warnings: list[str] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False

    def __post_init__(self) -> None:
        if self.executes_tools or self.would_execute:
            raise ValueError("Core8PipelineBlueprint must remain non-executable")

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for function in self.functions.values():
            counts[function.status] = counts.get(function.status, 0) + 1
        return dict(sorted(counts.items()))

    def recommended_order(self) -> list[str]:
        return [
            function
            for function in CORE8_DAG_ORDER
            if self.functions[function].status in {"ready", "proxy"}
        ]

    def blocked_functions(self) -> list[str]:
        return [
            function
            for function in CORE8_DAG_ORDER
            if self.functions[function].status == "blocked"
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION,
            "dataset_name": self.dataset_name,
            "platform_guess": self.platform_guess,
            "function_count": len(self.functions),
            "top_n": self.top_n,
            "capabilities": dict(self.capabilities),
            "status_counts": self.status_counts(),
            "recommended_order": self.recommended_order(),
            "blocked_functions": self.blocked_functions(),
            "warnings": list(self.warnings),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "functions": {
                function: self.functions[function].to_dict()
                for function in CORE8_DAG_ORDER
            },
        }


def _exists(path: Path | None) -> bool:
    return bool(path and Path(path).exists())


def _profile_get(profile: DataProfile | dict[str, Any], key: str, default: Any = None) -> Any:
    if isinstance(profile, DataProfile):
        return getattr(profile, key, default)
    return profile.get(key, default)


def _has_spatial_coordinates(profile: DataProfile | dict[str, Any]) -> bool:
    return (
        float(_profile_get(profile, "spatial_bbox_width", 0) or 0) > 0
        and float(_profile_get(profile, "spatial_bbox_height", 0) or 0) > 0
    )


def _requirement(satisfied: bool, *, optional: bool = False) -> str:
    if satisfied:
        return "satisfied"
    return "optional_missing" if optional else "missing"


def _capabilities(
    profile: DataProfile | dict[str, Any],
    resources: Core8PipelineResources,
) -> dict[str, bool]:
    n_obs = int(_profile_get(profile, "n_obs", 0) or 0)
    n_vars = int(_profile_get(profile, "n_vars", 0) or 0)
    has_reference = bool(_profile_get(profile, "has_reference_scrna", False)) or _exists(
        resources.reference_h5ad
    )
    return {
        "expression_matrix": n_obs > 0 and n_vars > 0,
        "spatial_coordinates": _has_spatial_coordinates(profile),
        "he_image": bool(_profile_get(profile, "has_he_image", False))
        or _exists(resources.he_image),
        "reference_h5ad": has_reference,
        "ligand_receptor_resource": _exists(resources.ligand_receptor_resource),
        "pathway_gmt": _exists(resources.pathway_gmt),
        "tf_list": _exists(resources.tf_list),
        "atac_fragments": _exists(resources.atac_fragments),
        "peak_matrix": _exists(resources.peak_matrix),
        "cis_target_resource": _exists(resources.cis_target_resource),
        "enough_cells_for_grn": n_obs >= 50 and n_vars >= 50,
    }


def _candidate_tools_from_selection_policy(
    function: str,
    *,
    profile: DataProfile | dict[str, Any],
    top_n: int,
) -> list[Core8SelectedTool]:
    item = {
        "leaderboard_id": f"core8_pipeline::{function}",
        "function": function,
        "paper_or_source": "core8_general_agent_pipeline",
        "target_filter": {
            "dataset_scope": str(_profile_get(profile, "dataset_name", "") or ""),
            "platform": str(_profile_get(profile, "platform_guess", "") or ""),
        },
        "target_summary": {"metrics": _default_metric_hints(function)},
        "paper_best": [
            {"metric": metric}
            for metric in _default_metric_hints(function)
        ],
        "local_data_or_evidence": [],
        "agent_status": "core8_general_planning",
    }
    return [
        Core8SelectedTool(
            tool_id=candidate.tool_id,
            runtime_tool_id=candidate.runtime_tool_id,
            rank=candidate.rank,
            selector_score=candidate.selector_score,
            selection_reason="; ".join(candidate.selector_rationale),
            expected_output_contract=candidate.expected_output_contract,
            selection_source=candidate.selection_source,
            selection_basis=candidate.selection_basis,
            capability_audit=dict(candidate.capability_audit),
            risks=list(candidate.risks),
        )
        for candidate in select_candidate_tools(
            item,
            fresh_execution_status="planned",
            top_n=top_n,
        )
    ]


def _default_metric_hints(function: str) -> list[str]:
    return {
        "quality_control": ["doublet_rate", "ambient_contamination"],
        "spatial_domain_detection": ["ARI", "NMI", "PAS"],
        "spatial_variable_genes": ["Kendall", "auPRC"],
        "cell_type_annotation": ["Accuracy"],
        "deconvolution": ["JSD", "RMSE"],
        "cell_communication": ["F1", "Precision", "Recall"],
        "pathway_enrichment": ["known_pathway_recovery"],
        "gene_regulatory_network": ["edge_recovery", "motif_support"],
    }.get(function, [])


def _selected_tools(
    function: str,
    *,
    status: str,
    profile: DataProfile | dict[str, Any],
    top_n: int,
) -> list[Core8SelectedTool]:
    if status == "blocked":
        return []
    return _candidate_tools_from_selection_policy(
        function,
        profile=profile,
        top_n=top_n,
    )


def _function_blueprints(
    profile: DataProfile | dict[str, Any],
    resources: Core8PipelineResources,
    *,
    top_n: int,
) -> dict[str, Core8FunctionBlueprint]:
    caps = _capabilities(profile, resources)
    functions: dict[str, Core8FunctionBlueprint] = {}

    def add(
        function: str,
        *,
        status: str,
        route: str,
        input_requirements: dict[str, str],
        blocked_reasons: list[str] | None = None,
        warnings: list[str] | None = None,
    ) -> None:
        functions[function] = Core8FunctionBlueprint(
            function=function,
            status=status,
            route=route,
            depends_on=list(CORE8_DEPENDENCIES[function]),
            input_requirements=input_requirements,
            selected_tools=_selected_tools(
                function,
                status=status,
                profile=profile,
                top_n=top_n,
            ),
            blocked_reasons=list(blocked_reasons or []),
            warnings=list(warnings or []),
        )

    add(
        "quality_control",
        status="ready" if caps["expression_matrix"] else "blocked",
        route="scanpy_qc_plus_optional_doublet_detection",
        input_requirements={"expression_matrix": _requirement(caps["expression_matrix"])},
        blocked_reasons=[] if caps["expression_matrix"] else ["expression matrix is required"],
    )

    add(
        "spatial_domain_detection",
        status="ready"
        if caps["expression_matrix"] and caps["spatial_coordinates"]
        else "blocked",
        route="sdd_topn_agent_contract",
        input_requirements={
            "expression_matrix": _requirement(caps["expression_matrix"]),
            "spatial_coordinates": _requirement(caps["spatial_coordinates"]),
            "he_image": _requirement(caps["he_image"], optional=True),
        },
        blocked_reasons=[
            reason
            for reason, missing in [
                ("expression matrix is required", not caps["expression_matrix"]),
                ("spatial coordinates are required", not caps["spatial_coordinates"]),
            ]
            if missing
        ],
    )

    add(
        "spatial_variable_genes",
        status="ready"
        if caps["expression_matrix"] and caps["spatial_coordinates"]
        else "blocked",
        route="svg_topn_agent_contract",
        input_requirements={
            "expression_matrix": _requirement(caps["expression_matrix"]),
            "spatial_coordinates": _requirement(caps["spatial_coordinates"]),
        },
        blocked_reasons=[
            reason
            for reason, missing in [
                ("expression matrix is required", not caps["expression_matrix"]),
                ("spatial coordinates are required", not caps["spatial_coordinates"]),
            ]
            if missing
        ],
    )

    add(
        "cell_type_annotation",
        status="ready"
        if caps["expression_matrix"] and caps["reference_h5ad"]
        else "blocked",
        route="cell_type_reference_agent_contract",
        input_requirements={
            "expression_matrix": _requirement(caps["expression_matrix"]),
            "reference_h5ad": _requirement(caps["reference_h5ad"]),
        },
        blocked_reasons=[
            reason
            for reason, missing in [
                ("expression matrix is required", not caps["expression_matrix"]),
                ("trusted reference h5ad is required", not caps["reference_h5ad"]),
            ]
            if missing
        ],
    )

    add(
        "deconvolution",
        status="ready"
        if caps["expression_matrix"] and caps["reference_h5ad"]
        else "blocked",
        route="deconvolution_reference_agent_contract",
        input_requirements={
            "expression_matrix": _requirement(caps["expression_matrix"]),
            "spatial_coordinates": _requirement(caps["spatial_coordinates"], optional=True),
            "reference_h5ad": _requirement(caps["reference_h5ad"]),
        },
        blocked_reasons=[
            reason
            for reason, missing in [
                ("expression matrix is required", not caps["expression_matrix"]),
                ("trusted reference h5ad is required", not caps["reference_h5ad"]),
            ]
            if missing
        ],
    )

    pathway_ready = caps["expression_matrix"] and (
        caps["spatial_coordinates"] or caps["pathway_gmt"]
    )
    pathway_proxy = caps["expression_matrix"] and not pathway_ready
    add(
        "pathway_enrichment",
        status="ready" if pathway_ready else ("proxy" if pathway_proxy else "blocked"),
        route="pathway_from_svg_gene_ranking" if caps["spatial_coordinates"] else "pathway_marker_fallback",
        input_requirements={
            "gene_ranking": "satisfied" if caps["spatial_coordinates"] else "proxy_from_expression",
            "pathway_gmt": _requirement(caps["pathway_gmt"], optional=True),
        },
        warnings=["pathway proxy uses marker/ranking fallback, not paper benchmark evidence"]
        if pathway_proxy and caps["expression_matrix"]
        else [],
        blocked_reasons=[] if caps["expression_matrix"] else ["expression matrix is required"],
    )

    if not caps["expression_matrix"]:
        cci_status = "blocked"
        cci_route = "none"
        cci_blockers = ["expression matrix is required"]
        cci_warnings = []
    elif caps["ligand_receptor_resource"]:
        cci_status = "ready"
        cci_route = "cci_ligand_receptor_agent_contract"
        cci_blockers: list[str] = []
        cci_warnings: list[str] = []
    elif caps["spatial_coordinates"]:
        cci_status = "proxy"
        cci_route = "spatial_contact_proxy"
        cci_blockers = []
        cci_warnings = [
            "CCI proxy uses spatial contact fallback because LR resource is missing"
        ]
    else:
        cci_status = "blocked"
        cci_route = "none"
        cci_blockers = ["spatial coordinates or ligand-receptor resource are required"]
        cci_warnings = []
    add(
        "cell_communication",
        status=cci_status,
        route=cci_route,
        input_requirements={
            "expression_matrix": _requirement(caps["expression_matrix"]),
            "spatial_coordinates": _requirement(caps["spatial_coordinates"], optional=True),
            "ligand_receptor_resource": _requirement(
                caps["ligand_receptor_resource"],
                optional=cci_status == "proxy",
            ),
        },
        blocked_reasons=cci_blockers,
        warnings=cci_warnings,
    )

    grn_ready = caps["tf_list"] and caps["enough_cells_for_grn"]
    grn_missing: list[str] = []
    if not caps["expression_matrix"]:
        grn_missing.append("expression matrix is required")
    if not caps["tf_list"]:
        grn_missing.append("TF list is required")
    if not caps["enough_cells_for_grn"]:
        grn_missing.append("at least 50 cells and 50 genes are required")
    add(
        "gene_regulatory_network",
        status="ready" if grn_ready else "blocked",
        route="grn_expression_agent_contract",
        input_requirements={
            "expression_matrix": _requirement(caps["expression_matrix"]),
            "tf_list": _requirement(caps["tf_list"]),
            "enough_cells_for_grn": _requirement(caps["enough_cells_for_grn"]),
            "atac_fragments": _requirement(caps["atac_fragments"], optional=True),
            "peak_matrix": _requirement(caps["peak_matrix"], optional=True),
            "cis_target_resource": _requirement(caps["cis_target_resource"], optional=True),
        },
        blocked_reasons=grn_missing,
    )
    return functions


def build_core8_pipeline_blueprint(
    profile: DataProfile | dict[str, Any],
    resources: Core8PipelineResources | None = None,
    *,
    top_n: int = 4,
) -> Core8PipelineBlueprint:
    """Build a deterministic Core8 planning blueprint without executing tools."""

    resources = resources or Core8PipelineResources()
    functions = _function_blueprints(profile, resources, top_n=top_n)
    warnings: list[str] = []
    if any(function.status == "proxy" for function in functions.values()):
        warnings.append("proxy functions are transparent fallbacks, not benchmark claims")
    return Core8PipelineBlueprint(
        dataset_name=str(_profile_get(profile, "dataset_name", "") or ""),
        platform_guess=str(_profile_get(profile, "platform_guess", "unknown") or "unknown"),
        capabilities=_capabilities(profile, resources),
        functions=functions,
        top_n=top_n,
        warnings=warnings,
    )


def build_core8_pipeline_steps(
    blueprint: Core8PipelineBlueprint,
) -> list[AnalysisStep]:
    """Convert a no-execution Core8 blueprint into PlannerAgent steps."""

    steps: list[AnalysisStep] = []
    for function in blueprint.recommended_order():
        function_blueprint = blueprint.functions[function]
        title, goal = CORE8_STEP_LABELS[function]
        steps.append(
            AnalysisStep(
                scale_name=function,
                scale_goal=goal,
                skill_name=title,
                skill_category=function,
                selected_tools=[
                    tool.runtime_tool_id for tool in function_blueprint.selected_tools
                ],
                prompt_context=(
                    "core8_pipeline_preview_only=true; "
                    f"core8_pipeline_route={function_blueprint.route}; "
                    f"status={function_blueprint.status}; "
                    f"input_requirements={function_blueprint.input_requirements}; "
                    "tool_runtime_map="
                    + ",".join(
                        f"tool_id={tool.tool_id}->runtime_tool_id={tool.runtime_tool_id}"
                        for tool in function_blueprint.selected_tools
                    )
                ),
                depends_on=",".join(function_blueprint.depends_on),
                predefined=True,
            )
        )
    return steps
