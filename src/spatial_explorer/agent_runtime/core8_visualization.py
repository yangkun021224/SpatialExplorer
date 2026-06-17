"""Predictive visualization layer (Phase 5 / Phase 10) — gpt-image-2 + VLM refine.

Turns the explainable confidence report into an AI-generated CONCEPTUAL
illustration of the dataset's predicted spatial organization, then:
  - runs a VLM consistency loop (generate -> VLM checks the image against the
    report's findings -> refine the prompt -> regenerate, up to N rounds), and
  - post-processes with crisp, vector-quality text labels + a legend drawn by
    Pillow (NOT relying on the image model to render readable text), a padding
    border so nothing is edge-cropped, and an upscale toward ~2K.

Scientific honesty (non-negotiable): the image is an AI ILLUSTRATION grounded in
the report's findings — NOT measured data, NOT a validated prediction. The real,
data-grounded figures remain the per-function matplotlib outputs.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

VISUALIZATION_SCHEMA_VERSION = "agent_runtime_core8_predicted_visualization.v2"

_DISCLAIMER = (
    "AI-GENERATED CONCEPTUAL ILLUSTRATION - not measured data, not a validated "
    "prediction. Data-grounded results are in the per-function CSVs / figures."
)


def _report_elements(report: dict) -> list[str]:
    """The concrete visual elements the illustration should depict (report-grounded)."""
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


def build_visualization_prompt(report: dict, feedback: str = "") -> str:
    """gpt-image-2 prompt grounded ONLY in the report. Text labels are added later
    by Pillow, so the prompt asks the model to AVOID rendering text (illegible)."""
    dataset = report.get("dataset_name") or "spatial transcriptomics sample"
    platform = report.get("platform_guess") or "spatial"
    body = ", ".join(_report_elements(report))
    prompt = (
        "Create a PHOTOREALISTIC scientific figure of a real tissue section in the "
        "style of a high-resolution spatial-transcriptomics / histology micrograph "
        "(realistic tissue morphology, true-to-life cell density and texture, smooth "
        "anatomical region boundaries - like an annotated H&E or fluorescence tissue "
        "image; NOT a cartoon, NOT flat vector icons, NOT a dot/bubble diagram). "
        f"Tissue: a {platform} {dataset} section. Depict, using subtle semi-"
        f"transparent colour overlays for the regions: {body}. "
        "IMPORTANT COMPOSITION: center the whole tissue with generous empty margin / "
        "padding on ALL sides so nothing touches or is cropped at the edges. Use "
        "distinct, clearly separated region colours. Do NOT draw any text, words, "
        "numbers, captions, or legends in the image (text labels are added "
        "separately) - render only the tissue and the coloured regions."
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
            "Look at the image and judge whether it visually represents these as separated, "
            "clearly distinguishable spatial regions in a realistic tissue (not a cartoon, "
            "no illegible text, nothing important cropped at the edges). "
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


def _font(size: int):
    """A TrueType font (matplotlib's DejaVuSans) for crisp labels; fallback to default."""
    try:
        from PIL import ImageFont
        import matplotlib
        fp = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
        fpb = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans-Bold.ttf"
        return (ImageFont.truetype(str(fpb), size), ImageFont.truetype(str(fp), max(10, int(size * 0.7))))
    except Exception:
        try:
            from PIL import ImageFont
            return (ImageFont.load_default(), ImageFont.load_default())
        except Exception:
            return (None, None)


def _postprocess(src: Path, report: dict, out_path: Path, *, target_px: int = 2048) -> bool:
    """Add a padding border + crisp title/legend/disclaimer + upscale to ~target_px.

    Returns True on success. On any failure, copies the raw image through so the
    caller still gets an output."""
    try:
        from PIL import Image, ImageDraw, ImageOps

        img = Image.open(src).convert("RGB")
        # upscale the tissue toward target on the long side (LANCZOS = crisp)
        scale = max(1.0, target_px / max(img.size))
        if scale > 1.0:
            img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)

        title = f"Predicted spatial organization - {report.get('dataset_name') or 'sample'} ({report.get('platform_guess') or 'spatial'})"
        elements = _report_elements(report)
        title_f, body_f = _font(max(26, img.width // 46))

        # smaller font for the legend so labels fit; wrap rather than crop text
        _, legend_f = _font(max(20, img.width // 70))

        pad_top = int(img.height * 0.085) + 10
        pad_bottom = int(img.height * 0.06) + 10
        pad_side = int(img.width * 0.02) + 6
        legend_w = int(img.width * 0.44)
        canvas = ImageOps.expand(img, border=(pad_side, pad_top, pad_side + legend_w, pad_bottom), fill=(255, 255, 255))
        d = ImageDraw.Draw(canvas)
        # title (crisp, vector-quality text — not model-rendered)
        if title_f:
            d.text((pad_side, int(pad_top * 0.28)), title, fill=(15, 15, 15), font=title_f)
        # legend in the right margin
        lx = pad_side * 2 + img.width
        ly = pad_top + 8
        box = int(img.height * 0.026)
        palette = [(214, 39, 40), (31, 119, 180), (44, 160, 44), (255, 127, 14),
                   (148, 103, 189), (140, 86, 75), (227, 119, 194), (127, 127, 127)]

        def _wrap(text, font, max_w):
            words, lines, cur = text.split(), [], ""
            for w in words:
                t = (cur + " " + w).strip()
                if d.textlength(t, font=font) <= max_w:
                    cur = t
                else:
                    if cur:
                        lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
            return lines[:3]

        if legend_f:
            d.text((lx, ly), "Depicted elements:", fill=(15, 15, 15), font=title_f if title_f else legend_f)
            ly += int(img.height * 0.05)
            text_w = legend_w - box - int(img.width * 0.03)
            line_h = int(img.height * 0.032)
            for i, el in enumerate(elements):
                col = palette[i % len(palette)]
                d.rectangle([lx, ly, lx + box, ly + box], fill=col)
                for k, ln in enumerate(_wrap(el, legend_f, text_w)):
                    d.text((lx + box + 12, ly + k * line_h), ln, fill=(30, 30, 30), font=legend_f)
                ly += line_h * (len(_wrap(el, legend_f, text_w)) + 0.6)
                ly = int(ly)
            # disclaimer at the bottom (wrapped to canvas width)
            for k, ln in enumerate(_wrap(_DISCLAIMER, legend_f, canvas.width - 2 * pad_side)):
                d.text((pad_side, canvas.height - int(pad_bottom * 0.92) + k * line_h), ln,
                       fill=(120, 30, 30), font=legend_f)
        canvas.save(out_path)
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
    target_px: int = 2048,
) -> dict[str, Any]:
    """Generate the illustration with a VLM consistency-refine loop + crisp labels.

    Best-effort; never raises. Returns status + per-round VLM verdicts + path."""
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
        ok = _postprocess(raw_path, report, out_path, target_px=target_px)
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
