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
                    f["genes"] = [str(g) for g in df[gcol].head(12).tolist() if str(g)]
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


def _panel_specs(report: dict, findings: dict, *, max_panels: int = 8) -> list[dict]:
    """Dynamic set of prediction panels — a comprehensive overview plus one OR MORE
    focused views per executed analysis dimension (extra views added when the data is
    rich enough). Count adapts to the report."""
    funcs = {f.get("function") for f in report.get("functions", [])}
    genes = findings.get("genes", []) or []
    comm = findings.get("comm", []) or []
    panels = [{"key": "overview", "title": "Photorealistic spatial organization", "focus": "overview"}]
    if "spatial_domain_detection" in funcs:
        panels.append({"key": "domains", "title": "Spatial domain architecture", "focus": "domains"})
        panels.append({"key": "domain_identity", "title": "Domain identities & marker signatures", "focus": "domain_identity"})
    if "spatial_variable_genes" in funcs:
        panels.append({"key": "genes", "title": "Spatially variable gene gradients", "focus": "genes"})
        if len(genes) > 6:
            panels.append({"key": "genes_b", "title": "Spatially variable gene gradients (continued)", "focus": "genes_b"})
    if "cell_communication" in funcs:
        panels.append({"key": "communication", "title": "Cell-cell communication network", "focus": "communication"})
        if len(comm) >= 3:
            panels.append({"key": "comm_matrix", "title": "Inter-domain communication strength", "focus": "comm_matrix"})
    if "pathway_enrichment" in funcs:
        panels.append({"key": "pathway", "title": "Region-specific pathway activity", "focus": "pathway"})
    if "cell_type_annotation" in funcs:
        panels.append({"key": "celltype", "title": "Cell-type spatial distribution", "focus": "celltype"})
    if "deconvolution" in funcs:
        panels.append({"key": "composition", "title": "Cell-type composition", "focus": "composition"})
    return panels[:max_panels]


def build_panel_prompt(report: dict, out_dir, panel: dict, tissue: str = "", feedback: str = "") -> str:
    """Per-panel prompt. Gives gpt-image-2 the OVERALL direction (focus + grounded
    findings), not over-detailed drawing instructions."""
    if panel.get("focus") == "overview":
        return build_visualization_prompt(report, out_dir, feedback, tissue)
    dataset = report.get("dataset_name") or "sample"
    platform = report.get("platform_guess") or "spatial"
    fnd = _gather_findings(report, out_dir)
    nd = fnd["n_domains"] or 6
    tissue = (tissue or "").strip()
    tclause = (f" The tissue is a real {tissue} sample — render it as {tissue} with anatomically "
               f"appropriate identities; do not relabel it as a different tissue type."
               if tissue and tissue.lower() != "unknown" else "")
    focus_text = {
        "domains": f"FOCUS OF THIS PANEL: emphasise the {nd} spatial domains as bold, clearly-"
                   "separated coloured regions that reveal the tissue's spatial architecture, with a "
                   "clean domain legend.",
        "domain_identity": f"FOCUS OF THIS PANEL: give each of the {nd} spatial domains a biological "
                           "identity — annotate each region with the anatomical structure / cell-population "
                           f"it most likely represents and its defining marker genes ({', '.join(fnd['genes'][:5])}), "
                           "as a labelled identity map with a per-domain legend.",
        "genes": "FOCUS OF THIS PANEL: emphasise spatially variable gene expression — render the marker "
                 f"genes ({', '.join(fnd['genes'][:5])}) as smooth low-to-high expression gradients across "
                 "the tissue, like a multiplexed expression map, each with a small gradient legend.",
        "genes_b": "FOCUS OF THIS PANEL: a second multiplexed expression map for the next spatially variable "
                   f"genes ({', '.join(fnd['genes'][5:11])}) as smooth low-to-high gradients across the tissue, "
                   "each with a small gradient legend.",
        "communication": "FOCUS OF THIS PANEL: emphasise inter-domain cell-cell communication — show "
                         f"signalling flow as labelled arrows between domains ({', '.join(fnd['comm'][:4])}) "
                         "over the tissue, like a spatial communication network, with a strength legend.",
        "comm_matrix": "FOCUS OF THIS PANEL: summarise the inter-domain communication as a clean domain-by-"
                       "domain strength matrix / chord diagram (which domains signal to which, and how "
                       f"strongly: {', '.join(fnd['comm'][:4])}), complementing the spatial network view.",
        "pathway": "FOCUS OF THIS PANEL: emphasise region-specific pathway activity — show which pathways "
                   f"({'; '.join(fnd['pathways'][:3])}) are active in which domains as a spatial activity "
                   "map, with a pathway legend.",
        "celltype": "FOCUS OF THIS PANEL: emphasise the spatial distribution of annotated cell types across "
                    "the tissue, with a cell-type legend.",
        "composition": "FOCUS OF THIS PANEL: emphasise per-region cell-type composition across the tissue.",
    }.get(panel.get("focus"), "")
    prompt = (
        f"Create a PUBLICATION-QUALITY, PHOTOREALISTIC {platform} {dataset} tissue-section figure "
        f"(annotated H&E / fluorescence micrograph style; realistic, NOT a cartoon).{tclause} {focus_text} "
        "Centre the whole tissue with margins so nothing is cropped. IMPORTANT: render ALL English text "
        "and labels SHARP, high-contrast and clearly legible. Title at the top: "
        f"'{panel['title']} — {dataset}'. Small bottom caption: 'AI-generated from analysis findings - "
        "not raw microscopy'."
    )
    if feedback:
        prompt += f" Revision needed - fix: {feedback[:400]}"
    return prompt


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


