"""InterpreterAgent: figure interpretation and result summarization.

Adapted from SpatialAgent's interpretation.py (2-level cell type annotation,
figure interpretation via VLM) integrated with SpatialExplorer's litellm routing.
"""
from __future__ import annotations

import os


def _build_interpretation_prompt(
    code_output: str, analysis_context: str = "", result_artifacts: str = ""
) -> str:
    """Build the result-interpretation LLM prompt.

    ``code_output`` (stdout) is head-capped at 2000 chars as before, but
    ``result_artifacts`` (the structured result-file excerpt) is a SEPARATE section
    with its own budget so it is never sliced off by the stdout cap. This fixes the
    systemic double-truncation root cause (OPT-8②/OPT-9/OPT-13 + cell_type): the
    interpreter now actually receives the real result-file numbers.
    """
    artifacts_block = ""
    if result_artifacts and result_artifacts.strip():
        artifacts_block = (
            "\n\n=== ACTUAL RESULT-FILE CONTENTS (name the specific top "
            "genes / pathways / pairs below in your interpretation) ===\n"
            + result_artifacts[:6000]  # own generous budget, independent of stdout [:2000]
        )
    if code_output and code_output.strip():
        return (
            "You are a spatial transcriptomics expert. "
            "All output MUST be in English.\n\n"
            "Interpret ONLY what is explicitly present in the code execution "
            "output and result-file contents below. DO NOT speculate, infer, or "
            "fabricate findings beyond what they directly show.\n\n"
            f"Analysis context: {analysis_context}\n\n"
            f"Code execution output:\n{code_output[:2000]}{artifacts_block}\n\n"
            "Report (evidence-based only):\n"
            "1. What was actually computed — cite specific numbers, column names, "
            "   or printed values from the output / result files\n"
            "2. What the results reveal biologically — only where output provides "
            "   sufficient data; say 'insufficient output' otherwise\n"
            "3. What follow-up analysis the results suggest\n\n"
            "If the output is empty, incomplete, or shows an error, "
            "state that explicitly — do NOT invent findings."
        )
    return (
        "You are a spatial transcriptomics expert. "
        "All output MUST be in English.\n\n"
        "No code execution stdout is available for this step; rely on the "
        "result-file contents below if present.\n\n"
        f"Analysis context: {analysis_context}{artifacts_block}\n\n"
        "State clearly what was captured; if nothing, explain what output would "
        "normally be expected from this type of analysis. Do NOT invent findings."
    )


