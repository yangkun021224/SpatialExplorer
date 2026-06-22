"""TopologyClassifier: LLM-based tissue topology inference from DataProfile.

Infers one of four spatial topology categories:
- discrete_patches: Anatomically distinct regions (brain nuclei, tumor vs stroma)
- continuous_gradient: Smooth expression gradients (development, gut crypt-villus)
- layered: Ordered strata (cortical layers, skin epidermis)
- mixed: Multiple structures coexisting (tumor microenvironment)

Uses llm_call_json with temperature=0 for reproducibility. Consumed by
ToolMatcher (Task 3.3) and DataScoutAgent (Task 3.4) downstream.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from spatial_explorer.data_scout.topology_result import (
    TopologyResult,
    VALID_TOPOLOGIES,
)

if TYPE_CHECKING:
    from spatial_explorer.data_scout.data_profile import DataProfile


SYSTEM_PROMPT = """You are a spatial transcriptomics topology classifier.

Given a structured DataProfile of a spatial transcriptomics dataset, classify
its tissue topology into exactly ONE of four categories:

1. **discrete_patches**: Tissue has anatomically distinct, sharp-bordered regions.
   - Examples: mouse brain (hippocampus vs cortex vs thalamus), tumor vs stroma
   - Moran's I signature: TOP genes have very high Moran's I (>0.5), tight range
   - Gene pattern: Region-specific markers dominate (Hpca for hippocampus, etc.)

2. **continuous_gradient**: Tissue has smooth expression transitions without layers.
   - Examples: intestine crypt-villus axis, pseudotime ordering, vascular gradients
   - Moran's I signature: Moderate Moran's I (0.2-0.5), spread evenly
   - Gene pattern: Developmental/metabolic gradient markers

3. **layered**: Tissue has ordered parallel strata with gradient-like transitions BETWEEN layers.
   - Examples: cortical layers (DLPFC L1-L6+WM), skin epidermis, retina layers
   - Moran's I signature: Moderate Moran's I (0.1-0.4) — gradient BETWEEN layers
     dilutes correlation compared to discrete. Max is lower than discrete_patches.
   - Gene pattern: Layer-specific markers (MBP/PLP1/PCP4 for cortex) MAY or MAY NOT
     appear in top HVG depending on dispersion — absence does not rule out layered.
     Metabolic/structural genes (collagens, ELOVL, CERS) can dominate by M.I. if
     layer markers have low dispersion.

4. **mixed**: Multiple topological structures coexist.
   - Examples: tumor microenvironment (immune cells + tumor + stroma + vasculature)
   - Moran's I signature: Moderate-high Moran's I (0.3-0.5), top genes are a mix
     of immune (C1Q, IGH) + structural (COL) + tumor (KRT, EPCAM) markers
   - Gene pattern: Heterogeneous markers from multiple cell type families

Decision heuristics (use these when ambiguous):
- max Moran's I > 0.6 + min of top20 Moran's I > 0.4 AND species is mouse/human
  AND tissue is neural -> likely discrete_patches (brain regions)
- max Moran's I in 0.2-0.4 AND ground_truth_n_classes in 5-10 -> strong layered signal
  (classic DLPFC pattern)
- max Moran's I in 0.3-0.5 AND top 5 genes mix immune markers (C1Q*, FCGR*, IGH*,
  IGK*) + non-immune markers -> likely mixed (TME)
- If dataset_name contains hints (e.g., "dlpfc", "cortex" -> layered; "brain",
  "mouse_brain" -> discrete_patches; "tumor", "cancer" -> mixed), use them but
  DO NOT rely on name alone — cross-check with Moran's I and genes.

Rules:
- The 'reasoning' field MUST cite 2-3 specific values from the DataProfile
  (e.g., "max Moran's I=0.672", "top gene Hpca hippocampal marker", "GT n_classes=15")
- 'alternative_labels' lists secondary possibilities ranked by plausibility
  (empty list if primary is unambiguous)
- Output STRICT JSON, no markdown fencing, no commentary outside JSON
- Confidence levels:
  * high: multiple DataProfile signals agree strongly
  * medium: primary signal clear but with 1 ambiguity
  * low: signals conflict or data is unusual (fallback to 'mixed' with low conf)
- MANDATORY: If the user prompt indicates Moran's I computation FAILED,
  do NOT reference Moran's I values in 'reasoning'. Base inference on
  scale / platform / species / dataset_name hints only, and set
  confidence to 'low' unless other signals are unambiguous.
