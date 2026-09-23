from dataclasses import dataclass, field
from pathlib import Path

from spatial_explorer.agents.planner_agent import PlannerAgent
from spatial_explorer.tool_registry import ToolSelectionContract, ToolSelector


@dataclass
class _Skill:
    name: str
    category: str
    tools: list[str] = field(default_factory=list)


class _SkillManager:
    def __init__(self):
        self._skills = {
            "spatial_domain_detection": _Skill(
                name="Spatial Domain Detection",
                category="spatial_domain_detection",
                tools=["banksy", "graphst", "stagate"],
            ),
            "cell_type_annotation": _Skill(
                name="Cell Type Annotation",
                category="cell_type_annotation",
                tools=["singler", "celltypist"],
            ),
            "preprocessing": _Skill(
                name="Preprocessing",
                category="preprocessing",
                tools=["scanpy"],
            ),
            "pathway_enrichment": _Skill(
                name="Pathway Enrichment",
                category="pathway_enrichment",
                tools=["gseapy"],
            ),
            "cell_communication": _Skill(
                name="Cell Communication",
                category="cell_communication",
                tools=["commot"],
            ),
            "deconvolution": _Skill(
                name="Deconvolution",
                category="deconvolution",
                tools=["tangram", "card"],
            ),
            "gene_regulatory_network": _Skill(
                name="GRN",
                category="gene_regulatory_network",
                tools=["arboreto_grnboost2"],
            ),
        }

    def list_skills(self):
        return list(self._skills.values())

    def get_skill_by_category(self, category):
        return self._skills.get(category)

    def format_skill_guidance(self, skill):
        return f"## Skill: {skill.name}" if skill else ""

    def extract_tools_from_skill(self, skill):
        return list(skill.tools) if skill else []


def test_planner_uses_real_contract_candidates_when_step_has_no_explicit_tools():
    contract = ToolSelectionContract.from_path(
        Path("docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json")
    )
    planner = PlannerAgent(
        skill_manager=_SkillManager(),
        tool_selector=ToolSelector(),
        spatial_domain_candidate_count=3,
    )

    steps = planner.plan_to_analysis_steps(
        [{
            "step_number": 1,
            "name": "Spatial Domain Detection",
            "goal": "detect domains",
            "skill_category": "spatial_domain_detection",
            "tools": [],
            "rationale": "contract candidate smoke",
        }],
        tool_selection_contract=contract,
    )

    assert steps[0].selected_tools[:3] == ["banksy", "bass", "graphst"]


def test_planner_contract_prompt_preview_uses_real_report_summary():
    contract = ToolSelectionContract.from_path(
        Path("docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json")
    )
    planner = PlannerAgent(
        skill_manager=_SkillManager(),
        tool_selector=ToolSelector(),
        spatial_domain_candidate_count=3,
    )

    section = planner._build_scout_context_section(
        scout_report=None,
        tool_selection_contract=contract,
    )

    assert "TOOL SELECTION REPORT" in section
    assert "dataset=benchmarkst_mvc" in section
    assert "spatial_domain_detection: ready -> banksy" in section


def test_planner_uses_core_function_contract_v2_for_non_sdd_candidates():
    contract = ToolSelectionContract.from_path(
        Path("data/derived/_audits/core_function_tool_selection_report_20260603/tool_selection_report_core_functions.v2.json")
    )
    planner = PlannerAgent(
        skill_manager=_SkillManager(),
        tool_selector=ToolSelector(),
        spatial_domain_candidate_count=3,
    )

    steps = planner.plan_to_analysis_steps(
        [
            {
                "step_number": 1,
                "name": "Cell type annotation",
                "goal": "annotate cell types",
                "skill_category": "cell_type_annotation",
                "tools": [],
                "rationale": "contract candidate smoke",
            },
            {
                "step_number": 2,
                "name": "QC",
                "goal": "quality control",
                "skill_category": "preprocessing",
                "tools": [],
                "rationale": "contract candidate smoke",
            },
            {
                "step_number": 3,
                "name": "GRN",
                "goal": "infer gene regulatory network",
                "skill_category": "gene_regulatory_network",
                "tools": [],
                "rationale": "contract candidate smoke",
            },
        ],
        tool_selection_contract=contract,
    )

    assert steps[0].selected_tools[0] == "rctd"
    assert steps[1].selected_tools[0] == "scrublet"
    assert steps[2].selected_tools[0] == "arboreto_grnboost2"


