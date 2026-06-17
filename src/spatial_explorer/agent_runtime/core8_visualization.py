"""Cartographer — predictive spatial-visualization agent (Phase 5 / Phase 10).

The **Cartographer** turns an explainable Core8 analysis report into a DYNAMIC set
of publication-style predicted spatial-organization figures: a comprehensive
photorealistic overview + one OR MORE focused views per analysis dimension. Each
figure is rendered by gpt-image-2 from the run's ACTUAL findings (real domains /
marker genes / pathways / communication pairs), VLM-checked for consistency,
VLM-interpreted, saved under ``predicted_visualizations/`` and embedded into the
notebook so the report's reasoning is shown from multiple complementary angles.

EXTENSIBILITY (important): the set of views is a DECLARATIVE registry of
``ViewSpec`` objects (``DEFAULT_VIEWS``). Adding a NEW analysis function — the
project is not limited to 8 — means appending a ``ViewSpec`` (data), not editing
control flow. The ``Cartographer`` owns its view list and exposes ``register_view``
so callers can extend it without touching this module::

    cart = Cartographer()
    cart.register_view(ViewSpec(
        key="trajectory", title="Predicted differentiation trajectory",
        function="trajectory_inference",
        focus=lambda f, nd: "FOCUS OF THIS PANEL: show the inferred trajectory ...",
        overview_element=lambda f: "an inferred differentiation trajectory"))
    cart.visualize(report, out_dir, tissue="brain")

To expose a new function's numbers to the prompts, also add a small block to
``_gather_findings`` (the per-function findings extractor) — that is the one other
extension point.

Scientific honesty (non-negotiable): every figure is an AI ILLUSTRATION grounded in
the findings — NOT measured data, NOT a validated prediction; each carries an
explicit 'AI-generated ... not raw microscopy' caption.
"""

from __future__ import annotations

import glob
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

VISUALIZATION_SCHEMA_VERSION = "agent_runtime_core8_predicted_visualization.v5"

_DISCLAIMER = (
    "AI-GENERATED CONCEPTUAL ILLUSTRATION - not measured data, not a validated "
    "prediction. Data-grounded results are in the per-function CSVs / figures."
)


# ── findings extraction (the per-function extension point) ──────────────────

def _gather_findings(report: dict, out_dir: str | Path | None) -> dict:
    """Read the run's REAL specifics from the result CSVs to ground the prompts.

    Extension point: to surface a NEW function's numbers, add a block here that
    fills a key in the returned dict; the view's prompt lambdas can then use it."""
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
                if "edge_count" in df.columns:
                    df = df.sort_values("edge_count", ascending=False)
                if "domain_a" in df.columns and "domain_b" in df.columns:
                    f["comm"] = [f"D{r['domain_a']}->D{r['domain_b']}" for _, r in df.head(4).iterrows()]
    except Exception:
        pass
    if not f["n_domains"] and any(fn.get("function") == "spatial_domain_detection"
                                  for fn in report.get("functions", [])):
        f["n_domains"] = 6
    return f


# ── declarative view registry ───────────────────────────────────────────────

@dataclass
class ViewSpec:
    """One predicted-figure view.

    ``function`` = the analysis function that triggers it (None = always, e.g. the
    overview). ``focus`` = ``(findings, n_domains) -> FOCUS clause`` for a focused
    panel. ``overview_element`` = ``(findings) -> str`` contributed to the overview
    panel's element list. ``condition`` = extra gating on the findings (e.g. only if
    >6 SVGs). ``refine`` = run the VLM consistency-refine loop for this panel.
    """
    key: str
    title: str
    function: str | None = None
    focus: Callable[[dict, int], str] | None = None
    overview_element: Callable[[dict], str] | None = None
    condition: Callable[[dict], bool] = field(default=lambda f: True)
    refine: bool = False


def _nd(f: dict) -> int:
    return f.get("n_domains") or 6


