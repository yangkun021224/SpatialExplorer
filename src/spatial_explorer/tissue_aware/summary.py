"""Morphology summary helper — bridges TissueMorphologyAnalyzer into the
Phase 4 scout/planner pipeline (Task 4.4-c).

The core contract matches the Phase 4 永不抛异常 pattern used by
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
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    import anndata as ad


def _extract_hires_png(adata: "ad.AnnData", dataset_name: str) -> Optional[str]:
    """Try to pull a hires HE image out of adata.uns["spatial"] and write it
    to a temporary PNG file. Returns the temp file path or None on failure.

    Caller is responsible for deleting the returned file when done.
    """
    try:
        spatial = adata.uns.get("spatial")
        if not spatial:
            return None

        # Pick the first library_id; datasets only ever have one for current
        # DATASETS entries, and we don't need library-level disambiguation.
        lib_id = next(iter(spatial.keys()), None)
        if lib_id is None:
            return None

        images = spatial[lib_id].get("images", {}) or {}
        # Prefer hires; fall back to lowres if hires missing.
        img_arr = images.get("hires")
        if img_arr is None:
            img_arr = images.get("lowres")
        if img_arr is None:
            return None

        from PIL import Image
        import numpy as np

        arr = np.asarray(img_arr)
        if arr.ndim != 3:
            return None
        # HE hires in squidpy is float64 0-1; PIL needs uint8.
        if arr.dtype != np.uint8:
            arr = (np.clip(arr, 0.0, 1.0) * 255).astype(np.uint8)

        img = Image.fromarray(arr)
        fd, tmp_path = tempfile.mkstemp(
            prefix=f"he_{dataset_name}_", suffix=".png"
        )
        os.close(fd)
        img.save(tmp_path, format="PNG")
        return tmp_path
    except Exception:
        return None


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

    tmp_path = _extract_hires_png(adata, dataset_name)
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