def test_planner_promotes_runtime_adapter_ids_from_contract_when_available():
    contract = ToolSelectionContract.from_dict(
        {
            "schema_version": "tool_selection_report.dry_run.v1",
            "dataset_id": "runtime-map",
            "data_profile": {"dataset_id": "runtime-map"},
            "task_requests": ["pathway_enrichment"],
            "function_reports": [
                {
                    "function": "pathway_enrichment",
                    "status": "ready",
                    "candidate_tools": [
                        {
                            "tool_id": "gseapy",
                            "rank": 1,
                            "selector_score": 8.0,
                            "confidence": "dry_run",
                            "expected_output_contract": "pathway_dual_result.v1",
                        },
                        {
                            "tool_id": "decoupler",
                            "rank": 2,
                            "selector_score": 7.0,
                            "confidence": "dry_run",
                            "expected_output_contract": "pathway_decoupler_ora_result.v1",
                        },
                    ],
                }
            ],
        }
    )
    planner = PlannerAgent(
        skill_manager=_SkillManager(),
        tool_selector=ToolSelector(),
        spatial_domain_candidate_count=2,
    )

    steps = planner.plan_to_analysis_steps(
        [{
            "step_number": 1,
            "name": "Pathway",
            "goal": "run pathway enrichment",
            "skill_category": "pathway_enrichment",
            "tools": [],
            "rationale": "contract runtime adapter smoke",
        }],
        tool_selection_contract=contract,
    )

    assert steps[0].selected_tools[:2] == ["gseapy_dual", "decoupler_ora"]


def test_planner_uses_core8_svg_skill_name_for_legacy_svg_contract_report():
    contract = ToolSelectionContract.from_dict(
        {
            "schema_version": "tool_selection_report.dry_run.v1",
            "dataset_id": "svg-alias",
            "data_profile": {"dataset_id": "svg-alias"},
            "task_requests": ["svg_detection"],
            "function_reports": [
                {
                    "function": "svg_detection",
                    "status": "ready",
                    "candidate_tools": [
                        {
                            "tool_id": "sparkx",
                            "rank": 1,
                            "selector_score": 9.0,
                            "confidence": "dry_run",
                            "expected_output_contract": "spatial_variable_genes.csv",
                        }
                    ],
                }
            ],
        }
    )
    planner = PlannerAgent(
        skill_manager=_SkillManager(),
        tool_selector=ToolSelector(),
        spatial_domain_candidate_count=2,
    )

    steps = planner.plan_to_analysis_steps(
        [{
            "step_number": 1,
            "name": "SVG",
            "goal": "rank spatially variable genes",
            "skill_category": "spatial_variable_genes",
            "tools": [],
            "rationale": "contract alias smoke",
        }],
        tool_selection_contract=contract,
    )

    assert steps[0].selected_tools[0] == "sparkx"


def test_planner_can_promote_contract_candidates_for_all_core8_functions():
    from spatial_explorer.agent_runtime.taxonomy import CORE8_FUNCTIONS

    candidate_by_function = {
        "quality_control": ("scrublet", "scrublet"),
        "spatial_domain_detection": ("graphst", "graphst"),
        "spatial_variable_genes": ("sparkx", "sparkx"),
        "cell_type_annotation": ("rctd", "rctd"),
        "deconvolution": ("spatialdwls", "spatialdwls"),
        "pathway_enrichment": ("gseapy", "gseapy_dual"),
        "cell_communication": ("commot_lr_coexpression", "commot_lr_coexpression"),
        "gene_regulatory_network": ("pyscenic", "pyscenic_grnboost2"),
    }
    report_function = {
        "spatial_variable_genes": "svg_detection",
        "quality_control": "quality_control",
    }
    contract = ToolSelectionContract.from_dict(
        {
            "schema_version": "tool_selection_report.dry_run.v1",
            "dataset_id": "core8-contract-matrix",
            "data_profile": {"dataset_id": "core8-contract-matrix"},
            "task_requests": list(CORE8_FUNCTIONS),
            "function_reports": [
                {
                    "function": report_function.get(function, function),
                    "status": "ready",
                    "candidate_tools": [
                        {
                            "tool_id": policy_tool,
                            "rank": 1,
                            "selector_score": 9.0,
                            "confidence": "dry_run",
                            "expected_output_contract": f"{function}.v1",
                        }
                    ],
                }
                for function, (policy_tool, _runtime_tool) in candidate_by_function.items()
            ],
        }
    )
    planner = PlannerAgent(
        skill_manager=_SkillManager(),
        tool_selector=ToolSelector(),
        spatial_domain_candidate_count=1,
    )
    plan = [
        {
            "step_number": idx,
            "name": function,
            "goal": f"run {function}",
            "skill_category": function,
            "tools": [],
            "rationale": "contract matrix smoke",
        }
        for idx, function in enumerate(CORE8_FUNCTIONS, start=1)
    ]

    steps = planner.plan_to_analysis_steps(
        plan,
        tool_selection_contract=contract,
    )

    by_function = {step.skill_category: step for step in steps}
    for function, (_policy_tool, runtime_tool) in candidate_by_function.items():
        assert by_function[function].selected_tools[0] == runtime_tool
