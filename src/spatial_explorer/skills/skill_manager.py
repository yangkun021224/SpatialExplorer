"""SkillManager: selects and formats analysis skill templates.

Adapted from SpatialAgent's SkillManager (LLM-based classification) merged with
BiOmics's predefined_plans concept. Each skill is a structured .md template that
guides the agent through a specific analysis workflow.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field


@dataclass
class Skill:
    """A structured analysis skill template."""
    name: str
    category: str
    tools: list[str]
    filepath: str
    overview: str = ""
    workflow_steps: list[str] = field(default_factory=list)
    key_considerations: list[str] = field(default_factory=list)
    raw_content: str = ""


# Keyword → category mapping for rule-based skill selection
_KEYWORD_MAP = {
    # Spatial domain detection
    "spatial domain": "spatial_domain_detection",
    "spatial clustering": "spatial_domain_detection",
    "tissue region": "spatial_domain_detection",
    "domain detection": "spatial_domain_detection",
    "leiden": "spatial_domain_detection",
    "banksy": "spatial_domain_detection",
    "bayesspace": "spatial_domain_detection",
    # Cell type annotation
    "cell type": "cell_type_annotation",
    "annotation": "cell_type_annotation",
    "celltypist": "cell_type_annotation",
    "cell identity": "cell_type_annotation",
    # Cell communication
    "ligand receptor": "cell_communication",
    "cell communication": "cell_communication",
    "cell interaction": "cell_communication",
    "cellchat": "cell_communication",
    "commot": "cell_communication",
    # Deconvolution
    "deconvolution": "deconvolution",
    "cell2location": "deconvolution",
    "tangram": "deconvolution",
    "cell proportion": "deconvolution",
    # Trajectory
    "trajectory": "trajectory_inference",
    "pseudotime": "trajectory_inference",
    "velocity": "trajectory_inference",
    "lineage": "trajectory_inference",
    "differentiation": "trajectory_inference",
    # Gene imputation
    "imputation": "gene_imputation",
    "impute": "gene_imputation",
    "predict expression": "gene_imputation",
    # Spatially variable genes
    "spatially variable": "spatial_variable_genes",
    "moran": "spatial_variable_genes",
    "spatial autocorrelation": "spatial_variable_genes",
    "svg": "spatial_variable_genes",
    # Batch integration
    "batch": "batch_integration",
    "integration": "batch_integration",
    "scanorama": "batch_integration",
    "harmony": "batch_integration",
    # DE
    "differential expression": "differential_expression",
    "de analysis": "differential_expression",
    "marker gene": "differential_expression",
    "rank_genes_groups": "differential_expression",
    # GRN
    "regulatory network": "gene_regulatory_network",
    "transcription factor": "gene_regulatory_network",
    "scenic": "gene_regulatory_network",
    "regulon": "gene_regulatory_network",
    # Niche
    "niche": "niche_analysis",
    "neighborhood enrichment": "niche_analysis",
    "co-occurrence": "niche_analysis",
    "microenvironment": "tissue_microenvironment",
    # 3D alignment
    "3d alignment": "3d_alignment",
    "section alignment": "3d_alignment",
    "stalign": "3d_alignment",
    "paste": "3d_alignment",
    # CNV
    "cnv": "cnv_inference",
    "copy number": "cnv_inference",
    "infercnv": "cnv_inference",
    "subclone": "cnv_inference",
    # Morphology
    "morphology": "morphology_analysis",
    "h&e": "morphology_analysis",
    "histology": "morphology_analysis",
    "segmentation": "cell_segmentation",
    "cell boundary": "cell_segmentation",
    # Report
    "report": "report_generation",
    "summary": "report_generation",
    "summarize": "report_generation",
    # Pathway
    "pathway": "pathway_enrichment",
    "enrichment": "pathway_enrichment",
    "gsea": "pathway_enrichment",
    "gene ontology": "pathway_enrichment",
    # Gradient
    "gradient": "spatial_gradient",
    "spatial pattern": "spatial_gradient",
    # Multi-sample
    "multi-sample": "multi_sample_comparison",
    "comparison": "multi_sample_comparison",
    "condition": "multi_sample_comparison",
    # Tissue microenvironment
    "tme": "tissue_microenvironment",
    "tumor microenvironment": "tissue_microenvironment",
    "immune infiltration": "tissue_microenvironment",
}


class SkillManager:
    """Manages skill templates and selects appropriate skills for analysis tasks.

    Usage::

        sm = SkillManager()
        skill = sm.select_skill("identify spatial domains in DLPFC tissue")
        guidance = sm.format_skill_guidance(skill)
        tools = sm.extract_tools_from_skill(skill)
    """

    def __init__(self, template_dir: str | None = None):
        self.template_dir = template_dir or os.path.join(
            os.path.dirname(__file__), "templates"
        )
        self._skills: dict[str, Skill] = {}
        self._load_templates()

    def _load_templates(self) -> None:
        """Load all .md skill templates from the template directory."""
        if not os.path.isdir(self.template_dir):
            return
        for fname in sorted(os.listdir(self.template_dir)):
            if not fname.endswith(".md"):
                continue
            filepath = os.path.join(self.template_dir, fname)
            with open(filepath, encoding="utf-8") as f:
                content = f.read()
            skill = self._parse_template(content, filepath)
            if skill:
                self._skills[skill.category] = skill

    def _parse_template(self, content: str, filepath: str) -> Skill | None:
        """Parse a skill template .md file with YAML frontmatter."""
        # Extract YAML frontmatter
        fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
        if not fm_match:
            return None
        frontmatter = fm_match.group(1)
        body = content[fm_match.end():]

        # Parse frontmatter (simple key: value parsing, no PyYAML dependency)
        name = ""
        category = ""
        tools = []
        for line in frontmatter.strip().split("\n"):
            line = line.strip()
            if line.startswith("name:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("category:"):
                category = line.split(":", 1)[1].strip()
            elif line.startswith("tools:"):
                tools_str = line.split(":", 1)[1].strip()
                # Parse [tool1, tool2, ...]
                tools_str = tools_str.strip("[]")
                tools = [t.strip() for t in tools_str.split(",") if t.strip()]

        if not name or not category:
            return None

        # Extract sections from body
        overview = ""
        workflow_steps = []
        considerations = []

        sections = re.split(r"\n## ", body)
        for section in sections:
            lower = section.lower()
            if lower.startswith("overview"):
                overview = section.split("\n", 1)[1].strip() if "\n" in section else ""
            elif lower.startswith("workflow"):
                steps = re.findall(r"\d+\.\s+\*\*(.+?)\*\*\s*—\s*(.+)", section)
                workflow_steps = [f"{name}: {desc}" for name, desc in steps]
            elif lower.startswith("key considerations"):
                considerations = re.findall(r"- (.+)", section)

        return Skill(
            name=name,
            category=category,
            tools=tools,
            filepath=filepath,
            overview=overview,
            workflow_steps=workflow_steps,
            key_considerations=considerations,
            raw_content=body,
        )

    def select_skill(self, task_description: str) -> Skill | None:
        """Select the best skill for a task description using keyword matching.

        Falls back to LLM-based selection if no keyword match is found and
        litellm is available.
        """
        task_lower = task_description.lower()

        # Rule-based: find best keyword match
        best_category = None
        best_score = 0
        for keyword, category in _KEYWORD_MAP.items():
            if keyword in task_lower:
                score = len(keyword)  # longer match = more specific
                if score > best_score:
                    best_score = score
                    best_category = category

        if best_category and best_category in self._skills:
            return self._skills[best_category]

        # LLM fallback
        return self._llm_select_skill(task_description)

    def _llm_select_skill(self, task_description: str) -> Skill | None:
        """Use LLM to select the best skill (fallback when rules don't match)."""
        try:
            import litellm
        except ImportError:
            return None

        categories = list(self._skills.keys())
        if not categories:
            return None

        descriptions = []
        for cat in categories:
            skill = self._skills[cat]
            descriptions.append(f"- {cat}: {skill.name} — {skill.overview[:100]}")

        prompt = (
            f"Given this spatial transcriptomics analysis task:\n"
            f"\"{task_description}\"\n\n"
            f"Which analysis category best matches? Choose exactly one:\n"
            + "\n".join(descriptions) + "\n\n"
            f"Reply with ONLY the category name (e.g., spatial_domain_detection)."
        )

        try:
            from spatial_explorer.agents.llm_utils import _completion_with_retry
            model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
            resp = _completion_with_retry(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1500,
                temperature=0,
            )
            chosen = resp.choices[0].message.content.strip().lower()
            # Find matching category
            for cat in categories:
                if cat in chosen:
                    return self._skills[cat]
        except Exception:
            pass

        return None

    def format_skill_guidance(self, skill: Skill) -> str:
        """Format a skill into prompt context for the agent."""
        parts = [
            f"## Recommended Analysis Skill: {skill.name}",
            "",
            skill.overview,
            "",
            "### Workflow Steps",
        ]
        for i, step in enumerate(skill.workflow_steps, 1):
            parts.append(f"{i}. {step}")

        if skill.key_considerations:
            parts.append("")
            parts.append("### Key Considerations")
            for note in skill.key_considerations:
                parts.append(f"- {note}")

        parts.append("")
        parts.append(f"### Recommended Tools: {', '.join(skill.tools)}")
        return "\n".join(parts)

    def extract_tools_from_skill(self, skill: Skill) -> list[str]:
        """Return tool IDs referenced in the skill's workflow."""
        return list(skill.tools)

    def list_skills(self) -> list[Skill]:
        """Return all available skills."""
        return list(self._skills.values())

    def get_skill_by_category(self, category: str) -> Skill | None:
        """Get a skill by its category name."""
        return self._skills.get(category)
