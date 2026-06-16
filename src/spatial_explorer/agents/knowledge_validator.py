"""KnowledgeValidator: validates biological findings against known biology.

Uses cell_type_ontology.json and optional LLM-based plausibility checks to
verify that analysis findings are biologically sound.
"""
from __future__ import annotations

import os


class KnowledgeValidator:
    """Validates analysis findings against biological knowledge.

    Usage::

        kv = KnowledgeValidator()
        result = kv.validate_markers({"cluster_0": ["MBP", "MOG"]}, tissue_type="brain")
        expected = kv.get_expected_cell_types("brain")
    """

    def __init__(self, ontology: dict | None = None):
        if ontology is None:
            from spatial_explorer.knowledge import load_ontology
            ontology = load_ontology()
        self.ontology = ontology

    def validate_markers(
        self, markers: dict[str, list[str]], tissue_type: str = ""
    ) -> dict:
        """Check if identified markers match known cell type markers.

        Args:
            markers: Dict mapping cluster/domain label -> list of marker genes.
            tissue_type: Tissue type for context-aware validation.

        Returns:
            Dict with validation results per cluster.
        """
        categories = self.ontology.get("categories", {})

        # Build flat marker -> cell type index
        marker_index: dict[str, list[str]] = {}
        for cat_name, cat_info in categories.items():
            for m in cat_info.get("markers", []):
                marker_index.setdefault(m.upper(), []).append(cat_name)
            for sub_name, sub_info in cat_info.get("subtypes", {}).items():
                for m in sub_info.get("markers", []):
                    marker_index.setdefault(m.upper(), []).append(f"{cat_name}/{sub_name}")

        results = {}
        for cluster, gene_list in markers.items():
            matched = {}
            unmatched = []
            for gene in gene_list:
                gene_upper = gene.upper()
                if gene_upper in marker_index:
                    matched[gene] = marker_index[gene_upper]
                else:
                    unmatched.append(gene)

            # Determine most likely cell type
            type_counts: dict[str, int] = {}
            for gene, types in matched.items():
                for t in types:
                    broad = t.split("/")[0]
                    type_counts[broad] = type_counts.get(broad, 0) + 1

            best_type = max(type_counts, key=type_counts.get) if type_counts else "Unknown"

            results[cluster] = {
                "predicted_type": best_type,
                "matched_markers": matched,
                "unmatched_markers": unmatched,
                "match_ratio": len(matched) / max(len(gene_list), 1),
                "type_scores": type_counts,
            }

        return results

    def validate_findings(
        self, findings: list[str], tissue_context: str = "", code_output: str = ""
    ) -> dict:
        """Evidence-grounded biological validation of analysis findings.

        Args:
            findings: List of goal statements / finding claims to check.
            tissue_context: Tissue type and analysis context.
            code_output: Actual code execution output — used as ground truth.
                         If empty, falls back to plausibility-only assessment.

        Returns:
            Dict with validation results.
        """
        try:
            import litellm
        except ImportError:
            return {
                "validated": False,
                "reason": "litellm not available for LLM-based validation",
                "findings": findings,
            }

        findings_text = "\n".join(f"- {f}" for f in findings)

        if code_output and code_output.strip():
            # Evidence-grounded mode — assess only what the output proves
            prompt = (
                "You are a spatial transcriptomics biology expert. "
                "All output MUST be in English.\n\n"
                "Your task: determine whether the code execution output below "
                "provides concrete evidence that each analysis goal was accomplished.\n\n"
                "DO NOT speculate. DO NOT infer intent. "
                "Base ALL assessments strictly on what the output explicitly shows.\n\n"
                f"Tissue context: {tissue_context}\n\n"
                f"Code execution output:\n{code_output[:2000]}\n\n"
                f"Analysis goals to verify:\n{findings_text}\n\n"
                "For each goal, respond with ONE of:\n"
                "[CONFIRMED] — explicit evidence in the output proves this was done\n"
                "[EVIDENCE_MISSING] — output exists but does not demonstrate this goal\n"
                "[NOT_RUN] — no output for this step at all\n\n"
                "Format: one line per goal — [STATUS] goal — what the output actually shows"
            )
        else:
            # Fallback: plausibility-only when no code output available
            prompt = (
                "You are a spatial transcriptomics biology expert. "
                "All output MUST be in English. "
                "No code execution output is available. "
                "Evaluate only the biological plausibility of the stated goals.\n\n"
                f"Tissue context: {tissue_context}\n\n"
                f"Analysis goals:\n{findings_text}\n\n"
                "For each goal respond with: [PLAUSIBLE] or [QUESTIONABLE] — brief reason."
            )

        try:
            from spatial_explorer.agents.llm_utils import _completion_with_retry
            model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
            resp = _completion_with_retry(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0,
            )
            return {
                "validated": True,
                "assessment": resp.choices[0].message.content.strip(),
                "findings_count": len(findings),
                "evidence_grounded": bool(code_output and code_output.strip()),
            }
        except Exception as e:
            return {
                "validated": False,
                "reason": str(e),
                "findings": findings,
            }

    def get_expected_cell_types(self, tissue_type: str) -> list[str]:
        """Return expected cell types for a tissue type from ontology."""
        from spatial_explorer.knowledge import get_tissue_markers
        info = get_tissue_markers(tissue_type)
        return info.get("expected_types", [])

    def get_tissue_profile(self, tissue_type: str) -> dict:
        """Return full tissue profile including markers and special annotations."""
        from spatial_explorer.knowledge import get_tissue_markers
        return get_tissue_markers(tissue_type)