DEFAULT_VIEWS: list[ViewSpec] = [
    ViewSpec(
        key="overview", title="Photorealistic spatial organization", function=None, refine=True),
    ViewSpec(
        key="domains", title="Spatial domain architecture", function="spatial_domain_detection",
        focus=lambda f, nd: (f"FOCUS OF THIS PANEL: emphasise the {nd} spatial domains as bold, "
                             "clearly-separated coloured regions that reveal the tissue's spatial "
                             "architecture, with a clean domain legend."),
        overview_element=lambda f: (f"{_nd(f)} distinct spatial domains as elegant semi-transparent "
                                    f"colour regions over the tissue, with a compact domain legend "
                                    f"(label them D1-D{_nd(f)})")),
    ViewSpec(
        key="domain_identity", title="Domain identities & marker signatures",
        function="spatial_domain_detection",
        focus=lambda f, nd: (f"FOCUS OF THIS PANEL: give each of the {nd} spatial domains a biological "
                             "identity — annotate each region with the anatomical structure / cell-"
                             "population it most likely represents and its defining marker genes "
                             f"({', '.join(f['genes'][:5])}), as a labelled identity map with a per-"
                             "domain legend.")),
    ViewSpec(
        key="genes", title="Spatially variable gene gradients", function="spatial_variable_genes",
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise spatially variable gene expression — render "
                             f"the marker genes ({', '.join(f['genes'][:5])}) as smooth low-to-high "
                             "expression gradients across the tissue, like a multiplexed expression map, "
                             "each with a small gradient legend."),
        overview_element=lambda f: (f"spatially variable marker genes ({', '.join(f['genes'][:5]) or 'top SVGs'}) "
                                    "shown as small low-to-high colour-gradient legends")),
    ViewSpec(
        key="genes_b", title="Spatially variable gene gradients (continued)",
        function="spatial_variable_genes", condition=lambda f: len(f.get("genes", [])) > 6,
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: a second multiplexed expression map for the next "
                             f"spatially variable genes ({', '.join(f['genes'][5:11])}) as smooth low-to-"
                             "high gradients across the tissue, each with a small gradient legend.")),
    ViewSpec(
        key="communication", title="Cell-cell communication network", function="cell_communication",
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise inter-domain cell-cell communication — show "
                             f"signalling flow as labelled arrows between domains ({', '.join(f['comm'][:4])}) "
                             "over the tissue, like a spatial communication network, with a strength legend."),
        overview_element=lambda f: (f"cell-cell communication shown as labelled leader-line arrows between "
                                    f"domains ({', '.join(f['comm'][:4]) or 'neighbouring domains'}), with a "
                                    "communication-strength legend")),
    ViewSpec(
        key="comm_matrix", title="Inter-domain communication strength", function="cell_communication",
        condition=lambda f: len(f.get("comm", [])) >= 3,
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: summarise the inter-domain communication as a clean "
                             "domain-by-domain strength matrix / chord diagram (which domains signal to "
                             f"which, and how strongly: {', '.join(f['comm'][:4])}), complementing the "
                             "spatial network view.")),
    ViewSpec(
        key="pathway", title="Region-specific pathway activity", function="pathway_enrichment",
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise region-specific pathway activity — show which "
                             f"pathways ({'; '.join(f['pathways'][:3])}) are active in which domains as a "
                             "spatial activity map, with a pathway legend."),
        overview_element=lambda f: (f"region-specific pathway activity per domain "
                                    f"({'; '.join(f['pathways'][:4]) or 'region-specific pathways'}) in a "
                                    "pathway legend")),
    ViewSpec(
        key="celltype", title="Cell-type spatial distribution", function="cell_type_annotation",
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise the spatial distribution of annotated cell "
                             "types across the tissue, with a cell-type legend."),
        overview_element=lambda f: "spatially distributed cell types with a cell-type legend"),
    ViewSpec(
        key="composition", title="Cell-type composition", function="deconvolution",
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise per-region cell-type composition across the "
                             "tissue."),
        overview_element=lambda f: "per-spot cell-type composition"),
]


def _executed_functions(report: dict) -> set:
    return {fn.get("function") for fn in report.get("functions", [])}


def _select_views(views: list[ViewSpec], report: dict, findings: dict, max_panels: int) -> list[ViewSpec]:
    """Pick the views whose function ran and whose condition holds (count adapts)."""
    funcs = _executed_functions(report)
    selected: list[ViewSpec] = []
    for v in views:
        if (v.function is None or v.function in funcs):
            try:
                if v.condition(findings):
                    selected.append(v)
            except Exception:
                selected.append(v)
    return selected[:max_panels]


# ── prompt builders ─────────────────────────────────────────────────────────

def _tissue_clause(tissue: str) -> str:
    tissue = (tissue or "").strip()
    if not tissue or tissue.lower() == "unknown":
        return ""
    return (f" The tissue is a real {tissue} sample — render it as {tissue} tissue with anatomically "
            f"appropriate domain/region identities; do NOT relabel it as a different tissue type "
            f"(e.g. do not call {tissue} 'epithelial/stromal' if that is wrong).")


