"""PlannerAgent: generates multi-scale analysis plans with skill and tool selection.

Combines SpatialExplorer's MultiScaleSpatialPlanner with SpatialAgent's skill
selection and BiOmics's predefined_plans concept.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field, is_dataclass

from spatial_explorer.reproducibility.ast_diff import REAL_TOOL_TOKENS


@dataclass
class AnalysisStep:
    """A single step in the analysis plan."""
    scale_name: str
    scale_goal: str
    skill_name: str
    skill_category: str
    selected_tools: list[str] = field(default_factory=list)
    prompt_context: str = ""
    depends_on: str = ""
    predefined: bool = False
    is_fix_step: bool = False  # Task 4.4-a: marks injected replan steps


# Predefined plans for common analysis types (BiOmics pattern)
PREDEFINED_PLANS = {
    "full_spatial_analysis": [
        {
            "skill_category": "spatial_domain_detection",
            "scale_name": "scale_1_spatial_domains",
            "scale_goal": "Discover spatial domains and validate against morphology",
        },
        {
            "skill_category": "cell_type_annotation",
            "scale_name": "scale_1b_cell_types",
            "scale_goal": "Annotate cell types within spatial domains",
        },
        {
            "skill_category": "differential_expression",
            "scale_name": "scale_2_domain_characterization",
            "scale_goal": "Characterize gene signatures per spatial domain",
        },
        {
            "skill_category": "cell_communication",
            "scale_name": "scale_3_inter_domain_communication",
            "scale_goal": "Analyze spatial communication between domains",
        },
        {
            "skill_category": "spatial_variable_genes",
            "scale_name": "scale_4a_spatial_genes",
            "scale_goal": "Identify spatially variable genes across tissue",
        },
        {
            "skill_category": "pathway_enrichment",
            "scale_name": "scale_4b_pathway_integration",
            "scale_goal": "Pathway enrichment and biological integration",
        },
        {
            "skill_category": "report_generation",
            "scale_name": "scale_5_report",
            "scale_goal": "Generate comprehensive analysis report",
        },
    ],
    "tumor_microenvironment": [
        {
            "skill_category": "spatial_domain_detection",
            "scale_name": "scale_1_tumor_regions",
            "scale_goal": "Identify tumor, stroma, and immune regions",
        },
        {
            "skill_category": "deconvolution",
            "scale_name": "scale_2_deconvolution",
            "scale_goal": "Deconvolve cell type proportions within spots",
        },
        {
            "skill_category": "cnv_inference",
            "scale_name": "scale_3_cnv",
            "scale_goal": "Infer CNV to identify tumor subclones",
        },
        {
            "skill_category": "cell_communication",
            "scale_name": "scale_4_communication",
            "scale_goal": "Analyze tumor-immune cell communication",
        },
        {
            "skill_category": "tissue_microenvironment",
            "scale_name": "scale_5_tme",
            "scale_goal": "Characterize tissue microenvironment subtypes",
        },
    ],
    "trajectory_analysis": [
        {
            "skill_category": "spatial_domain_detection",
            "scale_name": "scale_1_domains",
            "scale_goal": "Identify spatial domains as trajectory anchors",
        },
        {
            "skill_category": "trajectory_inference",
            "scale_name": "scale_2_trajectory",
            "scale_goal": "Infer developmental trajectories and pseudotime",
        },
        {
            "skill_category": "gene_regulatory_network",
            "scale_name": "scale_3_grn",
            "scale_goal": "Identify regulatory networks along trajectories",
        },
        {
            "skill_category": "spatial_gradient",
            "scale_name": "scale_4_gradients",
            "scale_goal": "Map expression gradients across spatial trajectory",
        },
    ],
}


class PlannerAgent:
    """Generates analysis plans by combining spatial planner, skills, and tool selection.

    Usage::

        planner = PlannerAgent(skill_manager, tool_selector)
        steps = planner.plan(morphology_result, adata_summary, paper_context)
    """

    _TOOL_ID_ALIASES = {
        "stagate_pyg": "stagate",
        "stagate-pyg": "stagate",
        "stagate pyg": "stagate",
        "stagate": "stagate",
        "graphst": "graphst",
        "banksy": "banksy",
        "banksy_py": "banksy",
        "banksy-py": "banksy",
        "spagcn": "spagcn",
        "spagcn_py": "spagcn",
        "novae": "novae",
    }

    def __init__(
        self,
        skill_manager,
        tool_selector,
        spatial_planner=None,
        tool_selection_mode: str = "hybrid",
        spatial_domain_candidate_count: int = 5,
    ):
        """Initialize PlannerAgent.

        Args:
            skill_manager: SkillManager for skill template lookup.
            tool_selector: ToolSelector for 108-tool registry queries.
            spatial_planner: Optional MultiScaleSpatialPlanner for dynamic plans.
            tool_selection_mode: ToolSelector mode — "rule" (fast, deterministic),
                "llm" (semantic, slower), or "hybrid" (rule first, LLM fallback
                when rule hits < 4). Default "hybrid".
        """
        self.skill_manager = skill_manager
        self.tool_selector = tool_selector
        self.spatial_planner = spatial_planner
        self.tool_selection_mode = tool_selection_mode
        self.spatial_domain_candidate_count = max(1, int(spatial_domain_candidate_count))

    def plan(
        self,
        morphology_result: dict | None = None,
        adata_summary: str = "",
        paper_context: str = "",
        plan_type: str = "full_spatial_analysis",
    ) -> list[AnalysisStep]:
        """Generate an analysis plan.

        If a predefined plan exists for plan_type, uses it as the skeleton.
        Otherwise, uses the MultiScaleSpatialPlanner to generate scales dynamically,
        then maps each scale to the best matching skill.
        """
        if plan_type in PREDEFINED_PLANS:
            return self._from_predefined(
                plan_type, morphology_result, adata_summary, paper_context
            )

        if self.spatial_planner and morphology_result:
            return self._from_spatial_planner(
                morphology_result, adata_summary, paper_context
            )

        # Fallback: use the default full analysis plan
        return self._from_predefined(
            "full_spatial_analysis", morphology_result, adata_summary, paper_context
        )

    def _from_predefined(
        self,
        plan_type: str,
        morphology_result: dict | None,
        adata_summary: str,
        paper_context: str,
    ) -> list[AnalysisStep]:
        """Build AnalysisSteps from a predefined plan template."""
        template = PREDEFINED_PLANS[plan_type]
        steps = []

        for i, step_def in enumerate(template):
            skill = self.skill_manager.get_skill_by_category(step_def["skill_category"])
            if skill is None:
                skill_name = step_def["skill_category"]
                tools = []
                guidance = ""
            else:
                skill_name = skill.name
                tools = self.skill_manager.extract_tools_from_skill(skill)
                guidance = self.skill_manager.format_skill_guidance(skill)

            # Enrich tool list with tool selector (mode from __init__, default hybrid)
            selected = self.tool_selector.select_tools(
                step_def["scale_goal"],
                mode=self.tool_selection_mode,
                top_k=8,
                category_filter=None,
            )
            tool_ids = list(dict.fromkeys(
                tools + [t["id"] for t in selected]
            ))[:12]

            # Build prompt context
            context_parts = [guidance] if guidance else []
            if morphology_result and i == 0:
                regions = morphology_result.get("regions", [])
                if regions:
                    context_parts.append(
                        "### Tissue Regions (from H&E)\n"
                        + "\n".join(
                            f"- {r.get('name', '?')}: {r.get('description', '')}"
                            for r in regions
                        )
                    )
            if adata_summary and i == 0:
                context_parts.append(f"### Data Summary\n{adata_summary[:500]}")

            depends = template[i - 1]["scale_name"] if i > 0 else ""

            steps.append(AnalysisStep(
                scale_name=step_def["scale_name"],
                scale_goal=step_def["scale_goal"],
                skill_name=skill_name,
                skill_category=step_def["skill_category"],
                selected_tools=tool_ids,
                prompt_context="\n\n".join(context_parts),
                depends_on=depends,
                predefined=True,
            ))

        return steps

    def _from_spatial_planner(
        self,
        morphology_result: dict,
        adata_summary: str,
        paper_context: str,
    ) -> list[AnalysisStep]:
        """Build AnalysisSteps from the MultiScaleSpatialPlanner output."""
        scales = self.spatial_planner.generate_plan(
            morphology_result, adata_summary, paper_context
        )

        steps = []
        for scale in scales:
            # Map each scale to the best skill
            skill = self.skill_manager.select_skill(scale.goal)
            if skill:
                tools = self.skill_manager.extract_tools_from_skill(skill)
                guidance = self.skill_manager.format_skill_guidance(skill)
            else:
                tools = []
                guidance = ""

            context = scale.prompt_context
            if guidance:
                context = guidance + "\n\n" + context

            steps.append(AnalysisStep(
                scale_name=scale.name,
                scale_goal=scale.goal,
                skill_name=skill.name if skill else scale.name,
                skill_category=skill.category if skill else "",
                selected_tools=tools + [m.split(".")[-1] for m in scale.methods],
                prompt_context=context,
                depends_on=scale.depends_on,
                predefined=False,
            ))

        return steps

    def get_available_plan_types(self) -> list[str]:
        """Return names of available predefined plan types."""
        return list(PREDEFINED_PLANS.keys())

    @staticmethod
    def _extract_steps_payload(result) -> list[dict]:
        """Normalize LLM JSON responses that may be dict or list roots."""
        if isinstance(result, dict):
            steps = result.get("steps", [])
        elif isinstance(result, list):
            steps = result
        else:
            steps = []
        return steps or []

    # ── LLM-powered plan generation (Phase 12: debate loop) ────────

    def generate_plan_llm(
        self,
        user_goal: str,
        data_summary: str,
        tissue_type: str = "",
        scout_report=None,
        morphology_summary: str | None = None,
        platform_context=None,
        tool_selection_contract=None,
    ) -> list[dict]:
        """Generate an analysis plan using LLM reasoning.

        Args:
            user_goal: Natural language description of what the user wants.
            data_summary: Text summary of the dataset (shape, obs, etc.).
            tissue_type: Tissue type for context.
            scout_report: Optional DataScoutReport from DataScoutAgent.
                When provided, a DATA SCOUT REPORT section is injected
                into the user message to guide data-feature-driven tool
                choice (Task 3.5-b-2).
            morphology_summary: Optional H&E-derived morphology text
                (Task 4.4-e). When non-empty, a "Tissue Morphology (H&E)"
                subsection is appended to the scout context section so
                the planner can weigh visual histology evidence.

        Returns:
            List of step dicts: {step_number, name, goal, skill_category,
            tools, rationale}
        """
        from spatial_explorer.agents.llm_utils import llm_call_json

        # Gather available skills and tools for context
        skills_desc = self._format_available_skills()
        tools_desc = self._format_available_tools()
        scout_section = self._build_scout_context_section(
            scout_report,
            morphology_summary=morphology_summary,
            tool_selection_contract=tool_selection_contract,
        )

        messages = [
            {"role": "system", "content": (
                "You are an expert spatial transcriptomics analysis planner. "
                "All output MUST be in English. "
                "Given a user's analysis goal and dataset characteristics, "
                "generate a concrete, step-by-step analysis plan.\n\n"
                "Each step should specify:\n"
                "- Which analysis skill/method to use\n"
                "- Which bioinformatics tools to use\n"
                "- Why this step is needed (rationale)\n"
                "- What this step depends on\n\n"
                "CRITICAL — Spatial domain detection output requirement:\n"
                "For any spatial domain detection step, the analysis code MUST "
                "produce a NEW column in adata.obs (e.g., 'spagcn_domains', "
                "'stagate_clusters', 'banksy_labels', 'leiden_spatial'). "
                "Do NOT reuse the existing 'cluster' or 'leiden' columns — "
                "these are pre-existing annotations, not agent output. "
                "The new column will be evaluated against ground truth using "
                "ARI/NMI metrics, so it MUST come from a real spatial clustering "
                "algorithm (SpaGCN, STAGATE, BANKSY, BayesSpace, or Leiden on "
                "spatial neighbor graph).\n\n"
                "AVAILABLE PYTHON PACKAGES (only these are installed):\n"
                "scanpy, anndata, matplotlib, numpy, seaborn, pandas, scipy, "
                "squidpy, gseapy, leidenalg, torch, STAGATE_pyG, "
                "GraphST, banksy, novae, SpaGCN.\n"
                "IMPORTANT import-name conventions (use these EXACT names "
                "in code):\n"
                "  - import GraphST  (capital G)\n"
                "  - import banksy   (lowercase; do NOT use 'banksy_py')\n"
                "  - import novae\n"
                "  - import SpaGCN   (CamelCase)\n"
                "  - import STAGATE_pyG\n"
                "Do NOT plan steps that require packages outside this list "
                "(e.g. cell2location, RCTD, tangram, stlearn, BayesSpace) "
                "unless they are listed above.\n"
                "For pathway enrichment, use gseapy with Enrichr gene set "
                "libraries: GO_Biological_Process_2021, KEGG_2019_Mouse, "
                "WikiPathways_2019_Mouse (for mouse), or their human equivalents.\n\n"
                "IF a DATA SCOUT REPORT section is provided in the user "
                "message, you MUST treat the #1 tool recommendation as the "
                "primary candidate for each spatial_domain_detection step "
                "unless anti_conditions clearly apply. The scout's "
                "recommendations are based on deterministic scoring against "
                "the dataset's actual topology, scale, and sparsity — they "
                "are more reliable than generic tool preferences.\n\n"
                "TIE-BREAKER for spatial_domain_detection: if the scout's "
                "top-2 tools are within 0.30 of each other on total_score "
                "(a genuine tie), run BOTH in parallel for an A/B comparison "
                "rather than arbitrarily picking one. Put both tool ids in "
                "the same step's tools list and name the step "
                "\"Spatial Domain Detection with <Tool1> + <Tool2>\" so "
                "downstream column normalization treats it as a parallel "
                "step. Prefer parallel over choosing blind when the scout "
                "itself cannot separate the candidates.\n\n"
                "Return a JSON object with key \"steps\" containing a list. "
                "Each step: {\"step_number\": int, \"name\": str, "
                "\"goal\": str, \"skill_category\": str, "
                "\"tools\": [str], \"rationale\": str}"
            )},
            {"role": "user", "content": (
                f"## User Goal\n{user_goal}\n\n"
                f"## Dataset\n{data_summary}\n\n"
                f"## Tissue Type\n{tissue_type or 'not specified'}\n\n"
                f"## Available Skills\n{skills_desc}\n\n"
                f"## Available Tools (top categories)\n{tools_desc}\n\n"
                f"{scout_section}"
                f"{self._format_platform_context(platform_context)}"
                "Generate a concise plan of 3-4 steps maximum, each focused and actionable. "
                "Do NOT include a separate 'report generation' step — "
                "the executed notebook IS the report. "
                "Avoid heavy methods (cell2location, GPU-only tools, methods "
                "requiring external scRNA-seq reference) unless absolutely necessary. "
                "Be specific about tool choices and ordering. "
                "Return ONLY the JSON object."
            )},
        ]

        try:
            result = llm_call_json(messages, max_tokens=2000)
            steps = self._extract_steps_payload(result)
            if not steps:
                return self._fallback_plan(user_goal, scout_report=scout_report)
            return self._sanitize_plan_dicts_by_scout(
                steps,
                scout_report,
                tool_selection_contract=tool_selection_contract,
            )
        except Exception as e:
            print(f"  [PlannerAgent] LLM plan generation failed: {e}")
            return self._fallback_plan(user_goal, scout_report=scout_report)

    def revise_plan_llm(
        self,
        plan: list[dict],
        review_feedback: dict,
        user_goal: str,
        data_summary: str,
        scout_report=None,
        morphology_summary: str | None = None,
        platform_context=None,
        tool_selection_contract=None,
    ) -> list[dict]:
        """Revise a plan based on Analyst review feedback.

        Args:
            plan: Current plan steps.
            review_feedback: Review dict with suggestions and scores.
            user_goal: Original user goal.
            data_summary: Dataset summary.
            scout_report: Optional DataScoutReport. When provided, a
                DATA SCOUT REPORT section is injected into the user
                message so the revision can incorporate scout's tool
                recommendations alongside reviewer feedback (Task 3.5-b-2).
            morphology_summary: Optional H&E-derived morphology text
                (Task 4.4-e). Threaded through to the scout-context
                builder so revisions also see visual evidence.

        Returns:
            Revised list of step dicts.
        """
        from spatial_explorer.agents.llm_utils import llm_call_json
        import json

        plan_text = json.dumps(plan, indent=2, ensure_ascii=False)
        feedback_text = (
            f"Verdict: {review_feedback.get('verdict', '?')}\n"
            f"Overall score: {review_feedback.get('overall_score', '?')}/10\n"
            f"Reasoning: {review_feedback.get('reasoning', '')}\n"
            f"Suggestions:\n"
        )
        for s in review_feedback.get("suggestions", []):
            feedback_text += f"- {s}\n"

        scout_section = self._build_scout_context_section(
            scout_report,
            morphology_summary=morphology_summary,
            tool_selection_contract=tool_selection_contract,
        )

        messages = [
            {"role": "system", "content": (
                "You are an expert spatial transcriptomics analysis planner. "
                "All output MUST be in English. "
                "Your previous plan was reviewed and needs revision. "
                "Address all the reviewer's concerns while maintaining "
                "a coherent analysis strategy.\n\n"
                "IF a DATA SCOUT REPORT section is provided, consider its "
                "tool recommendations when revising — the reviewer's "
                "suggestions + scout recommendations together should drive "
                "the revision.\n\n"
                "Return a JSON object with key \"steps\" containing the revised plan. "
                "Each step: {\"step_number\": int, \"name\": str, "
                "\"goal\": str, \"skill_category\": str, "
                "\"tools\": [str], \"rationale\": str}"
            )},
            {"role": "user", "content": (
                f"## User Goal\n{user_goal}\n\n"
                f"## Dataset\n{data_summary}\n\n"
                f"## Current Plan\n{plan_text}\n\n"
                f"## Reviewer Feedback\n{feedback_text}\n\n"
                f"{scout_section}"
                f"{self._format_platform_context(platform_context)}"
                "Revise the plan to address the reviewer's concerns. "
                "Return ONLY the JSON object."
            )},
        ]

        try:
            result = llm_call_json(messages, max_tokens=2000)
            steps = self._extract_steps_payload(result)
            return self._sanitize_plan_dicts_by_scout(
                steps if steps else plan,
                scout_report,
                tool_selection_contract=tool_selection_contract,
            )
        except Exception as e:
            print(f"  [PlannerAgent] LLM plan revision failed: {e}")
            return plan

    def inject_fix_step(
        self,
        failed_step: AnalysisStep,
        failure_reason: str,
        failed_findings: str,
        remaining_plan: list[dict] | None = None,
        scout_report=None,
    ) -> AnalysisStep | None:
        """Generate a single remediation step to insert after a failed step.

        Returns an AnalysisStep with is_fix_step=True, or None if the LLM
        call fails or the response cannot be parsed. Never raises.

        Args:
            failed_step: the step whose execution under-delivered.
            failure_reason: short description of why a fix is needed
                (e.g., "expected column 'banksy_domains' was not produced").
            failed_findings: truncated code output from the failed step.
            remaining_plan: list of plan dicts that come AFTER the failed
                step (used so the fix step doesn't duplicate planned work).
            scout_report: optional DataScout report to bias tool selection.
        """
        from spatial_explorer.agents.llm_utils import llm_call_json
        from pathlib import Path

        prompt_path = (
            Path(__file__).resolve().parent.parent
            / "prompts" / "inject_fix_step.txt"
        )
        try:
            template = prompt_path.read_text(encoding="utf-8")
        except OSError:
            return None

        scout_summary = "<no scout report>"
        if scout_report is not None:
            try:
                if hasattr(scout_report, "summary_for_planner"):
                    scout_summary = scout_report.summary_for_planner()[:600]
                elif isinstance(scout_report, dict):
                    tools = (scout_report.get("top_tools")
                             or scout_report.get("recommendations") or [])
                    scout_summary = "; ".join(
                        f"{t.get('name', '?')}({t.get('category', '?')})"
                        for t in tools[:5]
                        if isinstance(t, dict)
                    ) or "<empty>"
            except Exception:
                scout_summary = "<scout summary failed>"

        remaining_text = "\n".join(
            f"- {s.get('name', '?')} [{s.get('skill_category', '?')}]"
            for s in (remaining_plan or [])
        ) or "<none>"

        prompt = template.format(
            failed_step_name=failed_step.scale_name,
            failed_step_category=failed_step.skill_category,
            failed_step_goal=failed_step.scale_goal,
            failed_step_tools=", ".join(failed_step.selected_tools[:5]) or "<none>",
            failure_reason=(failure_reason or "<unspecified>")[:300],
            failed_findings=(failed_findings or "<no output>")[:1200],
            scout_summary=scout_summary,
            remaining_plan_text=remaining_text,
        )

        try:
            raw = llm_call_json(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0,
            )
        except Exception:
            return None

        if not isinstance(raw, dict) or not raw.get("name") or not raw.get("skill_category"):
            return None

        if self._promotes_fallback_to_canonical(raw):
            print(
                "  [REPLAN] rejected unsafe fix-step: fallback column "
                "must not be renamed/copied into a real-tool domain column"
            )
            return None

        skill_cat = raw.get("skill_category", "")
        skill = self.skill_manager.get_skill_by_category(skill_cat)
        guidance = self.skill_manager.format_skill_guidance(skill) if skill else ""
        tools = [
            self._normalize_tool_id(t)
            for t in (raw.get("tools", []) or [])
            if self._normalize_tool_id(t)
        ]
        observational_fix = self._is_observational_domain_fix(raw)
        if skill and not observational_fix:
            tools = list(dict.fromkeys(
                [
                    self._normalize_tool_id(t)
                    for t in self.skill_manager.extract_tools_from_skill(skill)
                    if self._normalize_tool_id(t)
                ] + tools
            ))

        # Tool-fidelity backstop: if the LLM dropped real tools from the
        # original step, force them back. The inject_fix_step.txt prompt
        # forbids this but we don't trust prompt compliance for the
        # reproducibility guarantee.
        if failed_step.skill_category == skill_cat and not observational_fix:
            orig_real = [
                t for t in (failed_step.selected_tools or [])
                if str(t).strip().lower() in REAL_TOOL_TOKENS
            ]
            if orig_real:
                kept = {str(t).strip().lower() for t in tools}
                missing = [t for t in orig_real
                           if str(t).strip().lower() not in kept]
                if missing:
                    print(f"  [REPLAN] tool-fidelity backstop: restoring "
                          f"{missing} into fix-step tools")
                    tools = list(dict.fromkeys(orig_real + tools))

        tools, exclusions = self._filter_tools_by_scout_profile(
            skill_cat, tools, scout_report,
        )
        tools = self._promote_scout_recommended_tools(
            skill_cat, tools, scout_report,
        )
        filter_note = self._format_tool_filter_note(exclusions)

        return AnalysisStep(
            scale_name=f"[FIX] {raw['name']}"[:80],
            scale_goal=raw.get("goal", ""),
            skill_name=skill.name if skill else raw["name"],
            skill_category=skill_cat,
            selected_tools=tools,
            prompt_context=(
                guidance + "\n\n" + raw.get("rationale", "") + filter_note
            ),
            depends_on=failed_step.scale_name,
            predefined=False,
            is_fix_step=True,
        )

    @staticmethod
    def _is_observational_domain_fix(raw: dict) -> bool:
        """True when a fix only visualizes/evaluates an existing domain column."""
        text = " ".join(
            str(raw.get(k, ""))
            for k in ("name", "goal", "rationale")
        ).lower()
        if not text:
            return False
        references_existing = any(
            phrase in text
            for phrase in (
                "already-persisted",
                "already persisted",
                "existing",
                "using the",
                "use the",
            )
        ) and "_domains" in text
        observational = any(
            word in text
            for word in (
                "visualize", "visualise", "figure", "plot", "spatial map",
                "ari", "nmi", "evaluate", "compute",
            )
        )
        return references_existing and observational

    @staticmethod
    def _promotes_fallback_to_canonical(raw: dict) -> bool:
        """True when a proposed fix would launder a fallback as a real tool.

        A fallback column such as ``spatial_leiden_adept_fallback`` may be
        evaluated honestly under its own name. It must never be renamed or
        copied into ``adept_domains`` because downstream scoring treats that
        canonical name as evidence the ADEPT implementation actually ran.
        """
        text = " ".join(
            str(raw.get(k, ""))
            for k in ("name", "goal", "rationale")
        ).lower()
        if not text:
            return False

        has_canonical = bool(re.search(r"\b[a-z0-9_]+_domains\b", text))
        has_fallback = (
            "fallback" in text
            or "_fb_tmp" in text
            or bool(re.search(r"\bleiden\b", text))
        )
        if not (has_canonical and has_fallback):
            return False

        promotion_terms = (
            "rename", "renaming", "copy", "copying", "convert",
            "converting", "promote", "promoting", "replace", "replacing",
            "assign", "assigning", "map", "mapping", "using the existing",
            "use the existing", "using existing", "use existing",
        )
        return any(term in text for term in promotion_terms)

    def plan_to_analysis_steps(
        self,
        plan: list[dict],
        scout_report=None,
        tool_selection_contract=None,
    ) -> list[AnalysisStep]:
        """Convert LLM-generated plan dicts into AnalysisStep objects."""
        steps = []
        for i, step_dict in enumerate(plan):
            step_dict = self._normalize_plan_step_dict(step_dict, i)
            skill_cat = step_dict.get("skill_category", "")
            skill = self.skill_manager.get_skill_by_category(skill_cat)
            guidance = self.skill_manager.format_skill_guidance(skill) if skill else ""

            explicit_tools = self._explicit_plan_tool_ids(step_dict)
            tools = explicit_tools or [
                self._normalize_tool_id(t)
                for t in (step_dict.get("tools", []) or [])
                if self._normalize_tool_id(t)
            ]
            if skill and not explicit_tools:
                skill_tools = [
                    self._normalize_tool_id(t)
                    for t in self.skill_manager.extract_tools_from_skill(skill)
                    if self._normalize_tool_id(t)
                ]
                tools = list(dict.fromkeys(tools + skill_tools))

            tools, exclusions = self._filter_tools_by_scout_profile(
                skill_cat, tools, scout_report,
            )
            if not explicit_tools:
                tools = self._promote_scout_recommended_tools(
                    skill_cat, tools, scout_report,
                )
                tools = self._promote_tool_selection_contract_tools(
                    skill_cat, tools, tool_selection_contract,
                )
            filter_note = self._format_tool_filter_note(exclusions)

            depends = plan[i - 1].get("name", "") if i > 0 else ""

            steps.append(AnalysisStep(
                scale_name=step_dict.get("name", f"step_{i+1}"),
                scale_goal=step_dict.get("goal", ""),
                skill_name=skill.name if skill else step_dict.get("name", ""),
                skill_category=skill_cat,
                selected_tools=tools,
                prompt_context=(
                    guidance + "\n\n" + step_dict.get("rationale", "") + filter_note
                ),
                depends_on=depends,
                predefined=False,
            ))
        return steps

    def _sanitize_plan_dicts_by_scout(
        self,
        plan: list[dict],
        scout_report=None,
        tool_selection_contract=None,
    ) -> list[dict]:
        """Apply the same hard tool filter before plan dicts are reviewed."""
        if not plan:
            return plan

        sanitized: list[dict] = []
        for step in plan:
            if not isinstance(step, dict):
                sanitized.append(step)
                continue
            new_step = self._normalize_plan_step_dict(step, len(sanitized))
            explicit_tools = self._explicit_plan_tool_ids(new_step)
            tools, exclusions = self._filter_tools_by_scout_profile(
                new_step.get("skill_category", ""),
                new_step.get("tools", []) or [],
                scout_report,
            )
            if not explicit_tools:
                tools = self._promote_scout_recommended_tools(
                    new_step.get("skill_category", ""),
                    tools,
                    scout_report,
                )
                tools = self._promote_tool_selection_contract_tools(
                    new_step.get("skill_category", ""),
                    tools,
                    tool_selection_contract,
                )
            if exclusions:
                new_step["tools"] = tools
                new_step["rationale"] = (
                    str(new_step.get("rationale", ""))
                    + self._format_tool_filter_note(exclusions)
                )
            elif tools != (new_step.get("tools", []) or []):
                new_step["tools"] = tools
            sanitized.append(new_step)
        return sanitized

    def _normalize_plan_step_dict(self, step: dict, index: int) -> dict:
        """Normalize common LLM plan-schema variants to the local contract."""
        new_step = dict(step)
        if not new_step.get("step_number"):
            new_step["step_number"] = index + 1

        if not new_step.get("name"):
            new_step["name"] = (
                new_step.get("title")
                or new_step.get("step_name")
                or f"step_{index + 1}"
            )

        if not new_step.get("goal"):
            for key in (
                "objective", "description", "task", "purpose",
                "analysis_goal", "expected_output",
            ):
                value = new_step.get(key)
                if value:
                    new_step["goal"] = str(value)
                    break
        if not new_step.get("goal"):
            new_step["goal"] = str(new_step.get("name", f"step_{index + 1}"))

        tools = new_step.get("tools", [])
        if not tools:
            tools = new_step.get("methods", [])
        if isinstance(tools, str):
            tools = [t.strip() for t in tools.split(",") if t.strip()]
        elif tools is None:
            tools = []
        else:
            tools = list(tools)
        new_step["tools"] = [self._normalize_tool_id(t) for t in tools]

        if not new_step.get("skill_category"):
            for key in (
                "category", "skill", "skill_name", "analysis_skill",
                "analysis_type", "method_category",
            ):
                value = new_step.get(key)
                if value:
                    new_step["skill_category"] = self._normalize_skill_category(
                        str(value)
                    )
                    break
        if not new_step.get("skill_category"):
            new_step["skill_category"] = self._infer_skill_category(new_step)
        else:
            new_step["skill_category"] = self._normalize_skill_category(
                str(new_step["skill_category"])
            )

        explicit_tools = self._explicit_plan_tool_ids(new_step)
        if (
            new_step.get("skill_category") == "spatial_domain_detection"
            and explicit_tools
        ):
            new_step["tools"] = explicit_tools

        if not new_step.get("rationale"):
            for key in ("reason", "why", "justification"):
                value = new_step.get(key)
                if value:
                    new_step["rationale"] = str(value)
                    break
        new_step.setdefault("rationale", "")
        return new_step

    @classmethod
    def _normalize_tool_id(cls, tool_id) -> str:
        """Normalize package/import aliases to registry tool IDs."""
        tid = str(tool_id or "").strip()
        if not tid:
            return ""
        key = tid.lower().replace(" ", "_")
        return cls._TOOL_ID_ALIASES.get(key, key)

    @staticmethod
    def _normalize_skill_category(value: str) -> str:
        """Normalize common LLM labels to local skill categories."""
        text = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
        aliases = {
            "spatial_domains": "spatial_domain_detection",
            "spatial_domain": "spatial_domain_detection",
            "domain_detection": "spatial_domain_detection",
            "spatial_clustering": "spatial_domain_detection",
            "clustering": "spatial_domain_detection",
            "preprocess": "preprocessing",
            "pre_processing": "preprocessing",
            "qc": "preprocessing",
            "quality_control": "quality_control",
            "data_loading": "preprocessing",
            "cell_types": "cell_type_annotation",
            "cell_typing": "cell_type_annotation",
            "cell_annotation": "cell_type_annotation",
            "svg": "spatial_variable_genes",
            "spatially_variable_genes": "spatial_variable_genes",
            "spatial_gene_detection": "spatial_variable_genes",
            "de": "differential_expression",
            "deg": "differential_expression",
            "marker_genes": "differential_expression",
            "pathways": "pathway_enrichment",
            "enrichment": "pathway_enrichment",
            "cell_cell_communication": "cell_communication",
            "communication": "cell_communication",
        }
        return aliases.get(text, text)

    def _infer_skill_category(self, step: dict) -> str:
        """Infer a missing skill_category from step text and selected tools."""
        text = " ".join(
            str(step.get(k, "") or "")
            for k in ("name", "goal", "description", "rationale")
        ).lower()
        tools = {
            self._normalize_tool_id(t)
            for t in (step.get("tools", []) or [])
            if self._normalize_tool_id(t)
        }
        domain_tools = {
            "adept", "banksy", "bass", "bayesspace", "ccst", "deepst",
            "graphst", "novae", "sedr", "spaceflow", "spagcn", "stagate",
            "spatialmgcn", "spatialpca",
        }
        if tools & domain_tools:
            return "spatial_domain_detection"
        if (
            "spatial domain" in text
            or "domain detection" in text
            or "spatial clustering" in text
            or "st agate" in text
            or "stagate" in text
            or "banksy" in text
            or "graphst" in text
            or "novae" in text
        ):
            return "spatial_domain_detection"
        if (
            "quality control" in text
            or "preprocess" in text
            or "pre-processing" in text
            or "data loading" in text
            or "normaliz" in text
            or "qc" in text
        ):
            return "preprocessing"
        if "cell type" in text or "cell-type" in text or "annotation" in text:
            return "cell_type_annotation"
        if (
            "spatially variable" in text
            or "spatial variable" in text
            or "svg" in text
            or "moran" in text
            or "geary" in text
        ):
            return "spatial_variable_genes"
        if (
            "differential expression" in text
            or "marker gene" in text
            or "rank_genes" in text
        ):
            return "differential_expression"
        if "pathway" in text or "enrichment" in text or "gsea" in text:
            return "pathway_enrichment"
        if "communication" in text or "interaction" in text or "ligand" in text:
            return "cell_communication"
        return ""

    def _explicit_plan_tool_ids(self, step: dict) -> list[str]:
        """Return tools explicitly named in the executable step name/goal.

        Rationale text is intentionally ignored because it often mentions
        rejected or unavailable scout candidates.
        """
        text = " ".join(
            str(step.get(k, "") or "")
            for k in ("name", "goal")
        ).lower()
        if not text:
            return []
        aliases = {
            "graphst": ("graphst",),
            "stagate": ("stagate", "stagate_pyg", "stagate-pyg", "stagate pyg"),
            "banksy": ("banksy",),
            "novae": ("novae",),
            "spagcn": ("spagcn", "spa gcn", "spa-gcn"),
            "ccst": ("ccst",),
            "bass": ("bass",),
            "spaceflow": ("spaceflow",),
            "sedr": ("sedr",),
            "deepst": ("deepst",),
        }
        hits: list[tuple[int, str]] = []
        for tool_id, names in aliases.items():
            positions = []
            for name in names:
                pattern = (
                    r"(?<![a-z0-9])"
                    + re.escape(name.lower())
                    + r"(?![a-z0-9])"
                )
                m = re.search(pattern, text)
                if m:
                    positions.append(m.start())
            if positions:
                hits.append((min(positions), self._normalize_tool_id(tool_id)))
        hits.sort(key=lambda item: item[0])
        return list(dict.fromkeys(tool_id for _, tool_id in hits if tool_id))

    def _filter_tools_by_scout_profile(
        self,
        skill_category: str,
        tools: list[str],
        scout_report=None,
    ) -> tuple[list[str], list[str]]:
        """Remove SDD tools that fail DataScout profile hard requirements.

        This is a deterministic safety gate after LLM planning and skill-template
        merging. It only runs when DataScout provided a profile; old no-scout
        behavior remains unchanged.
        """
        if skill_category != "spatial_domain_detection" or not tools:
            return list(tools or []), []

        profile = self._scout_profile_dict(scout_report)
        if not profile:
            return list(tools), []

        kept: list[str] = []
        exclusions: list[str] = []
        for raw_tool in tools:
            tid = str(raw_tool).strip()
            if not tid:
                continue
            tool = self._lookup_tool(tid)
            if not tool:
                kept.append(raw_tool)
                continue
            if tool.get("category") != "spatial_domain_detection":
                kept.append(raw_tool)
                continue

            try:
                passes, reasons = self.tool_selector._passes_hard_requirements(
                    tool, profile,
                )
            except Exception as exc:
                kept.append(raw_tool)
                exclusions.append(
                    f"{tid}: hard-requirement check unavailable "
                    f"({type(exc).__name__}: {exc})"
                )
                continue

            if passes:
                kept.append(tool.get("id", raw_tool))
            else:
                exclusions.append(f"{tool.get('id', tid)}: {'; '.join(reasons)}")

        if not kept and exclusions:
            kept = self._compatible_scout_recommendations(
                skill_category, scout_report, profile,
            )

        return list(dict.fromkeys(kept)), exclusions

    def _promote_scout_recommended_tools(
        self,
        skill_category: str,
        tools: list[str],
        scout_report=None,
    ) -> list[str]:
        """Move DataScout-supported tools to the front of the current pool.

        The default spatial-domain candidate pool is widened to the top-N
        DataScout recommendations so the planner does not overfit to the
        skill template's legacy tool list.
        """
        if skill_category != "spatial_domain_detection":
            return list(tools or [])

        scout_ids = self._top_scout_tool_ids(
            skill_category,
            scout_report,
            limit=self.spatial_domain_candidate_count,
        )
        if not scout_ids:
            return list(tools)

        tool_by_id: dict[str, str] = {}
        for raw_tool in tools:
            tid = str(raw_tool).strip()
            if tid and tid.lower() not in tool_by_id:
                tool_by_id[tid.lower()] = raw_tool

        promoted: list[str] = []
        for rid in scout_ids:
            if rid.lower() in tool_by_id:
                promoted.append(tool_by_id[rid.lower()])
            else:
                promoted.append(rid)

        if not promoted:
            return list(tools)

        promoted_l = {str(t).strip().lower() for t in promoted}
        rest = [
            t for t in tools
            if str(t).strip().lower() not in promoted_l
        ]
        return list(dict.fromkeys(promoted + rest))

    def _promote_tool_selection_contract_tools(
        self,
        skill_category: str,
        tools: list[str],
        tool_selection_contract=None,
    ) -> list[str]:
        """Move validated tool_selection_report candidates to the front.

        This is a candidate-pool ordering aid only. It is applied after hard
        profile filtering and only when the plan step did not explicitly name
        executable tools.
        """
        if tool_selection_contract is None:
            return list(tools or [])
        function_name = self._contract_function_for_skill(skill_category)
        if not function_name:
            return list(tools or [])
        try:
            if hasattr(tool_selection_contract, "top_runtime_tool_ids"):
                contract_ids = tool_selection_contract.top_runtime_tool_ids(
                    function_name,
                    limit=self.spatial_domain_candidate_count,
                )
            else:
                contract_ids = tool_selection_contract.top_tool_ids(
                    function_name,
                    limit=self.spatial_domain_candidate_count,
                )
        except Exception:
            return list(tools or [])
        normalized = [
            self._normalize_tool_id(tool_id)
            for tool_id in contract_ids
            if self._normalize_tool_id(tool_id)
        ]
        if not normalized:
            return list(tools or [])
        normalized = list(dict.fromkeys(normalized))
        existing_l = {str(t).strip().lower() for t in tools or []}
        promoted = list(normalized)
        rest = [
            t for t in tools or []
            if str(t).strip().lower() not in {p.lower() for p in promoted}
        ]
        missing = [tool_id for tool_id in normalized if tool_id.lower() not in existing_l]
        return list(dict.fromkeys(promoted + missing + rest))

    @staticmethod
    def _contract_function_for_skill(skill_category: str) -> str | None:
        mapping = {
            "spatial_domain_detection": "spatial_domain_detection",
            "spatial_variable_genes": "svg_detection",
            "cell_type_annotation": "cell_type_annotation",
            "preprocessing": "quality_control",
            "quality_control": "quality_control",
            "deconvolution": "deconvolution",
            "pathway_enrichment": "pathway_enrichment",
            "cell_communication": "cell_communication",
            "gene_regulatory_network": "gene_regulatory_network",
        }
        return mapping.get(skill_category)

    @staticmethod
    def _scout_tool_recommendations(scout_report, skill_category: str) -> list:
        if scout_report is None:
            return []
        if isinstance(scout_report, dict):
            recs = scout_report.get("tool_recommendations") or {}
        else:
            recs = getattr(scout_report, "tool_recommendations", {}) or {}
        if not isinstance(recs, dict):
            return []
        return list(recs.get(skill_category, []) or [])

    @staticmethod
    def _tool_id_from_match(match) -> str | None:
        tid = getattr(match, "tool_id", None)
        if tid is None and isinstance(match, dict):
            tid = match.get("tool_id") or match.get("id")
        return str(tid).strip() if tid else None

    def _lookup_tool(self, tool_id: str) -> dict | None:
        """Look up a tool by id with lower-case normalization."""
        if not hasattr(self.tool_selector, "get_tool_by_id"):
            return None
        tid = str(tool_id).strip()
        return (
            self.tool_selector.get_tool_by_id(tid)
            or self.tool_selector.get_tool_by_id(tid.lower())
        )

    @staticmethod
    def _scout_profile_dict(scout_report) -> dict | None:
        if scout_report is None:
            return None
        profile = None
        if isinstance(scout_report, dict):
            profile = scout_report.get("profile")
        else:
            profile = getattr(scout_report, "profile", None)
        if profile is None:
            return None
        if hasattr(profile, "to_dict"):
            try:
                return profile.to_dict()
            except Exception:
                return None
        if isinstance(profile, dict):
            return profile
        if is_dataclass(profile):
            try:
                return asdict(profile)
            except Exception:
                return None
        if hasattr(profile, "__dict__"):
            return dict(vars(profile))
        return None

    def _compatible_scout_recommendations(
        self,
        skill_category: str,
        scout_report,
        profile: dict,
    ) -> list[str]:
        """Use DataScout top recommendations if LLM tools were all filtered."""
        recs = {}
        if isinstance(scout_report, dict):
            recs = scout_report.get("tool_recommendations") or {}
        else:
            recs = getattr(scout_report, "tool_recommendations", {}) or {}

        kept: list[str] = []
        for match in recs.get(skill_category, [])[: self.spatial_domain_candidate_count]:
            tid = getattr(match, "tool_id", None)
            if tid is None and isinstance(match, dict):
                tid = match.get("tool_id") or match.get("id")
            if not tid:
                continue
            tool = self._lookup_tool(str(tid))
            if not tool:
                continue
            try:
                passes, _ = self.tool_selector._passes_hard_requirements(tool, profile)
            except Exception:
                passes = False
            if passes:
                kept.append(tool.get("id", str(tid)))
        return list(dict.fromkeys(kept))

    @staticmethod
    def _format_tool_filter_note(exclusions: list[str]) -> str:
        if not exclusions:
            return ""
        joined = "; ".join(exclusions)
        return (
            "\n\n### Tool compatibility filter\n"
            f"excluded incompatible tools: {joined}"
        )

    def _format_available_skills(self) -> str:
        """Format available skills as compact text for LLM context."""
        lines = []
        for skill in self.skill_manager.list_skills():
            tools_str = ", ".join(skill.tools[:5])
            lines.append(f"- {skill.category}: {skill.name} (tools: {tools_str})")
        return "\n".join(lines) if lines else "(no skills loaded)"

    def _format_available_tools(self) -> str:
        """Format tool categories as compact text for LLM context."""
        categories = self.tool_selector.list_categories()
        lines = []
        for cat in categories[:15]:
            tools = self.tool_selector.get_tools_by_category(cat)
            names = ", ".join(t["id"] for t in tools[:4])
            lines.append(f"- {cat}: {names}")
        return "\n".join(lines) if lines else "(no tools loaded)"

    def _build_scout_context_section(
        self,
        scout_report,
        morphology_summary: str | None = None,
        tool_selection_contract=None,
    ) -> str:
        """Build data-aware context from DataScoutReport for prompt injection.

        Returns a markdown section summarizing the DataScoutReport's three
        components (profile + topology + tool recommendations). This lets
        the LLM Planner reason about tool choice based on empirical data
        features rather than pattern-matching on goal text.

        Returns empty string if scout_report is None or empty, so the
        caller can safely concatenate without conditional logic.

        Args:
            scout_report: Optional DataScoutReport from DataScoutAgent.
            morphology_summary: Optional H&E-derived morphology text
                (Task 4.4-e). When non-empty, an additional ``### Tissue
                Morphology (H&E)`` subsection is inserted between the
                topology section and the tool-recommendation listings,
                so the planner can fuse visual evidence with empirical
                topology + tool scoring. None / empty / whitespace-only
                input omits the subsection (backward compatible).

        Returns:
            Markdown string ready for user-message concatenation, or "".
            Returns the morphology subsection alone (with no scout header)
            if scout_report is missing but morphology_summary is provided —
            this guarantees the planner still sees morphology even when
            DataScout failed.
        """
        morph_block = ""
        if morphology_summary and morphology_summary.strip():
            morph_block = (
                "\n### Tissue Morphology (H&E, VLM-extracted)\n"
                f"{morphology_summary.strip()}\n"
                "Use this visual histology evidence alongside the "
                "topology label and Moran's I signals — when histology "
                "shows clear lamination / discrete patches / smooth "
                "gradients, weight that toward your tool choice.\n"
            )

        if scout_report is None:
            # Still surface morphology even without scout
            contract_block = self._format_tool_selection_contract_section(
                tool_selection_contract,
            )
            if morph_block or contract_block:
                return (
                    "## DATA SCOUT REPORT (partial — scout unavailable)\n"
                    + morph_block
                    + contract_block
                    + "\n"
                )
            return ""
        try:
            p = scout_report.profile
            t = scout_report.topology
            recs = scout_report.tool_recommendations
        except AttributeError:
            contract_block = self._format_tool_selection_contract_section(
                tool_selection_contract,
            )
            if morph_block:
                return (
                    "## DATA SCOUT REPORT (partial — scout malformed)\n"
                    + morph_block
                    + contract_block
                    + "\n"
                )
            if contract_block:
                return (
                    "## DATA SCOUT REPORT (partial — scout malformed)\n"
                    + contract_block
                    + "\n"
                )
            return ""

        lines = [
            "## DATA SCOUT REPORT (algorithm-driven data-feature analysis)",
            "The following is a deterministic data-feature-driven analysis of",
            "this dataset produced by DataScoutAgent BEFORE you plan. It gives",
            "you empirical ground truth about the data's topology and the",
            "best-fit tools per data-feature scoring.",
            "",
            "### Data Profile",
            f"- Scale: {p.n_obs} spots, {p.scale_bin} dataset "
            f"({p.sparsity_bin} sparsity, platform={p.platform_guess})",
            f"- Species: {p.species_guess}; spatial Moran's I top-20 range "
            f"[{p.morans_I_top20_min:.3f}, {p.morans_I_top20_max:.3f}] "
            f"(mean {p.morans_I_top20_mean:.3f})",
        ]
        if p.has_ground_truth:
            lines.append(
                f"- Ground truth present: "
                f"n_classes={p.ground_truth_n_classes}"
            )

        lines.extend([
            "",
            "### Tissue Topology (LLM-classified, temperature=0)",
            f"- Label: **{t.topology_label}** (confidence: {t.confidence})",
            f"- Reasoning: {t.reasoning}",
        ])

        # Task 4.4-e: morphology subsection between topology and tool recs
        if morph_block:
            # morph_block already starts with newline + ### header
            lines.append(morph_block.rstrip("\n"))

        for category, matches in recs.items():
            if not matches:
                continue
            lines.extend([
                "",
                f"### Top Tool Recommendations for {category}",
                f"(ranked by data-feature fit, max score = 7.0)",
            ])
            for i, m in enumerate(matches, 1):
                lines.append(
                    f"- #{i} **{m.tool_name}** (id={m.tool_id}) "
                    f"score={m.score:.2f}"
                )
                for r in m.rationale[:4]:
                    lines.append(f"    - {r}")
                if m.warnings:
                    for w in m.warnings[:2]:
                        lines.append(f"    - warning: {w}")

        lines.extend([
            "",
            "### How to use this report",
            "- The #1 recommendation is the algorithmically best-fit tool "
            "for this dataset's topology + scale + sparsity + platform.",
            f"- Default spatial-domain candidate pool size is "
            f"{self.spatial_domain_candidate_count}; include the top "
            "DataScout recommendations in selected_tools unless a hard "
            "requirement truly fails.",
            "- You MAY still propose a different tool if you have a "
            "scientific reason, but you MUST justify the deviation in "
            "your step's rationale field.",
            "- When scout's top 2-3 tools in a category are within ≤ 0.5 "
            "score of each other, RUN THEM IN PARALLEL (list all in "
            "selected_tools) and let downstream ARI/benchmark select the "
            "best — this is strictly safer than picking one blindly.",
            "- For DLPFC (layered topology), GraphST / STAGATE / Novae all "
            "score near-identically in scout; **run all three in parallel**. "
            "Empirically on sample 151673, STAGATE produces the highest ARI "
            "(~0.44), but individual samples vary — parallel execution is "
            "the robust choice.",
            "- For mouse_brain (discrete_patches), BANKSY and Novae are "
            "empirically equivalent (score 7.00); either is acceptable.",
            "",
        ])
        contract_block = self._format_tool_selection_contract_section(
            tool_selection_contract,
        )
        if contract_block:
            lines.append(contract_block.rstrip("\n"))

        return "\n".join(lines)

    @staticmethod
    def _format_tool_selection_contract_section(tool_selection_contract=None) -> str:
        if tool_selection_contract is None:
            return ""
        try:
            summary = tool_selection_contract.summary_for_planner(max_candidates=3)
        except Exception:
            return ""
        if not summary:
            return ""
        return (
            "\n## TOOL SELECTION REPORT (validated dry-run contract)\n"
            f"{summary}\n"
            "Use this as a bounded candidate-pool contract. It is not a "
            "tool execution result and must still pass plan review/gating.\n"
        )

    @staticmethod
    def _format_platform_context(platform_context) -> str:
        """Format PlatformContext as a prompt section for plan generation.

        Returns empty string if platform_context is None (Visium datasets).
        """
        if platform_context is None:
            return ""
        try:
            if hasattr(platform_context, "to_prompt_section"):
                return platform_context.to_prompt_section() + "\n\n"
            return ""
        except Exception:
            return ""

    def _fallback_plan(self, user_goal: str, scout_report=None) -> list[dict]:
        """Generate a fallback plan from predefined templates."""
        goal_lower = user_goal.lower()
        if "tumor" in goal_lower or "cancer" in goal_lower:
            plan_type = "tumor_microenvironment"
        elif "trajectory" in goal_lower or "velocity" in goal_lower:
            plan_type = "trajectory_analysis"
        else:
            plan_type = "full_spatial_analysis"

        template = PREDEFINED_PLANS[plan_type]
        out = []
        for i, s in enumerate(template):
            tools = []
            if s["skill_category"] == "spatial_domain_detection":
                tools = self._top_scout_tool_ids(
                    "spatial_domain_detection",
                    scout_report,
                    limit=self.spatial_domain_candidate_count,
                )
            if not tools:
                skill = self.skill_manager.get_skill_by_category(
                    s["skill_category"]
                )
                tools = (
                    self.skill_manager.extract_tools_from_skill(skill)
                    if skill else []
                )
            tools = [
                self._normalize_tool_id(t)
                for t in tools
                if self._normalize_tool_id(t)
            ]
            out.append({
                "step_number": i + 1,
                "name": s["scale_name"],
                "goal": s["scale_goal"],
                "skill_category": s["skill_category"],
                "tools": list(dict.fromkeys(tools)),
                "rationale": (
                    f"Standard step in {plan_type}; "
                    "tools filled from DataScout/skill fallback."
                ),
            }
            )
        return out

    def _top_scout_tool_ids(
        self,
        skill_category: str,
        scout_report=None,
        *,
        limit: int = 3,
    ) -> list[str]:
        """Return top DataScout tool ids that pass current hard requirements."""
        profile = self._scout_profile_dict(scout_report)
        recs = self._scout_tool_recommendations(scout_report, skill_category)
        out: list[str] = []
        for match in recs:
            tid = self._tool_id_from_match(match)
            if not tid:
                continue
            if profile:
                tool = self._lookup_tool(tid)
                if tool:
                    try:
                        passes, _ = self.tool_selector._passes_hard_requirements(
                            tool, profile,
                        )
                    except Exception:
                        passes = True
                    if not passes:
                        continue
            out.append(tid)
            if len(out) >= limit:
                break
        return list(dict.fromkeys(out))
