"""Multi-scale spatial analysis planner.

Core differentiator from CellVoyager's flat planning:
  CellVoyager: [analysis1, analysis2, ...] — independent
  SpatialExplorer: Scale1 → Scale2 → Scale3 → Scale4 — each layer depends on previous

The 4 scales:
  1. Global spatial domain discovery (validate against H&E morphology)
  2. Intra-domain characterization (gene signatures, cell types)
  3. Inter-domain communication (nhood enrichment, ligand-receptor)
  4. Tissue-wide integration (spatial gradients, Moran's I)
"""
from __future__ import annotations


class SpatialScale:
    """Definition of a single analysis scale."""

    def __init__(self, name: str, goal: str, methods: list[str],
                 depends_on: str, prompt_context: str):
        self.name = name
        self.goal = goal
        self.methods = methods
        self.depends_on = depends_on
        self.prompt_context = prompt_context


class MultiScaleSpatialPlanner:
    """Generate a 4-layer spatial analysis plan from morphology results.

    Usage::

        planner = MultiScaleSpatialPlanner()
        scales = planner.generate_plan(morphology_result, adata_summary, paper_context)
        for scale in scales:
            hypothesis = generator.generate_idea(..., spatial_context=scale.prompt_context)
    """

    def generate_plan(
        self,
        morphology_result: dict,
        adata_summary: str = "",
        paper_context: str = "",
    ) -> list[SpatialScale]:
        """Generate 4 analysis scales from morphology analysis output."""
        regions = morphology_result.get("regions", [])
        tissue_type = morphology_result.get("tissue_type", "unknown")
        hypothesis_seeds = morphology_result.get("hypothesis_seeds", [])
        region_summary = self._format_regions(regions)

        scales = [
            SpatialScale(
                name="scale_1_spatial_domains",
                goal=(
                    f"Discover spatial domains in {tissue_type} tissue and validate "
                    f"alignment with H&E-identified morphological regions"
                ),
                methods=[
                    "sq.gr.spatial_neighbors", "sc.tl.leiden",
                    "sq.pl.spatial_scatter", "sc.pl.spatial",
                ],
                depends_on="morphology_analysis",
                prompt_context=self._build_scale1_context(
                    region_summary, hypothesis_seeds,
                ),
            ),
            SpatialScale(
                name="scale_2_domain_characterization",
                goal=(
                    "Characterize gene expression signatures and cell type "
                    "composition within each spatial domain"
                ),
                methods=[
                    "sc.tl.rank_genes_groups",
                    "sc.pl.rank_genes_groups_dotplot",
                    "sc.tl.score_genes",
                ],
                depends_on="scale_1_spatial_domains",
                prompt_context=self._build_scale2_context(region_summary),
            ),
            SpatialScale(
                name="scale_3_inter_domain_communication",
                goal=(
                    "Analyze spatial communication and interactions between "
                    "adjacent tissue domains"
                ),
                methods=[
                    "sq.gr.nhood_enrichment", "sq.gr.co_occurrence",
                    "sq.gr.ligrec", "sq.pl.nhood_enrichment",
                ],
                depends_on="scale_1 + scale_2",
                prompt_context=self._build_scale3_context(region_summary),
            ),
            SpatialScale(
                name="scale_4_tissue_integration",
                goal=(
                    "Identify tissue-wide spatial gradients and integrate "
                    "findings into a coherent spatial biology narrative"
                ),
                methods=[
                    "sq.gr.spatial_autocorr", "sc.pl.spatial",
                    "custom gradient analysis",
                ],
                depends_on="all previous scales",
                prompt_context=self._build_scale4_context(
                    tissue_type, region_summary,
                ),
            ),
        ]
        return scales

    # ── Context updater ──────────────────────────────────────────────

    def update_scale_context(
        self, scale: SpatialScale, previous_findings: str,
    ) -> None:
        """Prepend previous scale findings to the next scale's context."""
        scale.prompt_context = (
            f"## Previous analysis findings\n{previous_findings}\n\n"
            + scale.prompt_context
        )

    # ── Internal helpers ─────────────────────────────────────────────

    def _format_regions(self, regions: list[dict]) -> str:
        """Format region list as readable text."""
        if not regions:
            return "(no regions identified)"
        lines = []
        for r in regions:
            name = r.get("name", "?")
            desc = r.get("description", "")
            frac = r.get("estimated_area_fraction", 0)
            if len(desc) > 120:
                desc = desc[:117] + "..."
            lines.append(f"- {name}: {desc} (~{frac:.0%} area)")
        return "\n".join(lines)

    def _build_scale1_context(
        self, region_summary: str, hypothesis_seeds: list[str],
    ) -> str:
        parts = [
            "## Scale 1: Spatial Domain Discovery",
            "",
            "### H&E Morphological Regions (from VLM analysis)",
            region_summary,
            "",
            "### Task",
            "1. Run spatial-aware clustering (sq.gr.spatial_neighbors + sc.tl.leiden)",
            "2. Visualize clusters with sc.pl.spatial and compare to the H&E regions above",
            "3. Assess whether transcriptomic spatial domains align with morphological regions",
            "4. Report which clusters correspond to which morphological regions",
        ]
        if hypothesis_seeds:
            parts.append("")
            parts.append("### Morphology-based hypothesis seeds (for reference)")
            for i, seed in enumerate(hypothesis_seeds, 1):
                parts.append(f"  {i}. {seed}")
        return "\n".join(parts)

    def _build_scale2_context(self, region_summary: str) -> str:
        return "\n".join([
            "## Scale 2: Domain Characterization",
            "",
            "### Known morphological regions",
            region_summary,
            "",
            "### Task",
            "1. Run differential expression between spatial domains "
            "(sc.tl.rank_genes_groups with the spatial cluster labels)",
            "2. Identify marker genes for each domain",
            "3. Visualize top markers with dotplot or spatial plots",
            "4. Interpret whether the molecular signatures match the expected "
            "morphological identity of each region",
        ])

    def _build_scale3_context(self, region_summary: str) -> str:
        return "\n".join([
            "## Scale 3: Inter-Domain Communication",
            "",
            "### Known morphological regions",
            region_summary,
            "",
            "### Task",
            "1. Run neighborhood enrichment analysis (sq.gr.nhood_enrichment) "
            "to identify which domains preferentially neighbor each other",
            "2. Run co-occurrence analysis (sq.gr.co_occurrence) for spatial "
            "co-localization patterns",
            "3. If applicable, run ligand-receptor analysis (sq.gr.ligrec) "
            "between adjacent domains to identify signaling at boundaries",
            "4. Interpret the biological significance of inter-domain interactions",
        ])

    def _build_scale4_context(
        self, tissue_type: str, region_summary: str,
    ) -> str:
        return "\n".join([
            "## Scale 4: Tissue-Wide Integration",
            "",
            f"### Tissue type: {tissue_type}",
            "",
            "### Known morphological regions",
            region_summary,
            "",
            "### Task",
            "1. Run spatial autocorrelation (sq.gr.spatial_autocorr with "
            "mode='moran') to find spatially variable genes across the "
            "entire tissue",
            "2. Visualize top spatially variable genes on the tissue",
            "3. Look for expression gradients that span multiple domains",
            "4. Integrate all findings from Scales 1-3 into a coherent "
            "narrative about the spatial biology of this tissue",
        ])