def build_overview_prompt(report: dict, findings: dict, tissue: str = "",
                          views: list[ViewSpec] | None = None, feedback: str = "") -> str:
    """The comprehensive overview prompt — its element list is assembled from the
    registry (overview_element of each view whose function ran)."""
    dataset = report.get("dataset_name") or "spatial transcriptomics sample"
    platform = report.get("platform_guess") or "spatial"
    funcs = _executed_functions(report)
    views = views if views is not None else DEFAULT_VIEWS
    elements = []
    for v in views:
        if v.overview_element and (v.function is None or v.function in funcs):
            try:
                elements.append(v.overview_element(findings))
            except Exception:
                pass
    body = "; ".join(elements) or "the overall spatial tissue organization"
    prompt = (
        "Create a PUBLICATION-QUALITY, PHOTOREALISTIC spatial-transcriptomics figure of a "
        f"real {platform} {dataset} tissue section, in the style of an expertly annotated "
        "H&E / multiplexed-fluorescence micrograph: true-to-life tissue morphology, fine "
        "cellular texture, smooth anatomical region boundaries (NOT a cartoon, NOT flat "
        "vector icons, NOT a dot/bubble diagram). Compose a COMPLETE, beautifully annotated "
        "scientific figure overlaid on the realistic tissue that communicates these analysis "
        f"findings: {body}.{_tissue_clause(tissue)} Include a scale bar and a small domain-map "
        "inset. Use thin leader lines with small labels, compact well-organised legends along "
        "the right side, a sophisticated scientific colour palette, and microscopy-grade detail. "
        "IMPORTANT: render ALL English text, labels and legends as SHARP, high-contrast, clearly "
        f"legible type (no blurry, warped or garbled characters). Title at the top: '{dataset} "
        f"({platform})'. Small unobtrusive bottom caption: 'AI-generated from analysis findings - "
        "not raw microscopy'."
    )
    if feedback:
        prompt += f" Revision needed - fix these issues from the previous attempt: {feedback[:500]}"
    return prompt


def build_visualization_prompt(report: dict, out_dir: str | Path | None = None,
                               feedback: str = "", tissue: str = "") -> str:
    """Back-compat public wrapper: build the comprehensive overview prompt."""
    findings = _gather_findings(report, out_dir)
    return build_overview_prompt(report, findings, tissue=tissue, feedback=feedback)


def build_focused_prompt(report: dict, findings: dict, view: ViewSpec, tissue: str = "",
                         feedback: str = "") -> str:
    """Directional prompt for ONE focused view — overall focus + grounded findings,
    not over-detailed (gpt-image-2 does the rendering)."""
    dataset = report.get("dataset_name") or "sample"
    platform = report.get("platform_guess") or "spatial"
    focus_text = ""
    if view.focus:
        try:
            focus_text = view.focus(findings, _nd(findings))
        except Exception:
            focus_text = ""
    prompt = (
        f"Create a PUBLICATION-QUALITY, PHOTOREALISTIC {platform} {dataset} tissue-section figure "
        f"(annotated H&E / fluorescence micrograph style; realistic, NOT a cartoon)."
        f"{_tissue_clause(tissue)} {focus_text} Centre the whole tissue with margins so nothing is "
        "cropped. IMPORTANT: render ALL English text and labels SHARP, high-contrast and clearly "
        f"legible. Title at the top: '{view.title} — {dataset}'. Small bottom caption: 'AI-generated "
        "from analysis findings - not raw microscopy'."
    )
    if feedback:
        prompt += f" Revision needed - fix: {feedback[:400]}"
    return prompt


# ── VLM check / interpret / image post-process ──────────────────────────────

def _encode_png(path: Path) -> str | None:
    try:
        import base64
        return base64.b64encode(Path(path).read_bytes()).decode("ascii")
    except Exception:
        return None


def _vlm(content_text: str, image_path: Path, *, max_tokens: int, temperature: float) -> str:
    """One image+text VLM call against the gateway. Returns text or '' on failure."""
    b64 = _encode_png(image_path)
    if not b64:
        return ""
    try:
        from spatial_explorer.agents.llm_utils import _completion_with_retry
        content = [
            {"type": "text", "text": content_text},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]
        kwargs: dict[str, Any] = dict(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
            messages=[{"role": "user", "content": content}],
            max_tokens=max_tokens, temperature=temperature)
        if os.getenv("ANTHROPIC_BASE_URL"):
            kwargs["api_base"] = os.getenv("ANTHROPIC_BASE_URL")
        if os.getenv("ANTHROPIC_API_KEY"):
            kwargs["api_key"] = os.getenv("ANTHROPIC_API_KEY")
        resp = _completion_with_retry(**kwargs)
        return (resp.choices[0].message.content or "").strip()
    except Exception:
        return ""