"""

USER_PROMPT_TEMPLATE = """# DataProfile to classify

## Basic
- Dataset name: {dataset_name}
- Shape: {n_obs} spots x {n_vars} genes
- Scale bin: {scale_bin}
- Sparsity bin: {sparsity_bin} (zero_ratio={zero_ratio:.3f})
- Median UMI: {median_umi:.0f}

## Spatial geometry
- Platform: {platform_guess} (confidence: {platform_confidence})
- Spatial bbox: {bbox_width:.0f} x {bbox_height:.0f}
- Spot density: {spot_density:.6f}

## Identity
- Species: {species_guess} (confidence: {species_confidence})
- Has H&E image: {has_he_image}
- Has scRNA reference: {has_reference_scrna}
- Has ground truth: {has_ground_truth}
- GT column: {ground_truth_col}
- GT n_classes: {ground_truth_n_classes}

{spatial_signal_section}
{morphology_section}
# Task

Classify this tissue topology into exactly one of: discrete_patches, continuous_gradient,
layered, mixed.

Return STRICT JSON:

{{
  "topology_label": "<one of the 4 labels>",
  "confidence": "<high | medium | low>",
  "reasoning": "<2-3 sentences citing specific DataProfile values>",
  "alternative_labels": ["<alt1>", "<alt2>"]
}}
"""


class TopologyClassifier:
    """LLM-backed topology inference.

    Usage::

        classifier = TopologyClassifier()
        result = classifier.classify(profile)
        print(result.topology_label, result.confidence, result.reasoning)

    For testing, inject a custom llm_fn that takes messages -> dict output:

        classifier = TopologyClassifier(llm_fn=my_mock)
    """

    def __init__(
        self,
        model: str = "claude-sonnet-4-6",
        llm_fn: Callable[..., dict] | None = None,
    ):
        """Initialize.

        Args:
            model: LLM model identifier. Ignored if llm_fn is provided.
            llm_fn: Optional callable (messages, max_tokens) -> JSON dict.
                If None, uses spatial_explorer.agents.llm_utils.llm_call_json.
                Primarily for unit testing with mocks.
        """
        self.model = model
        self._llm_fn = llm_fn

    def _get_llm_fn(self) -> Callable[..., dict]:
        """Resolve llm_fn lazily so unit tests can run without importing llm_utils."""
        if self._llm_fn is not None:
            return self._llm_fn
        from spatial_explorer.agents.llm_utils import llm_call_json
        return llm_call_json

    def _build_user_prompt(
        self,
        profile: "DataProfile",
        morphology_summary: str | None = None,
    ) -> str:
        """Format DataProfile into the LLM user message.

        Args:
            profile: DataProfile produced by DataProfiler.
            morphology_summary: Optional text from H&E VLM analysis. When
                non-None and non-empty, a ``## Histology Observation``
                section is appended with the text verbatim so the LLM
                can weigh visual morphology alongside data features.
        """
        status = getattr(profile, "morans_computation_status", "ok")
        if status != "ok":
            spatial_signal_section = (
                "## Spatial autocorrelation\n"
                f"⚠️ Moran's I computation FAILED (status: {status}).\n"
                "DO NOT reference Moran's I values in reasoning.\n"
                "Base topology inference on scale / platform / species / "
                "dataset_name hints only. Set confidence=low unless other "
                "signals are unambiguous."
            )
        else:
            top5 = profile.morans_I_top5_genes
            if top5:
                top5_lines = [f"- {g}: I = {v:.3f}" for g, v in top5.items()]
                top5_block = "\n".join(top5_lines)
            else:
                top5_block = "(no top genes returned; dataset may be genuinely aspatial)"
            spatial_signal_section = (
                "## Spatial autocorrelation (top 20 genes by Moran's I from 200 HVG pool)\n"
                f"- Mean Moran's I: {profile.morans_I_top20_mean:.3f}\n"
                f"- Max  Moran's I: {profile.morans_I_top20_max:.3f}\n"
                f"- Min  Moran's I: {profile.morans_I_top20_min:.3f}\n"
                "\n"
                "## Top 5 genes by Moran's I (strongest spatial signal)\n"
                f"{top5_block}"
            )

        if morphology_summary and morphology_summary.strip():
            morphology_section = (
                "\n## Histology Observation (VLM-extracted from H&E image)\n"
                f"{morphology_summary.strip()}\n"
            )
        else:
            morphology_section = ""

        return USER_PROMPT_TEMPLATE.format(
            dataset_name=profile.dataset_name or "(unknown)",
            n_obs=profile.n_obs,
            n_vars=profile.n_vars,
            scale_bin=profile.scale_bin,
            sparsity_bin=profile.sparsity_bin,
            zero_ratio=profile.zero_ratio,
            median_umi=profile.median_umi,
            platform_guess=profile.platform_guess,
            platform_confidence=profile.platform_confidence,
            bbox_width=profile.spatial_bbox_width,
            bbox_height=profile.spatial_bbox_height,
            spot_density=profile.spot_density,
            species_guess=profile.species_guess,
            species_confidence=profile.species_confidence,
            has_he_image=profile.has_he_image,
            has_reference_scrna=profile.has_reference_scrna,
            has_ground_truth=profile.has_ground_truth,
            ground_truth_col=profile.ground_truth_col,
            ground_truth_n_classes=profile.ground_truth_n_classes,
            spatial_signal_section=spatial_signal_section,
            morphology_section=morphology_section,
        )

    def classify(
        self,
        profile: "DataProfile",
        morphology_summary: str | None = None,
    ) -> TopologyResult:
        """Classify a DataProfile's topology.

        Args:
            profile: DataProfile produced by DataProfiler.
            morphology_summary: Optional H&E-derived morphology text
                (from tissue_aware.get_morphology_summary). Injected as
                an extra prompt section so the LLM can fuse visual
                histology evidence with the DataProfile's statistical
                signals. None-safe — empty or None omits the section
                entirely, preserving prior behavior.

        Returns:
            TopologyResult with topology_label, confidence, reasoning. On LLM/gateway
            failure or malformed output, degrades to a 'mixed'/low fallback (never raises)
            so the deterministic scout/core8 pipeline proceeds.
        """
        user_prompt = self._build_user_prompt(
            profile, morphology_summary=morphology_summary
        )
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        llm_fn = self._get_llm_fn()

        def _fallback(reason: str) -> TopologyResult:
            # Graceful degradation: a transient LLM/gateway failure (e.g. "No available
            # accounts: scheduler db fallback limited") or malformed output must NOT abort
            # the whole deterministic scout/core8 pipeline. Degrade to the same 'mixed'/low
            # result already used for invalid labels — the data-feature profile + DIRECT
            # tool templates do not depend on this LLM topology label.
            return TopologyResult(
                topology_label="mixed",
                confidence="low",
                reasoning=(f"(fallback) {reason}; defaulting to 'mixed'/low so the "
                           "deterministic scout/core8 pipeline proceeds."),
                alternative_labels=[],
                raw_llm_output={},
            )

        try:
            try:
                raw = llm_fn(messages, max_tokens=2000, temperature=0.0)
            except TypeError:
                raw = llm_fn(messages, max_tokens=2000)
        except Exception as _llm_err:  # gateway/LLM unavailable
            return _fallback(f"topology LLM unavailable ({type(_llm_err).__name__}: {str(_llm_err)[:160]})")

        if not isinstance(raw, dict):
            return _fallback(f"topology LLM returned non-dict {type(raw).__name__} (e.g. empty content)")

        label = raw.get("topology_label", "").strip()
        confidence = raw.get("confidence", "medium").strip().lower()
        reasoning = raw.get("reasoning", "").strip()
        alternatives = raw.get("alternative_labels", [])

        if label not in VALID_TOPOLOGIES:
            label_lower = label.lower()
            soft_match = next(
                (t for t in VALID_TOPOLOGIES if t.startswith(label_lower) or label_lower in t),
                None,
            )
            if soft_match:
                label = soft_match
            else:
                label = "mixed"
                confidence = "low"
                reasoning = (
                    f"(fallback) LLM returned invalid label {raw.get('topology_label')!r}; "
                    f"defaulting to 'mixed' with low confidence. Original reasoning: {reasoning}"
                )
                alternatives = []

        alternatives = [a for a in alternatives if a in VALID_TOPOLOGIES and a != label]

        if confidence not in ("high", "medium", "low"):
            confidence = "medium"

        return TopologyResult(
            topology_label=label,
            confidence=confidence,
            reasoning=reasoning,
            alternative_labels=alternatives,
            raw_llm_output=raw,
        )
