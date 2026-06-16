"""Predictive visualization layer (Phase 5) — gpt-image-2.

Turns the explainable confidence report into an AI-generated CONCEPTUAL
illustration of the dataset's predicted spatial organization, via the
``image_bridge`` (gpt-image-2). Best-effort and never raises.

Scientific honesty (non-negotiable):
  - The generated image is an AI ILLUSTRATION grounded in the report's
    findings — it is NOT a data-derived plot and NOT a validated prediction.
  - The product's real, data-grounded figures remain the per-function
    matplotlib outputs. This image is a summary/communication aid.
  - The prompt is built ONLY from what the report actually contains (executed
    functions, the tools used, gating); it does not invent results.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

VISUALIZATION_SCHEMA_VERSION = "agent_runtime_core8_predicted_visualization.v1"

_DISCLAIMER = (
    "AI-GENERATED CONCEPTUAL ILLUSTRATION — not measured data, not a validated "
    "prediction. Data-grounded results are in the per-function CSVs/figures."
)


def build_visualization_prompt(report: dict) -> str:
    """Build a gpt-image-2 prompt grounded ONLY in the report's contents."""
    dataset = report.get("dataset_name") or "spatial transcriptomics sample"
    platform = report.get("platform_guess") or "spatial"
    elements: list[str] = []
    for f in report.get("functions", []):
        fn = f.get("function", "")
        tool = f.get("tool_used", "")
        conf = f.get("confidence", "")
        if fn == "spatial_domain_detection":
            elements.append(f"distinct spatial domains/regions (detected by {tool})")
        elif fn == "cell_type_annotation":
            elements.append(f"spatially distributed cell types (annotated by {tool})")
        elif fn == "spatial_variable_genes":
            elements.append("spatially variable gene expression gradients")
        elif fn == "deconvolution":
            elements.append(f"per-spot cell-type composition (deconvolved by {tool})")
        elif fn == "cell_communication":
            elements.append("cell-cell communication arrows between regions")
        elif fn == "pathway_enrichment":
            elements.append("region-specific pathway activity")
        elif fn == "quality_control":
            continue
        # confidence not drawn; kept out of the figure to avoid implying accuracy
        _ = conf
    if not elements:
        elements = ["the overall spatial tissue organization"]
    body = ", ".join(elements)
    return (
        "Create a PHOTOREALISTIC scientific figure of a real tissue section in "
        "the style of a high-resolution spatial-transcriptomics / histology "
        "micrograph (realistic tissue morphology, true-to-life cell density and "
        "texture, smooth anatomical region boundaries — like an annotated H&E or "
        "fluorescence tissue image, NOT a cartoon, NOT flat vector icons, NOT a "
        "dot/bubble diagram). "
        f"Tissue: a {platform} {dataset} section. Render and clearly annotate, "
        f"overlaid on the realistic tissue: {body}. Use subtle semi-transparent "
        "color overlays for regions (not solid flat blocks), thin leader lines "
        "with small labels, and a compact legend. Photorealistic, microscopy-"
        "grade detail, publication quality. Small unobtrusive bottom caption: "
        "'AI-generated from analysis findings — not raw microscopy'."
    )


def generate_predicted_visualization(
    report: dict,
    out_dir: str | Path,
    *,
    filename_stem: str = "predicted_visualization",
    size: str = "1024x1024",
) -> dict[str, Any]:
    """Generate the predictive illustration. Best-effort; never raises.

    Returns ``{"status", "schema_version", "disclaimer", "path"?, "prompt",
    "error"?}``. Records enough for the report to reference it.
    """
    prompt = build_visualization_prompt(report)
    out_path = Path(out_dir) / f"{filename_stem}.png"
    result: dict[str, Any] = {
        "schema_version": VISUALIZATION_SCHEMA_VERSION,
        "disclaimer": _DISCLAIMER,
        "prompt": prompt,
    }
    try:
        from spatial_explorer.bridges.image_bridge import generate_image

        gen = generate_image(prompt, out_path=out_path, size=size)
        result["status"] = gen.get("status", "fail")
        if gen.get("status") == "ok":
            result["path"] = gen.get("path")
            result["revised_prompt"] = gen.get("revised_prompt", "")
        else:
            result["error"] = gen.get("error", "image generation failed")
    except Exception as e:  # noqa: BLE001 — viz is best-effort
        result["status"] = "fail"
        result["error"] = f"{type(e).__name__}: {str(e)[:160]}"
    return result