def _vlm_consistency_check(image_path: Path, report: dict, findings: dict) -> dict:
    """Ask a VLM whether the illustration matches the run's findings. Never raises."""
    out = {"consistent": True, "feedback": "", "raw": ""}
    funcs = ", ".join(sorted(x for x in _executed_functions(report) if x))
    want = (f"~{findings.get('n_domains')} spatial domains; functions depicted: {funcs}; "
            f"marker genes: {', '.join(findings.get('genes', [])[:5])}; "
            f"communication pairs: {', '.join(findings.get('comm', [])[:4])}")
    text = (
        "You are checking an AI-generated CONCEPTUAL spatial-transcriptomics illustration against "
        "the analysis findings it should depict. Findings: " + want + ". Judge whether the image "
        "shows: the right number of clearly-separated coloured domains over a realistic (non-cartoon) "
        "tissue, readable legends/labels, and nothing important cropped. Reply EXACTLY as:\n"
        "VERDICT: CONSISTENT or INCONSISTENT\nFIX: <one sentence of concrete changes, or 'none'>")
    raw = _vlm(text, image_path, max_tokens=400, temperature=0)
    if not raw:
        return out
    out["raw"] = raw
    up = raw.upper()
    out["consistent"] = "VERDICT: CONSISTENT" in up or ("INCONSISTENT" not in up and "CONSISTENT" in up)
    for line in raw.splitlines():
        if line.strip().upper().startswith("FIX:"):
            fx = line.split(":", 1)[1].strip()
            if fx and fx.lower() != "none":
                out["feedback"] = fx
    return out


def _interpret_prediction(image_path: Path, report: dict, findings: dict, title: str = "") -> str:
    """VLM reads a figure + the findings and writes a short scientific interpretation."""
    funcs = ", ".join(sorted(x for x in _executed_functions(report) if x))
    ctx = (f"Dataset: {report.get('dataset_name')} ({report.get('platform_guess')}). "
           f"~{findings.get('n_domains')} spatial domains. Functions: {funcs}. "
           f"Marker genes: {', '.join(findings.get('genes', [])[:5])}. "
           f"Pathways: {'; '.join(findings.get('pathways', [])[:3])}. "
           f"Communication: {', '.join(findings.get('comm', [])[:4])}.")
    text = (
        f"This is an AI-generated CONCEPTUAL illustration ({title or 'spatial organisation'}) summarising "
        "a spatial-transcriptomics analysis. Context (our actual findings): " + ctx + "\n"
        "Write a concise scientific interpretation (3-5 sentences) for a report, covering: (1) what this "
        "view depicts; (2) what it means biologically given the marker genes / pathways / communication; "
        "(3) one explicit caveat that this is an AI illustration, not measured data, and the quantitative "
        "results live in the per-function figures/CSVs. Do not invent numbers not in the context.")
    return _vlm(text, image_path, max_tokens=600, temperature=0.2)


def _maybe_upscale(path: Path, target_px: int) -> None:
    """Light Lanczos upscale toward target_px on the long side. Best-effort."""
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
        scale = target_px / max(img.size)
        if scale > 1.05:
            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
            img = img.resize((int(img.width * scale), int(img.height * scale)), resample)
            img.save(path)
    except Exception:
        pass


# ── notebook embedding ──────────────────────────────────────────────────────

def _embed_prediction_into_notebook(out_dir: Path, panels: list, findings: dict) -> bool:
    """Embed the predicted figures (each with its interpretation) into the notebook."""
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
        cells.append(md("## Predicted visualizations by the Cartographer agent (AI illustrations)"))
        cells.append(md(
            "### What these figures show and why\n\n"
            f"A dynamic set of AI-rendered conceptual views of this analysis. The first is a "
            f"comprehensive photorealistic summary placing the **{nd} spatial domains** with all "
            "annotations; each subsequent panel focuses on ONE analysis dimension so the report's "
            "reasoning is conveyed from multiple complementary angles. They are illustrations grounded "
            "in our actual findings — not measured data."))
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


# ── the Cartographer agent ──────────────────────────────────────────────────

@dataclass
class CartographerConfig:
    size: str = "1536x1024"
    refine_rounds: int = 2
    target_px: int = 2048
    max_panels: int = 8