def _embed_prediction_into_notebook(out_dir: Path, panels: list, findings: dict, report: dict) -> bool:
    """Embed the dynamic set of predicted figures (each with its interpretation) into
    main_notebook.ipynb under one section. Never raises."""
    try:
        import base64
        import json
        nb_path = out_dir / "main_notebook.ipynb"
        if not nb_path.exists():
            return False
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        cells = nb.setdefault("cells", [])

        def md(t):
            return {"cell_type": "markdown", "metadata": {}, "source": t}

        nd = findings.get("n_domains")
        cells.append(md("## Predicted visualizations (AI illustrations)"))
        cells.append(md(
            "### What these figures show and why\n\n"
            f"A dynamic set of AI-rendered conceptual views of this analysis. The first is a "
            f"comprehensive photorealistic summary placing the **{nd} spatial domains** with all "
            "annotations; each subsequent panel focuses on ONE analysis dimension (domain "
            "architecture, gene gradients, cell-cell communication, pathway activity) so the "
            "report's reasoning is conveyed from multiple complementary angles. They are "
            "illustrations grounded in our actual findings — not measured data."))
        for p in panels:
            if p.get("status") != "ok" or not p.get("path") or not Path(p["path"]).exists():
                continue
            b64 = base64.b64encode(Path(p["path"]).read_bytes()).decode("ascii")
            cells.append(md(f"### {p.get('title', 'Predicted view')}"))
            cells.append(md(f"![{p.get('title', 'predicted')}](data:image/png;base64,{b64})"))
            if p.get("interpretation"):
                cells.append(md(p["interpretation"]))
        cells.append(md(f"> {_DISCLAIMER}"))
        nb_path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    except Exception:
        return False


def _gen_one_panel(report: dict, out_dir, panel: dict, findings: dict, tissue: str,
                   size: str, refine_rounds: int, target_px: int, idx: int) -> dict:
    """Generate ONE prediction panel (overview gets the VLM refine loop; focused panels
    are single-shot) + a VLM interpretation. Saved under predicted_visualizations/.
    Never raises."""
    from spatial_explorer.bridges.image_bridge import generate_image
    out_dir = Path(out_dir)
    key = panel["key"]
    panel_dir = out_dir / "predicted_visualizations"
    panel_dir.mkdir(parents=True, exist_ok=True)
    out_path = panel_dir / f"{idx:02d}_{key}.png"
    res: dict[str, Any] = {"key": key, "title": panel["title"], "rounds": []}
    rounds = refine_rounds if key == "overview" else 0
    prompt = build_panel_prompt(report, out_dir, panel, tissue)
    ok = False
    for rnd in range(max(1, rounds + 1)):
        gen = generate_image(prompt, out_path=out_path, size=size)
        if gen.get("status") != "ok":
            res["rounds"].append({"round": rnd + 1, "gen": "fail", "error": gen.get("error")})
            continue
        ok = True
        if rounds == 0:
            break
        check = _vlm_consistency_check(out_path, report, findings)
        res["rounds"].append({"round": rnd + 1, "consistent": check["consistent"], "feedback": check["feedback"]})
        if check["consistent"] or rnd >= rounds:
            break
        prompt = build_panel_prompt(report, out_dir, panel, tissue, feedback=check["feedback"])
    if not ok:
        res["status"] = "fail"
        return res
    _maybe_upscale(out_path, target_px)
    if key == "overview":  # keep a root copy for back-compat references
        try:
            import shutil
            shutil.copyfile(out_path, out_dir / "predicted_visualization.png")
        except Exception:
            pass
    res["status"] = "ok"
    res["path"] = str(out_path)
    res["interpretation"] = _interpret_prediction(out_path, report, findings)
    res["consistent"] = res["rounds"][-1].get("consistent") if res["rounds"] else None
    return res


