"""H&E Tissue Morphology Analyzer — VLM-based tissue structure understanding.

This is the core differentiator from CellVoyager: using Vision LLM to
interpret H&E histology images and generate morphology-guided hypotheses
for spatial transcriptomics analysis.

Phase 0 validated that Claude Sonnet 4.6 achieves 53% structure hit rate
with tissue context (vs 20% blind), sufficient for hypothesis generation.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from .utils import load_image_base64, parse_vlm_json

# Load env at import time
_project_root = Path(__file__).resolve().parents[3]
load_dotenv(_project_root / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]


class TissueMorphologyAnalyzer:
    """Analyze H&E tissue images using VLM to extract morphological structure.

    Requires tissue_context (Phase 0 proved blind mode unreliable).
    Images auto-compressed to stay under API base64 limit.
    Prompts loaded from tissue_aware/prompts/ for easy iteration.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str = "claude-sonnet-4-6",
        prompt_dir: str | None = None,
    ):
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self._base_url = base_url or os.environ.get("ANTHROPIC_BASE_URL")
        self._model = model
        self._prompt_dir = Path(prompt_dir) if prompt_dir else (
            Path(__file__).resolve().parent / "prompts"
        )
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from anthropic import Anthropic
            kwargs = {"api_key": self._api_key}
            if self._base_url:
                kwargs["base_url"] = self._base_url
            self._client = Anthropic(**kwargs)
        return self._client

    def _load_prompt(self, name: str) -> str:
        path = self._prompt_dir / name
        return path.read_text(encoding="utf-8")

    def _call_vlm(self, image_b64: str, media_type: str, prompt: str) -> str:
        response = self.client.messages.create(
            model=self._model,
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_b64,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }],
        )
        return response.content[0].text

    def _call_vlm_two_images(
        self, img1_b64: str, img1_type: str,
        img2_b64: str, img2_type: str, prompt: str,
    ) -> str:
        response = self.client.messages.create(
            model=self._model,
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": img1_type, "data": img1_b64},
                    },
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": img2_type, "data": img2_b64},
                    },
                    {"type": "text", "text": prompt},
                ],
            }],
        )
        return response.content[0].text

    # ── Public API ────────────────────────────────────────────────────

    def analyze_tissue(
        self,
        he_image_path: str,
        tissue_context: str,
        additional_context: str = "",
    ) -> dict:
        """Analyze H&E image and return structured morphology description.

        Args:
            he_image_path: Path to H&E image file.
            tissue_context: Tissue type, e.g. "Human dorsolateral prefrontal cortex (DLPFC)".
            additional_context: Optional extra background (paper summary, etc.).

        Returns:
            Dict with tissue_type, regions, spatial_relationships,
            notable_features, hypothesis_seeds, raw_response.
        """
        if not Path(he_image_path).exists():
            raise FileNotFoundError(f"H&E image not found: {he_image_path}")

        image_b64, media_type = load_image_base64(he_image_path)

        template = self._load_prompt("morphology_analysis.txt")
        prompt = template.format(
            tissue_context=tissue_context,
            additional_context=additional_context,
        )

        raw = self._call_vlm(image_b64, media_type, prompt)
        result = parse_vlm_json(raw)
        result["raw_response"] = raw
        return result

    def analyze_overlay(
        self,
        he_image_path: str,
        spatial_plot_path: str,
        tissue_context: str,
        gene_name: str = "",
        analysis_context: str = "",
    ) -> dict:
        """Joint analysis of H&E image and spatial expression plot.

        Used during execution phase when the Agent generates spatial
        visualizations that need morphology-aware interpretation.

        Args:
            he_image_path: Path to H&E image.
            spatial_plot_path: Path to Agent-generated spatial plot.
            tissue_context: Tissue type description.
            gene_name: Gene or metric being visualized.
            analysis_context: Current analysis step context.

        Returns:
            Dict with interpretation, spatial_consistency, suggestions.
        """
        for p in (he_image_path, spatial_plot_path):
            if not Path(p).exists():
                raise FileNotFoundError(f"Image not found: {p}")

        he_b64, he_type = load_image_base64(he_image_path)
        plot_b64, plot_type = load_image_base64(spatial_plot_path)

        template = self._load_prompt("overlay_analysis.txt")
        prompt = template.format(
            tissue_context=tissue_context,
            gene_name=gene_name or "(not specified)",
            analysis_context=analysis_context or "(general spatial analysis)",
        )

        raw = self._call_vlm_two_images(he_b64, he_type, plot_b64, plot_type, prompt)
        result = parse_vlm_json(raw)
        result["raw_response"] = raw
        return result

    def get_hypothesis_seeds(self, morphology_result: dict) -> list[str]:
        """Extract hypothesis seed list from a morphology analysis result."""
        return morphology_result.get("hypothesis_seeds", [])

    def get_region_summary(self, morphology_result: dict) -> str:
        """Format morphology result as text summary for prompt injection.

        Returns a human-readable summary suitable for injecting into
        HypothesisGenerator prompts as additional context.
        """
        tissue = morphology_result.get("tissue_type", "Unknown tissue")
        regions = morphology_result.get("regions", [])
        relationships = morphology_result.get("spatial_relationships", "")
        features = morphology_result.get("notable_features", [])

        lines = [f"Tissue type: {tissue}"]
        if regions:
            lines.append(f"Identified {len(regions)} morphological regions:")
            for r in regions:
                name = r.get("name", "?")
                desc = r.get("description", "")
                frac = r.get("estimated_area_fraction", 0)
                # Truncate long descriptions
                if len(desc) > 120:
                    desc = desc[:117] + "..."
                lines.append(f"  - {name}: {desc} (~{frac:.0%} area)")
        if relationships:
            lines.append(f"Spatial organization: {relationships[:200]}")
        if features:
            lines.append(f"Notable features: {', '.join(features[:5])}")
        return "\n".join(lines)