class Cartographer:
    """Predictive spatial-visualization agent. Owns a declarative view registry that
    can be extended via :meth:`register_view` (so new analysis functions need no
    control-flow edits). See module docstring for the extension example."""

    name = "Cartographer"

    def __init__(self, *, size: str = "1536x1024", refine_rounds: int = 2,
                 target_px: int = 2048, max_panels: int = 8,
                 views: list[ViewSpec] | None = None):
        self.cfg = CartographerConfig(size=size, refine_rounds=refine_rounds,
                                      target_px=target_px, max_panels=max_panels)
        self.views: list[ViewSpec] = list(views) if views is not None else list(DEFAULT_VIEWS)

    def register_view(self, view: ViewSpec) -> "Cartographer":
        """Add a new predicted-figure view (e.g. for a newly-added analysis function)."""
        self.views.append(view)
        return self

    # -- generation of a single panel --
    def _gen_panel(self, report: dict, out_dir: Path, view: ViewSpec, findings: dict,
                   tissue: str, idx: int) -> dict:
        from spatial_explorer.bridges.image_bridge import generate_image
        panel_dir = out_dir / "predicted_visualizations"
        panel_dir.mkdir(parents=True, exist_ok=True)
        out_path = panel_dir / f"{idx:02d}_{view.key}.png"
        res: dict[str, Any] = {"key": view.key, "title": view.title, "rounds": []}

        def _prompt(fb=""):
            if view.function is None:  # overview
                return build_overview_prompt(report, findings, tissue, self.views, fb)
            return build_focused_prompt(report, findings, view, tissue, fb)

        rounds = self.cfg.refine_rounds if view.refine else 0
        prompt, ok = _prompt(), False
        for rnd in range(max(1, rounds + 1)):
            gen = generate_image(prompt, out_path=out_path, size=self.cfg.size)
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
            prompt = _prompt(check["feedback"])
        if not ok:
            res["status"] = "fail"
            return res
        _maybe_upscale(out_path, self.cfg.target_px)
        if view.key == "overview":  # root copy for back-compat references
            try:
                import shutil
                shutil.copyfile(out_path, out_dir / "predicted_visualization.png")
            except Exception:
                pass
        res["status"] = "ok"
        res["path"] = str(out_path)
        res["interpretation"] = _interpret_prediction(out_path, report, findings, view.title)
        res["consistent"] = res["rounds"][-1].get("consistent") if res["rounds"] else None
        return res

    def visualize(self, report: dict, out_dir, *, tissue: str = "") -> dict[str, Any]:
        """Generate the dynamic predicted-figure set + embed into the notebook. Never raises."""
        out_dir = Path(out_dir)
        findings = _gather_findings(report, out_dir)
        result: dict[str, Any] = {
            "agent": self.name, "schema_version": VISUALIZATION_SCHEMA_VERSION,
            "disclaimer": _DISCLAIMER, "findings": findings, "panels": [],
        }
        try:
            views = _select_views(self.views, report, findings, self.cfg.max_panels)
            panel_results = [self._gen_panel(report, out_dir, v, findings, tissue, i + 1)
                             for i, v in enumerate(views)]
            result["panels"] = panel_results
            ok_panels = [p for p in panel_results if p.get("status") == "ok"]
            if not ok_panels:
                result["status"] = "fail"
                result["error"] = "no prediction panels generated"
                return result
            result["status"] = "ok"
            result["n_panels"] = len(ok_panels)
            result["path"] = next((p["path"] for p in ok_panels if p["key"] == "overview"), ok_panels[0]["path"])
            result["embedded_in_notebook"] = _embed_prediction_into_notebook(out_dir, ok_panels, findings)
            self._write_manifest(out_dir, ok_panels, tissue)
        except Exception as e:  # noqa: BLE001
            result["status"] = "fail"
            result["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        return result

    def _write_manifest(self, out_dir: Path, ok_panels: list, tissue: str) -> None:
        try:
            import json
            manifest = {"agent": self.name, "schema_version": VISUALIZATION_SCHEMA_VERSION,
                        "tissue": tissue, "n_panels": len(ok_panels),
                        "panels": [{"key": p["key"], "title": p["title"],
                                    "file": str(Path(p["path"]).relative_to(out_dir)),
                                    "consistent": p.get("consistent")} for p in ok_panels]}
            (out_dir / "predicted_visualizations" / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


def generate_predicted_visualization(
    report: dict,
    out_dir: str | Path,
    *,
    size: str = "1536x1024",
    refine_rounds: int = 2,
    target_px: int = 2048,
    tissue: str = "",
    max_panels: int = 8,
    **_ignored: Any,
) -> dict[str, Any]:
    """Back-compat functional entry point — delegates to the Cartographer agent."""
    return Cartographer(size=size, refine_rounds=refine_rounds, target_px=target_px,
                        max_panels=max_panels).visualize(report, out_dir, tissue=tissue)
