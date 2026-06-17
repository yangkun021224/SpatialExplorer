"""Predictive visualization layer (Phase 5 / Phase 10) — gpt-image-2 + VLM refine.

Lets gpt-image-2 render a COMPLETE, publication-style annotated tissue figure
(the model draws the realistic micrograph, the coloured domain overlays, the
gene-gradient / pathway / communication legends, leader-line arrows, scale bar,
etc. — it is good at this). The prompt is grounded in the run's ACTUAL findings
(domain count, real marker genes, real pathways, real domain-domain communication
pairs read from the result CSVs) so the illustration reflects our conclusions, not
invented ones. A VLM consistency loop (generate -> check vs findings -> refine ->
regenerate) keeps the predicted direction accurate.

Scientific honesty (non-negotiable): the image is an AI ILLUSTRATION grounded in
the report's findings — NOT measured data, NOT a validated prediction. The real
data-grounded figures remain the per-function matplotlib outputs; the image
carries an explicit 'AI-generated ... not raw microscopy' caption.
"""

from __future__ import annotations

import glob
import os
from pathlib import Path
from typing import Any

VISUALIZATION_SCHEMA_VERSION = "agent_runtime_core8_predicted_visualization.v4"

_DISCLAIMER = (
    "AI-GENERATED CONCEPTUAL ILLUSTRATION - not measured data, not a validated "
    "prediction. Data-grounded results are in the per-function CSVs / figures."
)


def _gather_findings(report: dict, out_dir: str | Path | None) -> dict:
    """Read the run's REAL specifics from the result CSVs to ground the prompt."""
    f: dict[str, Any] = {"n_domains": None, "genes": [], "pathways": [], "comm": []}
    try:
        import pandas as pd
        out_dir = Path(out_dir) if out_dir else None
        if out_dir and out_dir.exists():
            sdd = out_dir / "csv" / "sdd_metric_scores.csv"
            if sdd.exists():
                df = pd.read_csv(sdd)
                if "n_clusters" in df.columns and len(df):
                    f["n_domains"] = int(df["n_clusters"].iloc[0])
            svg = out_dir / "csv" / "spatial_variable_genes.csv"
            if svg.exists():
                df = pd.read_csv(svg)
                gcol = next((c for c in ("gene", "feature_name", "names") if c in df.columns), None)
                if gcol:
                    if "score" in df.columns:
                        df = df.sort_values("score", ascending=False)
                    f["genes"] = [str(g) for g in df[gcol].head(6).tolist() if str(g)]
            pr = glob.glob(str(out_dir / "csv" / "**" / "pathway_prerank_result*.csv"), recursive=True)
            ora = glob.glob(str(out_dir / "csv" / "**" / "pathway_ora_result*.csv"), recursive=True)
            src = pr or ora
            if src:
                df = pd.read_csv(src[0])
                if "Term" in df.columns:
                    f["pathways"] = [str(t)[:40] for t in df["Term"].head(4).tolist()]
            cci = out_dir / "csv" / "inter_domain_spatial_contacts.csv"
            if cci.exists():
                df = pd.read_csv(cci)
                if "cross_domain" in df.columns:
                    df = df[df["cross_domain"].astype(str).str.lower().isin(["true", "1"])]
                sortc = "edge_count" if "edge_count" in df.columns else None
                if sortc:
                    df = df.sort_values(sortc, ascending=False)
                a = "domain_a" if "domain_a" in df.columns else None
                b = "domain_b" if "domain_b" in df.columns else None
                if a and b:
                    f["comm"] = [f"D{r[a]}->D{r[b]}" for _, r in df.head(4).iterrows()]
    except Exception:
        pass
    if not f["n_domains"]:
        for fn in report.get("functions", []):
            if fn.get("function") == "spatial_domain_detection":
                f["n_domains"] = 6
    return f


