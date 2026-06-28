"""Morphology summary helper — bridges TissueMorphologyAnalyzer into the
Phase 4 scout/planner pipeline (Task 4.4-c).

The core contract matches the Phase 4 never-raises pattern used by
VLMInterpreter / ModeratorAgent / PlannerAgent.inject_fix_step: any failure
— missing HE image, missing uns["spatial"] entry, API error, parse error —
MUST return None so the main pipeline continues uninterrupted. Callers
treat None as "no histology observation available" and skip the section.

Task 4.4-d consumes this in TopologyClassifier; Task 4.4-e consumes in
PlannerAgent._build_scout_context_section. This module only produces the
text — no consumers live here.
"""
from __future__ import annotations

import os
from typing import TYPE_CHECKING, Optional

from spatial_explorer.tissue_aware.image_accessors import extract_he_png

if TYPE_CHECKING:
    import anndata as ad


def get_morphology_summary(
    adata: "ad.AnnData",
    dataset_name: str,
    tissue_context: str,
    has_he_image: bool = False,
    paper_summary: str = "",
) -> Optional[str]:
    """Produce a text summary of the dataset's H&E morphology, or None.

    Args:
        adata: AnnData object — must have a populated ``uns["spatial"]``
            entry containing a ``hires`` image for extraction to work.
        dataset_name: Dataset identifier (used to tag the temp file).
        tissue_context: Tissue-type description for the VLM prompt
            (e.g. "Human DLPFC with cortical layers 1-6 and white matter").
        has_he_image: Caller-asserted availability flag. If False, skip.
        paper_summary: Optional paper/background context passed to the VLM
            as additional grounding.

    Returns:
        Newline-delimited text summary (suitable for direct prompt
        injection), or ``None`` if:
          - has_he_image=False
          - adata.uns["spatial"] missing or malformed
          - VLM call fails / response unparseable
          - any other exception

    Contract: NEVER raises. This is the Phase 4 robustness pattern — the
    main pipeline must not be interrupted by morphology failures.
    """
    if not has_he_image:
        return None

    tmp_path = extract_he_png(adata, dataset_name=dataset_name)
    if tmp_path is None:
        return None

    try:
        from spatial_explorer.tissue_aware.morphology_analyzer import (
            TissueMorphologyAnalyzer,
        )

        analyzer = TissueMorphologyAnalyzer()
        result = analyzer.analyze_tissue(
            he_image_path=tmp_path,
            tissue_context=tissue_context,
            additional_context=paper_summary or "",
        )
        if not isinstance(result, dict) or result.get("parse_error"):
            return None

        summary_text = analyzer.get_region_summary(result)
        if not summary_text or not summary_text.strip():
            return None
        return summary_text.strip()
    except Exception:
        return None
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