class InterpreterAgent:
    """Interprets analysis results using VLM and biological knowledge.

    Usage::

        interp = InterpreterAgent()
        summary = interp.interpret_results(code_output, context)
        annotation = interp.annotate_cell_types(adata_summary, markers, tissue_type)
    """

    def __init__(self, ontology: dict | None = None):
        if ontology is None:
            from spatial_explorer.knowledge import load_ontology
            ontology = load_ontology()
        self.ontology = ontology

    def interpret_figure(
        self, image_path: str, analysis_context: str = ""
    ) -> str:
        """Interpret a figure using VLM (vision-language model).

        Args:
            image_path: Path to the figure image file.
            analysis_context: Text context about what the figure shows.

        Returns:
            Natural language interpretation of the figure.
        """
        if not os.path.exists(image_path):
            return f"Figure not found: {image_path}"

        try:
            import litellm
            import base64

            with open(image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode("utf-8")

            # Determine media type
            ext = os.path.splitext(image_path)[1].lower()
            media_type = {"png": "image/png", "jpg": "image/jpeg",
                          "jpeg": "image/jpeg"}.get(ext.lstrip("."), "image/png")

            model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
            prompt = (
                "You are a spatial transcriptomics expert. All output MUST be in English. "
                "Interpret this figure.\n\n"
                f"Context: {analysis_context}\n\n"
                "Describe:\n"
                "1. What the figure shows (plot type, axes, patterns)\n"
                "2. Key biological observations\n"
                "3. Whether results are consistent with expected biology\n"
                "Keep your response concise (3-5 sentences)."
            )

            from spatial_explorer.agents.llm_utils import _completion_with_retry
            resp = _completion_with_retry(
                model=model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {
                            "url": f"data:{media_type};base64,{img_b64}"}},
                        {"type": "text", "text": prompt},
                    ],
                }],
                max_tokens=2000,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            return f"Figure interpretation failed: {e}"

    def interpret_results(
        self, code_output: str, analysis_context: str = "", result_artifacts: str = ""
    ) -> str:
        """Interpret code execution output using LLM.

        Args:
            code_output: Text output from code execution (this step only).
            analysis_context: Context about what analysis was run.
            result_artifacts: Structured excerpt from the step's result files
                (CSV/JSON). Included as a separate, un-truncated prompt section so
                the real numbers are never sliced off by the stdout cap.

        Returns:
            Evidence-grounded biological interpretation of the results.
        """
        try:
            import litellm

            model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

            prompt = _build_interpretation_prompt(
                code_output, analysis_context, result_artifacts
            )

            from spatial_explorer.agents.llm_utils import _completion_with_retry
            resp = _completion_with_retry(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            return f"Result interpretation failed: {e}"

    def annotate_cell_types(
        self,
        marker_genes: dict[str, list[str]],
        tissue_type: str = "",
    ) -> dict:
        """Annotate cell types using hierarchical ontology (SpatialAgent 2-level pattern).

        Args:
            marker_genes: Dict mapping cluster label -> list of marker genes.
            tissue_type: Tissue type for context-aware annotation.

        Returns:
            Dict with level1 (broad) and level2 (specific) annotations per cluster.
        """
        categories = self.ontology.get("categories", {})
        profiles = self.ontology.get("tissue_profiles", {})

        # Get expected types for this tissue
        tissue_key = tissue_type.lower().replace(" ", "_").replace("-", "_")
        aliases = {"dlpfc": "brain", "cortex": "brain", "breast_cancer": "breast",
                   "idc": "breast", "mouse_brain": "brain"}
        tissue_key = aliases.get(tissue_key, tissue_key)
        profile = profiles.get(tissue_key, {})
        expected = set(profile.get("expected_types", []))

        annotations = {}
        for cluster, markers in marker_genes.items():
            markers_set = set(m.upper() for m in markers)

            # Level 1: broad category — check both top-level and subtype markers
            level1_scores = {}
            for cat_name, cat_info in categories.items():
                cat_markers = set(m.upper() for m in cat_info.get("markers", []))
                # Also collect all subtype markers for this category
                all_cat_markers = set(cat_markers)
                for sub_info in cat_info.get("subtypes", {}).values():
                    all_cat_markers.update(m.upper() for m in sub_info.get("markers", []))
                overlap = markers_set & all_cat_markers
                if not overlap:
                    continue  # require at least one actual marker match
                score = len(overlap)
                # Extra weight for top-level marker hits
                top_overlap = markers_set & cat_markers
                score += len(top_overlap) * 0.5
                # Boost expected types for this tissue
                if cat_name in expected:
                    score += 0.5
                level1_scores[cat_name] = score

            if not level1_scores:
                annotations[cluster] = {
                    "level1": "Unknown",
                    "level2": "Unknown",
                    "confidence": 0.0,
                    "matched_markers": [],
                }
                continue

            best_l1 = max(level1_scores, key=level1_scores.get)

            # Level 2: specific subtype
            subtypes = categories[best_l1].get("subtypes", {})
            level2_scores = {}
            for sub_name, sub_info in subtypes.items():
                sub_markers = set(m.upper() for m in sub_info.get("markers", []))
                overlap = markers_set & sub_markers
                if overlap:
                    level2_scores[sub_name] = len(overlap)

            best_l2 = max(level2_scores, key=level2_scores.get) if level2_scores else best_l1
            best_l2_score = max(level2_scores.values()) if level2_scores else 0

            # Confidence based on marker overlap (top-level + subtypes)
            cat_markers_all = set(m.upper() for m in categories[best_l1].get("markers", []))
            for sub_info in categories[best_l1].get("subtypes", {}).values():
                cat_markers_all.update(m.upper() for m in sub_info.get("markers", []))
            all_overlap = markers_set & cat_markers_all
            confidence = min(1.0, len(all_overlap) / max(len(cat_markers_all), 1))

            annotations[cluster] = {
                "level1": best_l1,
                "level2": best_l2,
                "confidence": round(confidence, 2),
                "matched_markers": sorted(all_overlap),
                "l1_score": level1_scores[best_l1],
                "l2_score": best_l2_score,
            }

        return annotations
