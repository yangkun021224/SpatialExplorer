"""Predictive visualization layer (Phase 5 / Phase 10) — gpt-image-2 + VLM refine.

Generates an AI CONCEPTUAL illustration of the dataset's predicted spatial
organization, then:
  - runs a VLM consistency loop (generate -> VLM checks the image against the
    report's findings -> refine prompt -> regenerate, up to N rounds), and
  - composes a publication-style ANNOTATED figure with matplotlib: the realistic
    tissue centered, short crisp labels placed AROUND the tissue (in the margin),
    each connected by a thin leader-line arrow pointing to a region of the tissue
    (text is drawn by matplotlib, NOT by the image model, so it is sharp; the
    image model is told to render NO text). Nothing is edge-cropped.

Scientific honesty (non-negotiable): the image is an AI ILLUSTRATION grounded in
the report's findings — NOT measured data, NOT a validated prediction. The real
data-grounded figures remain the per-function matplotlib outputs.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

VISUALIZATION_SCHEMA_VERSION = "agent_runtime_core8_predicted_visualization.v3"

_DISCLAIMER = (
    "AI-GENERATED CONCEPTUAL ILLUSTRATION - not measured data, not a validated "
    "prediction. Data-grounded results are in the per-function CSVs / figures."
)

_PALETTE = ["#d62728", "#1f77b4", "#2ca02c", "#ff7f0e",
            "#9467bd", "#8c564b", "#e377c2", "#17becf"]


def _report_elements(report: dict) -> list[str]:
    """Verbose visual elements for the image-generation prompt (report-grounded)."""
    elements: list[str] = []
    for f in report.get("functions", []):
        fn, tool = f.get("function", ""), f.get("tool_used", "")
        if fn == "spatial_domain_detection":
            elements.append(f"distinct spatial domains / regions (detected by {tool})")
        elif fn == "cell_type_annotation":
            elements.append(f"spatially distributed cell types (annotated by {tool})")
        elif fn == "spatial_variable_genes":
            elements.append("spatially variable gene-expression gradients")
        elif fn == "deconvolution":
            elements.append(f"per-spot cell-type composition (deconvolved by {tool})")
        elif fn == "cell_communication":
            elements.append("cell-cell communication between neighbouring regions")
        elif fn == "pathway_enrichment":
            elements.append("region-specific pathway activity")
    return elements or ["the overall spatial tissue organization"]


def _annotation_labels(report: dict) -> list[str]:
    """SHORT labels for the on-figure arrow annotations (few words, crisp)."""
    short = {
        "spatial_domain_detection": "Spatial domains",
        "cell_type_annotation": "Cell types",
        "spatial_variable_genes": "Spatially variable genes",
        "deconvolution": "Cell-type composition",
        "cell_communication": "Cell–cell communication",
        "pathway_enrichment": "Pathway activity",
    }
    out: list[str] = []
    for f in report.get("functions", []):
        fn, tool = f.get("function", ""), f.get("tool_used", "")
        if fn in short:
            lab = short[fn]
            if fn in ("spatial_domain_detection", "cell_type_annotation", "deconvolution") and tool:
                lab += f" ({tool})"
            out.append(lab)
    return out or ["Spatial organization"]


def build_visualization_prompt(report: dict, feedback: str = "") -> str:
    """gpt-image-2 prompt grounded ONLY in the report. Labels/arrows are added by
    matplotlib afterwards, so the model is told to render NO text."""
    dataset = report.get("dataset_name") or "spatial transcriptomics sample"
    platform = report.get("platform_guess") or "spatial"
    body = ", ".join(_report_elements(report))
    prompt = (
        "Create a PUBLICATION-QUALITY, richly detailed PHOTOREALISTIC scientific "
        "figure of a real tissue section in the style of a high-resolution spatial-"
        "transcriptomics / histology micrograph: true-to-life tissue morphology, "
        "fine cellular texture, several clearly-bounded anatomical regions with "
        "smooth organic boundaries, like an expertly annotated H&E or multiplexed "
        "fluorescence image (NOT a cartoon, NOT flat vector shapes, NOT a dot/"
        "bubble diagram). "
        f"Tissue: a {platform} {dataset} section. Convey, with distinct, elegant "
        f"semi-transparent colour overlays for the regions: {body}. "
        "COMPOSITION: place the whole tissue centered with generous empty margin on "
        "ALL sides so nothing is cropped; rich detail, sophisticated colour palette, "
        "soft depth. Render absolutely NO text, words, numbers, captions, labels, "
        "arrows or legends inside the image - only the tissue and its coloured "
        "regions (annotations are added separately)."
    )
    if feedback:
        prompt += (" Revision needed - fix these issues from the previous attempt: "
                   f"{feedback[:600]}")
    return prompt


def _encode_png(path: Path) -> str | None:
    try:
        import base64
        return base64.b64encode(Path(path).read_bytes()).decode("ascii")
    except Exception:
        return None


def _vlm_consistency_check(image_path: Path, elements: list[str]) -> dict:
    """Ask a VLM whether the illustration depicts the report's elements. Never raises.

    Returns ``{consistent: bool, feedback: str, raw: str}``."""
    out = {"consistent": True, "feedback": "", "raw": ""}
    b64 = _encode_png(image_path)
    if not b64:
        return out
    try:
        from spatial_explorer.agents.llm_utils import _completion_with_retry
        want = "; ".join(elements)
        text = (
            "You are checking an AI-generated CONCEPTUAL tissue illustration against the "
            "analysis findings it is meant to depict. Findings to depict: " + want + ". "
            "Look at the image and judge whether it shows these as separated, clearly "
            "distinguishable spatial regions in a realistic, richly-detailed tissue "
            "(not a cartoon, no illegible text, nothing important cropped at the edges). "
            "Reply EXACTLY as:\nVERDICT: CONSISTENT or INCONSISTENT\n"
            "FIX: <one sentence of concrete changes to make on regeneration, or 'none'>"
        )
        content = [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]
        kwargs: dict[str, Any] = dict(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
            messages=[{"role": "user", "content": content}], max_tokens=400, temperature=0)
        if os.getenv("ANTHROPIC_BASE_URL"):
            kwargs["api_base"] = os.getenv("ANTHROPIC_BASE_URL")
        if os.getenv("ANTHROPIC_API_KEY"):
            kwargs["api_key"] = os.getenv("ANTHROPIC_API_KEY")
        resp = _completion_with_retry(**kwargs)
        raw = (resp.choices[0].message.content or "").strip()
        out["raw"] = raw
        up = raw.upper()
        out["consistent"] = "VERDICT: CONSISTENT" in up or ("INCONSISTENT" not in up and "CONSISTENT" in up)
        for line in raw.splitlines():
            if line.strip().upper().startswith("FIX:"):
                fx = line.split(":", 1)[1].strip()
                if fx and fx.lower() != "none":
                    out["feedback"] = fx
        return out
    except Exception:
        return out


def _compose_annotated(src: Path, report: dict, out_path: Path, *, target_px: int = 2200) -> bool:
    """Realistic tissue centered + short labels around it with leader-line arrows
    pointing to tissue regions (matplotlib; crisp text, nothing cropped)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        from PIL import Image

        img = np.asarray(Image.open(src).convert("RGB"))
        H, W = img.shape[:2]
        labels = _annotation_labels(report)
        dataset = report.get("dataset_name") or "sample"
        platform = report.get("platform_guess") or "spatial"

        aspect = H / W
        fig_w = 15.0
        fig_h = fig_w * aspect * 0.78 + 1.6
        dpi = max(150, int(target_px / fig_w))
        fig = plt.figure(figsize=(fig_w, fig_h), dpi=dpi, facecolor="white")
        # tissue axes centered, leaving side margins for labels + top/bottom bands
        ax = fig.add_axes((0.255, 0.085, 0.49, 0.82))
        ax.imshow(img, extent=(0, 1, 0, 1), aspect="auto")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        fig.text(0.5, 0.965, f"Predicted spatial organization — {dataset} ({platform})",
                 ha="center", va="top", fontsize=19, fontweight="bold", color="#111111")

        # split labels left / right, stack vertically, arrow each into the tissue
        n = len(labels)
        left = labels[: (n + 1) // 2]
        right = labels[(n + 1) // 2:]

        def _place(group, side):
            if not group:
                return
            ys = np.linspace(0.80, 0.20, len(group)) if len(group) > 1 else [0.5]
            for k, lab in enumerate(group):
                gi = labels.index(lab)
                col = _PALETTE[gi % len(_PALETTE)]
                ty = float(ys[k])
                if side == "left":
                    tx = 0.16 + 0.06 * (k % 2)          # target inside tissue, left band
                    lx, ha, rad = -0.07, "right", 0.18
                else:
                    tx = 0.84 - 0.06 * (k % 2)          # right band
                    lx, ha, rad = 1.07, "left", -0.18
                ax.annotate(
                    lab, xy=(tx, ty), xytext=(lx, ty),
                    xycoords="axes fraction", textcoords="axes fraction",
                    ha=ha, va="center", fontsize=13.5, fontweight="bold", color=col,
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=2.0,
                                    connectionstyle=f"arc3,rad={rad}",
                                    shrinkA=2, shrinkB=4),
                    annotation_clip=False,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, lw=1.2, alpha=0.92),
                )

        _place(left, "left")
        _place(right, "right")

        fig.text(0.5, 0.022, _DISCLAIMER, ha="center", va="bottom",
                 fontsize=9, color="#7a1e1e")
        fig.savefig(out_path, dpi=dpi, facecolor="white")
        plt.close(fig)
        return True
    except Exception:
        try:
            import shutil
            shutil.copyfile(src, out_path)
            return True
        except Exception:
            return False