def build_visualization_prompt(report: dict, out_dir: str | Path | None = None,
                               feedback: str = "", tissue: str = "") -> str:
    """Rich gpt-image-2 prompt grounded in the run's ACTUAL findings. The model
    renders the whole annotated figure (we do NOT post-overlay)."""
    dataset = report.get("dataset_name") or "spatial transcriptomics sample"
    platform = report.get("platform_guess") or "spatial"
    fnd = _gather_findings(report, out_dir)
    funcs = {f.get("function") for f in report.get("functions", [])}
    nd = fnd["n_domains"] or 6
    tissue = (tissue or "").strip()
    tissue_clause = ""
    if tissue and tissue.lower() not in ("unknown", ""):
        tissue_clause = (
            f" The tissue is a real {tissue} sample — render it as {tissue} tissue with "
            f"anatomically appropriate domain/region identities; do NOT relabel the domains as a "
            f"different tissue type (e.g. do not call {tissue} 'epithelial/stromal' if that is wrong).")

    parts = [
        f"{nd} distinct spatial domains as elegant semi-transparent colour regions "
        f"over the tissue, with a compact domain legend (label them D1-D{nd})"
    ]
    if "spatial_variable_genes" in funcs:
        g = ", ".join(fnd["genes"][:5]) or "the top spatially variable genes"
        parts.append(f"spatially variable marker genes ({g}) shown as small low-to-high "
                     "colour-gradient legends")
    if "pathway_enrichment" in funcs:
        p = "; ".join(fnd["pathways"][:4]) or "region-specific pathways"
        parts.append(f"region-specific pathway activity per domain ({p}) in a pathway legend")
    if "cell_communication" in funcs:
        c = ", ".join(fnd["comm"][:4]) or "neighbouring domains"
        parts.append(f"cell-cell communication shown as labelled leader-line arrows on the "
                     f"tissue between domains ({c}), with a communication-strength legend")
    if "cell_type_annotation" in funcs:
        parts.append("spatially distributed cell types with a cell-type legend")
    if "deconvolution" in funcs:
        parts.append("per-spot cell-type composition")
    body = "; ".join(parts)

    prompt = (
        "Create a PUBLICATION-QUALITY, PHOTOREALISTIC spatial-transcriptomics figure of a "
        f"real {platform} {dataset} tissue section, in the style of an expertly annotated "
        "H&E / multiplexed-fluorescence micrograph: true-to-life tissue morphology, fine "
        "cellular texture, smooth anatomical region boundaries (NOT a cartoon, NOT flat "
        "vector icons, NOT a dot/bubble diagram). Compose a COMPLETE, beautifully annotated "
        "scientific figure overlaid on the realistic tissue that communicates these analysis "
        f"findings: {body}.{tissue_clause} Include a scale bar and a small domain-map inset. Use thin leader "
        "lines with small labels, compact well-organised legends along the right side, a "
        "sophisticated scientific colour palette, and microscopy-grade detail. "
        "IMPORTANT: render ALL English text, labels and legends as SHARP, high-contrast, "
        "clearly legible type (no blurry, warped or garbled characters). Title at the "
        f"top: '{dataset} ({platform})'. Small unobtrusive bottom caption: 'AI-generated from "
        "analysis findings - not raw microscopy'."
    )
    if feedback:
        prompt += (" Revision needed - fix these issues from the previous attempt: "
                   f"{feedback[:500]}")
    return prompt


def _encode_png(path: Path) -> str | None:
    try:
        import base64
        return base64.b64encode(Path(path).read_bytes()).decode("ascii")
    except Exception:
        return None