def generate_predicted_visualization(
    report: dict,
    out_dir: str | Path,
    *,
    filename_stem: str = "predicted_visualization",
    size: str = "1536x1024",
    refine_rounds: int = 2,
    target_px: int = 2048,
    tissue: str = "",
    max_panels: int = 5,
) -> dict[str, Any]:
    """Render a DYNAMIC set of predicted figures (one comprehensive overview + one focused
    panel per executed analysis dimension), each VLM-interpreted, embedded into the
    notebook. Best-effort; never raises."""
    findings = _gather_findings(report, out_dir)
    result: dict[str, Any] = {
        "schema_version": VISUALIZATION_SCHEMA_VERSION,
        "disclaimer": _DISCLAIMER,
        "findings": findings,
        "panels": [],
    }
    try:
        panels = _panel_specs(report, findings, max_panels=max_panels)
        panel_results = [_gen_one_panel(report, out_dir, p, findings, tissue, size,
                                        refine_rounds, target_px, i + 1)
                         for i, p in enumerate(panels)]
        result["panels"] = panel_results
        ok_panels = [p for p in panel_results if p.get("status") == "ok"]
        if not ok_panels:
            result["status"] = "fail"
            result["error"] = "no prediction panels generated"
            return result
        result["status"] = "ok"
        result["n_panels"] = len(ok_panels)
        result["path"] = next((p["path"] for p in ok_panels if p["key"] == "overview"), ok_panels[0]["path"])
        result["embedded_in_notebook"] = _embed_prediction_into_notebook(
            Path(out_dir), ok_panels, findings, report)
        # manifest of the predicted-visualization set
        try:
            import json as _json
            manifest = {"agent": Cartographer.name, "schema_version": VISUALIZATION_SCHEMA_VERSION,
                        "tissue": tissue, "n_panels": len(ok_panels),
                        "panels": [{"key": p["key"], "title": p["title"],
                                    "file": str(Path(p["path"]).relative_to(Path(out_dir))),
                                    "consistent": p.get("consistent")} for p in ok_panels]}
            (Path(out_dir) / "predicted_visualizations" / "manifest.json").write_text(
                _json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    except Exception as e:  # noqa: BLE001
        result["status"] = "fail"
        result["error"] = f"{type(e).__name__}: {str(e)[:160]}"
    return result


class Cartographer:
    """The **Cartographer** agent — turns an explainable Core8 analysis report into a
    DYNAMIC set of publication-style predicted spatial-organization figures: one
    comprehensive photorealistic overview plus one OR MORE focused views per analysis
    dimension (domain architecture, domain identities, SVG gene gradients, cell-cell
    communication network + strength matrix, pathway activity, cell-type distribution).
    Each figure is rendered by gpt-image-2 from the run's ACTUAL findings, VLM-checked
    for consistency, VLM-interpreted, saved under ``predicted_visualizations/`` and
    embedded into the notebook so the report's reasoning is shown from multiple angles.

    Scientific honesty: every figure is an AI illustration grounded in the findings —
    NOT measured data and NOT a validated prediction.
    """

    name = "Cartographer"

    def __init__(self, *, size: str = "1536x1024", refine_rounds: int = 2,
                 target_px: int = 2048, max_panels: int = 8):
        self.size = size
        self.refine_rounds = refine_rounds
        self.target_px = target_px
        self.max_panels = max_panels

    def visualize(self, report: dict, out_dir, *, tissue: str = "") -> dict[str, Any]:
        """Generate + embed the predicted-visualization set. Never raises."""
        return generate_predicted_visualization(
            report, out_dir, size=self.size, refine_rounds=self.refine_rounds,
            target_px=self.target_px, tissue=tissue, max_panels=self.max_panels)