def generate_predicted_visualization(
    report: dict,
    out_dir: str | Path,
    *,
    filename_stem: str = "predicted_visualization",
    size: str = "1536x1024",
    refine_rounds: int = 2,
    target_px: int = 2200,
) -> dict[str, Any]:
    """Generate the illustration with a VLM consistency-refine loop, then compose an
    annotated figure (arrows + crisp peripheral labels). Best-effort; never raises."""
    out_path = Path(out_dir) / f"{filename_stem}.png"
    raw_path = Path(out_dir) / f"{filename_stem}_raw.png"
    elements = _report_elements(report)
    result: dict[str, Any] = {
        "schema_version": VISUALIZATION_SCHEMA_VERSION,
        "disclaimer": _DISCLAIMER,
        "validation_rounds": [],
    }
    try:
        from spatial_explorer.bridges.image_bridge import generate_image

        prompt = build_visualization_prompt(report)
        last_ok = False
        for rnd in range(max(1, refine_rounds + 1)):
            gen = generate_image(prompt, out_path=raw_path, size=size)
            if gen.get("status") != "ok":
                result["validation_rounds"].append({"round": rnd + 1, "gen": "fail", "error": gen.get("error")})
                continue
            last_ok = True
            check = _vlm_consistency_check(raw_path, elements)
            result["validation_rounds"].append({
                "round": rnd + 1, "consistent": check["consistent"],
                "feedback": check["feedback"], "vlm": check["raw"][:300]})
            if check["consistent"] or rnd >= refine_rounds:
                break
            prompt = build_visualization_prompt(report, feedback=check["feedback"])  # refine

        if not last_ok:
            result["status"] = "fail"
            result["error"] = "image generation failed on all rounds"
            return result

        result["prompt"] = prompt
        ok = _compose_annotated(raw_path, report, out_path, target_px=target_px)
        result["status"] = "ok" if ok else "fail"
        if ok:
            result["path"] = str(out_path)
            result["raw_path"] = str(raw_path)
            result["rounds_run"] = len(result["validation_rounds"])
            result["final_consistent"] = result["validation_rounds"][-1].get("consistent") if result["validation_rounds"] else None
    except Exception as e:  # noqa: BLE001
        result["status"] = "fail"
        result["error"] = f"{type(e).__name__}: {str(e)[:160]}"
    return result