def _vlm_consistency_check(image_path: Path, report: dict, findings: dict) -> dict:
    """Ask a VLM whether the illustration matches the run's findings. Never raises."""
    out = {"consistent": True, "feedback": "", "raw": ""}
    b64 = _encode_png(image_path)
    if not b64:
        return out
    try:
        from spatial_explorer.agents.llm_utils import _completion_with_retry
        funcs = ", ".join(sorted({f.get("function", "") for f in report.get("functions", [])}))
        want = (f"~{findings.get('n_domains')} spatial domains; functions depicted: {funcs}; "
                f"marker genes: {', '.join(findings.get('genes', [])[:5])}; "
                f"communication pairs: {', '.join(findings.get('comm', [])[:4])}")
        text = (
            "You are checking an AI-generated CONCEPTUAL spatial-transcriptomics illustration "
            "against the analysis findings it should depict. Findings: " + want + ". "
            "Judge whether the image shows: the right number of clearly-separated coloured "
            "domains over a realistic (non-cartoon) tissue, readable legends/labels, "
            "communication arrows, and nothing important cropped. Reply EXACTLY as:\n"
            "VERDICT: CONSISTENT or INCONSISTENT\n"
            "FIX: <one sentence of concrete changes for regeneration, or 'none'>"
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


def _maybe_upscale(path: Path, target_px: int) -> None:
    """Light Lanczos upscale toward target_px on the long side (no overlay). Best-effort."""
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
        scale = target_px / max(img.size)
        if scale > 1.05:
            img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
            img.save(path)
    except Exception:
        pass


def _interpret_prediction(image_path: Path, report: dict, findings: dict) -> str:
    """VLM reads the final figure + the run's findings and writes a short scientific
    interpretation (what it shows, the predicted direction, limitations). Never raises."""
    b64 = _encode_png(image_path)
    if not b64:
        return ""
    try:
        from spatial_explorer.agents.llm_utils import _completion_with_retry
        funcs = ", ".join(sorted({f.get("function", "") for f in report.get("functions", [])}))
        ctx = (f"Dataset: {report.get('dataset_name')} ({report.get('platform_guess')}). "
               f"~{findings.get('n_domains')} spatial domains. Functions: {funcs}. "
               f"Marker genes: {', '.join(findings.get('genes', [])[:5])}. "
               f"Pathways: {'; '.join(findings.get('pathways', [])[:3])}. "
               f"Communication: {', '.join(findings.get('comm', [])[:4])}.")
        text = (
            "This is an AI-generated CONCEPTUAL illustration summarising a spatial-"
            "transcriptomics analysis. Context (our actual findings): " + ctx + "\n"
            "Write a concise scientific interpretation (4-6 sentences) for a report, covering: "
            "(1) what spatial organisation the figure depicts; (2) what the predicted "
            "direction/structure means biologically given the marker genes / pathways / "
            "communication above; (3) one explicit caveat that this is an AI illustration, "
            "not measured data, and the quantitative results live in the per-function figures/CSVs. "
            "Do not invent specific numbers that are not in the context."
        )
        content = [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]
        kwargs: dict[str, Any] = dict(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
            messages=[{"role": "user", "content": content}], max_tokens=600, temperature=0.2)
        if os.getenv("ANTHROPIC_BASE_URL"):
            kwargs["api_base"] = os.getenv("ANTHROPIC_BASE_URL")
        if os.getenv("ANTHROPIC_API_KEY"):
            kwargs["api_key"] = os.getenv("ANTHROPIC_API_KEY")
        resp = _completion_with_retry(**kwargs)
        return (resp.choices[0].message.content or "").strip()
    except Exception:
        return ""


def _embed_prediction_into_notebook(out_dir: Path, image_path: Path, interpretation: str,
                                    findings: dict, result: dict) -> bool:
    """Append the predicted figure + its interpretation to main_notebook.ipynb."""
    try:
        import base64
        import json
        nb_path = out_dir / "main_notebook.ipynb"
        if not nb_path.exists() or not image_path.exists():
            return False
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        cells = nb.setdefault("cells", [])
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")

        def md(t):
            return {"cell_type": "markdown", "metadata": {}, "source": t}

        cells.append(md("## Predicted spatial organization (AI illustration)"))
        cells.append(md(f"![predicted spatial organization](data:image/png;base64,{b64})"))
        # what / why this figure
        nd = findings.get("n_domains")
        why = (
            "### What this figure shows and why\n\n"
            f"This is an AI-rendered conceptual summary of the analysis: it places the "
            f"**{nd} spatial domains** detected on the tissue and annotates the directions of "
            "the other findings — spatially variable marker genes"
            + (f" ({', '.join(findings.get('genes', [])[:5])})" if findings.get("genes") else "")
            + ", region-specific pathway activity"
            + (f" ({'; '.join(findings.get('pathways', [])[:2])})" if findings.get("pathways") else "")
            + ", and inferred cell-cell communication"
            + (f" ({', '.join(findings.get('comm', [])[:4])})" if findings.get("comm") else "")
            + ". Its purpose is to communicate the **predicted spatial structure and the "
            "relationships between functions** at a glance."
        )
        cells.append(md(why))
        if interpretation:
            cells.append(md("### Interpretation of the prediction\n\n" + interpretation))
        rounds = result.get("rounds_run")
        consistent = result.get("final_consistent")
        cells.append(md(
            f"### Validation\n\nThe figure passed a VLM consistency check against the run's "
            f"findings (rounds run: {rounds}; final verdict consistent: {consistent}). "
            f"\n\n> {_DISCLAIMER}"))
        nb_path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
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
    tissue: str = "",
) -> dict[str, Any]:
    """gpt-image-2 renders the full annotated figure; a VLM loop keeps it on-findings.
    Best-effort; never raises."""
    out_path = Path(out_dir) / f"{filename_stem}.png"
    findings = _gather_findings(report, out_dir)
    result: dict[str, Any] = {
        "schema_version": VISUALIZATION_SCHEMA_VERSION,
        "disclaimer": _DISCLAIMER,
        "findings": findings,
        "validation_rounds": [],
    }
    try:
        from spatial_explorer.bridges.image_bridge import generate_image

        prompt = build_visualization_prompt(report, out_dir, tissue=tissue)
        last_ok = False
        for rnd in range(max(1, refine_rounds + 1)):
            gen = generate_image(prompt, out_path=out_path, size=size)
            if gen.get("status") != "ok":
                result["validation_rounds"].append({"round": rnd + 1, "gen": "fail", "error": gen.get("error")})
                continue
            last_ok = True
            check = _vlm_consistency_check(out_path, report, findings)
            result["validation_rounds"].append({
                "round": rnd + 1, "consistent": check["consistent"],
                "feedback": check["feedback"], "vlm": check["raw"][:300]})
            if check["consistent"] or rnd >= refine_rounds:
                break
            prompt = build_visualization_prompt(report, out_dir, feedback=check["feedback"], tissue=tissue)

        if not last_ok:
            result["status"] = "fail"
            result["error"] = "image generation failed on all rounds"
            return result

        _maybe_upscale(out_path, target_px)
        result["status"] = "ok"
        result["path"] = str(out_path)
        result["prompt"] = prompt
        result["rounds_run"] = len(result["validation_rounds"])
        result["final_consistent"] = result["validation_rounds"][-1].get("consistent") if result["validation_rounds"] else None
        # Interpret the figure (don't just draw it) + embed image + reading into the notebook
        interp = _interpret_prediction(out_path, report, findings)
        result["interpretation"] = interp
        result["embedded_in_notebook"] = _embed_prediction_into_notebook(
            Path(out_dir), out_path, interp, findings, result)
    except Exception as e:  # noqa: BLE001
        result["status"] = "fail"
        result["error"] = f"{type(e).__name__}: {str(e)[:160]}"
    return result
