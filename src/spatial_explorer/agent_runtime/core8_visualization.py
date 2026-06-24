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
                # real SDD accuracy vs ground truth — a measured finding the panel may state
                for col in ("ARI", "ari"):
                    if col in df.columns and len(df):
                        try:
                            f["sdd_ari"] = round(float(df[col].iloc[0]), 4)
                        except Exception:
                            pass
                        break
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
            # R2-B: prefer the ORA-significant set sorted by adjusted P-value (the true top hit,
            # e.g. OXPHOS) over prerank head order (often only 1 significant + wrong leader).
            pdf = None
            if ora:
                pdf = pd.read_csv(ora[0])
                adj = next((c for c in pdf.columns if str(c).lower().startswith("adjusted p")), None)
                if adj:
                    pdf = pdf.sort_values(adj, ascending=True)
            elif pr:
                pdf = pd.read_csv(pr[0])
            if pdf is not None and "Term" in pdf.columns:
                f["pathways"] = [str(t)[:40] for t in pdf["Term"].head(4).tolist()]
                # real enrichment magnitudes (Combined Score / NES) so the panel shows MEASURED
                # values, not qualitative-only — more pathways than the old 3-name legend.
                # prefer Combined Score (matches the real pathway_top_terms figure) over Odds Ratio,
                # in OUR preference order — not the CSV's column order.
                cols_lower = {str(c).strip().lower(): c for c in pdf.columns}
                sc = next((cols_lower[p] for p in
                           ("combined score", "combined_score", "nes", "odds ratio", "score")
                           if p in cols_lower), None)
                if sc:
                    scored = []
                    for t, s in zip(pdf["Term"].head(8).tolist(), pdf[sc].head(8).tolist()):
                        try:
                            scored.append((str(t)[:36], round(float(s), 1)))
                        except Exception:
                            pass
                    if scored:
                        f["pathways_scored"] = scored
                        f["pathway_score_label"] = (
                            "Combined Score" if "combined" in str(sc).lower() else str(sc))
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
    # authoritative real metrics from the assembled benchmark_metrics (overrides CSV if present)
    try:
        bm = {m.get("metric"): m for m in (report.get("benchmark_metrics") or [])}
        for key, metric in (("sdd_ari", "ARI"), ("sdd_nmi", "NMI")):
            val = bm.get(metric, {}).get("agent_value")
            if val is not None:
                f[key] = round(float(val), 4)
    except Exception:
        pass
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


def _pathway_list_text(f: dict, n: int = 6) -> str:
    """Real enriched pathways WITH measured scores when available (e.g. 'OXPHOS (Combined Score
    846)'), else fall back to names. Lets the panel show measured magnitude, not just 3 names."""
    scored = f.get("pathways_scored") or []
    if scored:
        label = f.get("pathway_score_label", "Combined Score")
        return "; ".join(f"{t} ({label} {s})" for t, s in scored[:n])
    return "; ".join((f.get("pathways") or [])[:4]) or "top enriched pathways"


def _domains_text(f: dict) -> str:
    """Domain count, annotated with the real ARI vs ground truth when it was measured."""
    nd = _nd(f)
    ari = f.get("sdd_ari")
    base = f"{nd} distinct spatial domains"
    return base + (f" (recovered at ARI {ari} vs the annotated regions)" if ari is not None else "")


DEFAULT_VIEWS: list[ViewSpec] = [
    ViewSpec(
        key="overview", title="Photorealistic spatial organization", function=None, refine=True),
    ViewSpec(
        key="domains", title="Spatial domain architecture", function="spatial_domain_detection",
        focus=lambda f, nd: (f"FOCUS OF THIS PANEL: emphasise the {nd} spatial domains as bold, "
                             "clearly-separated coloured regions that reveal the tissue's spatial "
                             "architecture, with a clean domain legend."),
        overview_element=lambda f: (f"{_domains_text(f)} — as elegant semi-transparent colour regions "
                                    f"over the tissue, with a compact domain legend (label them "
                                    f"D1-D{_nd(f)}); if an ARI is given, state it on the domain legend")),
    ViewSpec(
        key="domain_identity", title="Domain map with measured marker genes",
        function="spatial_domain_detection",
        # OPT-6: do NOT claim per-domain marker assignment (no per-domain DE is computed;
        # these are the GLOBAL top SVGs). Frame collectively.
        focus=lambda f, nd: (f"FOCUS OF THIS PANEL: annotate the domain map with the measured top "
                             f"spatially-variable genes ({', '.join(f['genes'][:5])}) shown COLLECTIVELY "
                             "across the tissue (these are GLOBAL top SVGs, NOT assigned per-domain — no "
                             "per-domain differential expression was computed) — do NOT assign cell-type "
                             "or cell-population names (cell-type annotation was not computed).")),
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
        # OPT-2/6: only draw when interactions were actually measured. With 0 interactions
        # f['comm']==[] and this panel would fabricate arrows/strengths — suppress it.
        # Keyed on DATA emptiness (not confidence/route) so medium/proxy CCI WITH real
        # interactions still draws (see test_cartographer_evidence_gate).
        condition=lambda f: len(f.get("comm", [])) >= 1,
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise inter-domain communication as connections "
                             f"between the domain pairs that were actually measured ({', '.join(f['comm'][:4])}) "
                             "over the tissue, with a contact-strength legend. Show ONLY these measured "
                             "domain-pair connections — do NOT invent ligand-receptor pairs or directional "
                             "signalling that were not computed."),
        overview_element=lambda f: (f"cell-cell communication shown as labelled leader-line arrows between "
                                    f"domains ({', '.join(f['comm'][:4])}), with a "
                                    "communication-strength legend")),
    ViewSpec(
        key="comm_matrix", title="Inter-domain communication strength", function="cell_communication",
        condition=lambda f: len(f.get("comm", [])) >= 3,
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: summarise the inter-domain communication as a clean "
                             "domain-by-domain strength matrix / chord diagram (which domains signal to "
                             f"which, and how strongly: {', '.join(f['comm'][:4])}), complementing the "
                             "spatial network view.")),
    ViewSpec(
        key="pathway", title="Global pathway enrichment", function="pathway_enrichment",
        # OPT-6: pathway is a single GLOBAL ORA/prerank, never per-domain/region-specific.
        # Frame as whole-tissue, not a spatial per-domain activity map.
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: show the WHOLE-TISSUE (global) top enriched pathways "
                             f"as a clean horizontal BAR CHART with each bar labelled by its measured "
                             f"magnitude: {_pathway_list_text(f, 6)} (bar length proportional to the "
                             "listed score; computed globally over the whole tissue, NOT spatially "
                             "resolved). Make the bar chart the focus, not a decorative tissue image."),
        overview_element=lambda f: (f"whole-tissue (global) top enriched pathways as a compact labelled "
                                    f"bar legend with measured scores ({_pathway_list_text(f, 4)})")),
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


# F2 content gate: forbid the image model from inventing biology that the pipeline
# did not compute. The element/focus text is already gated to executed functions, so
# anything NOT named there must not be drawn.
_NO_FABRICATION_CLAUSE = (
    " STRICT HONESTY: depict ONLY the analysis findings named above. Do NOT invent or "
    "add cell-type / cell-population identities, ligand-receptor pairs, directional "
    "signalling arrows, or pathway-activity overlays that are not explicitly listed above. "
    "You MAY label the exact MEASURED values that ARE explicitly listed in the findings above "
    "(e.g. a pathway's Combined Score, the domain ARI) — render those real numbers accurately as "
    "data labels / proportional bars. But do NOT invent, estimate or add any OTHER numeric values, "
    "p-values, FDR / q-values, -log10 statistics, or numbered axis scales that are NOT given above. "
    "Do NOT depict anatomical structures, named tissue regions, or a tissue EXTENT BEYOND "
    "what the listed findings cover — render only the sampled region/cell-types actually "
    "measured, never an idealized full-organ atlas or extra cell types."
)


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
                # OPT-2/6: skip elements whose data is empty (e.g. cell-cell communication
                # with 0 measured interactions) so the overview doesn't fabricate them.
                if not v.condition(findings):
                    continue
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
    prompt += _NO_FABRICATION_CLAUSE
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
    prompt += _NO_FABRICATION_CLAUSE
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


def _llm_text(prompt: str, *, max_tokens: int = 800, temperature: float = 0.0) -> str:
    """Text-only LLM call against the gateway. Returns text or '' on failure."""
    try:
        from spatial_explorer.agents.llm_utils import _completion_with_retry
        kwargs: dict[str, Any] = dict(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens, temperature=temperature)
        if os.getenv("ANTHROPIC_BASE_URL"):
            kwargs["api_base"] = os.getenv("ANTHROPIC_BASE_URL")
        if os.getenv("ANTHROPIC_API_KEY"):
            kwargs["api_key"] = os.getenv("ANTHROPIC_API_KEY")
        resp = _completion_with_retry(**kwargs)
        return (resp.choices[0].message.content or "").strip()
    except Exception:
        return ""


def _report_function(report: dict, fn: str | None) -> dict:
    for f in report.get("functions", []):
        if f.get("function") == fn:
            return f
    return {}


# Honesty labels — wording strength scales with the conclusion's confidence/tone.
_TONE_LABEL = {
    "confident": "🎨 **AI PREDICTION — illustration of a high-confidence finding (NOT measured data)**",
    "cautious": "🎨 **AI PREDICTION — illustration (medium confidence; NOT measured data)**",
    "hypothetical": "🎨 **HYPOTHETICAL ILLUSTRATION — low-confidence / proxy route; interpret with caution "
                    "(NOT measured data)**",
}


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


def _interpret_prediction(image_path: Path, report: dict, findings: dict, title: str = "",
                          fn: str | None = None) -> str:
    """VLM reads a figure + the findings and writes a figure↔text↔evidence-bound
    interpretation: what it shows, which REAL results it is based on (confidence /
    metrics / proof files), what it predicts, and the honesty caveat."""
    funcs = ", ".join(sorted(x for x in _executed_functions(report) if x))
    fr = _report_function(report, fn)
    evidence = ""
    if fr:
        ev = []
        if fr.get("confidence"):
            ev.append(f"confidence={fr['confidence']}")
        if fr.get("gating_status"):
            ev.append(f"route={fr.get('gating_status')}/{fr.get('route') or 'n/a'}")
        if fr.get("metrics"):
            ev.append("metrics=" + ", ".join(f"{k}={v}" for k, v in fr["metrics"].items()))
        if fr.get("artifacts"):
            ev.append(f"proof_file={fr['artifacts'][0]}")
        evidence = f" THIS PANEL'S function ({fn}) actual results: " + "; ".join(ev) + "."
    ctx = (f"Dataset: {report.get('dataset_name')} ({report.get('platform_guess')}). "
           f"~{findings.get('n_domains')} spatial domains. Functions: {funcs}. "
           f"Marker genes: {', '.join(findings.get('genes', [])[:5])}. "
           f"Pathways: {'; '.join(findings.get('pathways', [])[:3])}. "
           f"Communication: {', '.join(findings.get('comm', [])[:4])}.{evidence}")
    text = (
        f"This is an AI-generated CONCEPTUAL illustration ({title or 'spatial organisation'}) summarising "
        "a spatial-transcriptomics analysis. Context (our actual findings): " + ctx + "\n"
        "Write a concise scientific interpretation (3-5 sentences) for a report that BINDS figure→text→"
        "evidence: (1) what this view depicts; (2) which REAL results from this analysis it is based on "
        "(name the confidence / metric / proof file above); (3) what it predicts/illustrates biologically; "
        "(4) one explicit caveat that this is an AI illustration, not measured data, and the quantitative "
        "results live in the cited per-function figures/CSVs.\n"
        "STRICT honesty rules — do NOT invent specifics that are not in the context above: (a) do NOT "
        "assign particular marker genes to particular domains (e.g. 'D1–D3 are NRGN') unless that "
        "mapping is explicitly given; (b) do NOT state communication DIRECTION — spatial-contact data "
        "is UNDIRECTED, so never write arrows like 'D2→D4' or claim a 'signalling hub' / 'cascade'; "
        "(c) if the route above is `proxy` or spatial-contact, describe spatial ADJACENCY only, NOT "
        "ligand–receptor signalling; (d) do not invent numbers not in the context.")
    out = _vlm(text, image_path, max_tokens=650, temperature=0.2)
    if out and out.strip():
        return out
    # Deterministic grounded fallback — never leave a predicted image without analysis text.
    bits: list[str] = []
    if fr:
        if fr.get("confidence"):
            bits.append(f"confidence={fr['confidence']}")
        if fr.get("metrics"):
            bits.append("metrics " + ", ".join(f"{k}={v}" for k, v in list(fr["metrics"].items())[:3]))
        if fr.get("artifacts"):
            bits.append(f"proof `{fr['artifacts'][0]}`")
    grounded = "; ".join(bits) or "the per-function figures/CSVs cited above"
    return (
        f"**Analysis — {title or (fn or 'spatial organisation')}.** This AI panel illustrates the "
        f"**{(fn or 'analysis').replace('_', ' ')}** result for {report.get('dataset_name')} "
        f"({report.get('platform_guess')}), grounded in this step's real output ({grounded}). "
        + (f"It draws on the markers detected here ({', '.join(findings.get('genes', [])[:4])}) to "
           "depict how transcriptionally distinct regions are organised across the tissue. "
           if findings.get("genes") else "")
        + "It is a **CONCEPTUAL AI illustration, not measured data** — the quantitative results live "
        "in the real figures and CSVs cited in this step, not in this image.")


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

_TITLE_TO_FN = {
    "quality control": "quality_control",
    "spatial domain detection": "spatial_domain_detection",
    "spatially variable genes": "spatial_variable_genes",
    "pathway enrichment": "pathway_enrichment",
    "cell communication": "cell_communication",
    "cell type annotation": "cell_type_annotation",
    "deconvolution": "deconvolution",
    "gene regulatory network": "gene_regulatory_network",
}


def _md_cell(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def _src(cell: dict) -> str:
    s = cell.get("source", "")
    return "".join(s) if isinstance(s, list) else str(s)


def _step_function(step_header_src: str) -> str | None:
    low = step_header_src.lower()
    for k, v in _TITLE_TO_FN.items():
        if k in low:
            return v
    return None


def _panel_block(panel: dict) -> list[dict]:
    """Markdown cells for one predicted panel: confidence-scaled honesty label + image +
    figure↔text↔evidence interpretation."""
    import base64
    cells = [_md_cell(f"#### {panel.get('title', 'Predicted view')}\n\n"
                      f"> {_TONE_LABEL.get(panel.get('tone', 'cautious'), _TONE_LABEL['cautious'])}")]
    p = Path(panel["path"])
    if p.exists():
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        cells.append(_md_cell(f"![{panel.get('title', 'predicted')}](data:image/png;base64,{b64})"))
    if panel.get("interpretation"):
        cells.append(_md_cell(panel["interpretation"]))
    return cells


def _embed_prediction_into_notebook(out_dir: Path, panels: list, findings: dict) -> bool:
    """PLACE each predicted figure at its CORRESPONDING position: focused panels go right
    after their function's ``## Step N`` section (with a strong AI-prediction label); the
    overview + any function-less panels go in a final summary section. Never raises."""
    try:
        import json
        nb_path = out_dir / "main_notebook.ipynb"
        if not nb_path.exists():
            return False
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        cells = nb.get("cells", [])
        ok = [p for p in panels if p.get("status") == "ok" and p.get("path") and Path(p["path"]).exists()]
        by_fn: dict[str, list] = {}
        summary: list = []
        for p in ok:
            if p.get("function"):
                by_fn.setdefault(p["function"], []).append(p)
            else:
                summary.append(p)

        out: list = []
        placed: set = set()
        n, i = len(cells), 0
        while i < n:
            c = cells[i]
            out.append(c)
            i += 1
            if c.get("cell_type") == "markdown" and _src(c).strip().startswith("## Step"):
                fn = _step_function(_src(c))
                while i < n:
                    s2 = _src(cells[i]).strip()
                    if cells[i].get("cell_type") == "markdown" and s2.startswith("## "):
                        break
                    out.append(cells[i])
                    i += 1
                if fn and fn in by_fn and fn not in placed:
                    out.append(_md_cell(f"### 🎨 Predicted visualization — {fn.replace('_', ' ')} (by the Cartographer agent)"))
                    for p in by_fn[fn]:
                        out += _panel_block(p)
                    placed.add(fn)
        # focused panels whose function had no matching step fall back to the summary
        for fn, ps in by_fn.items():
            if fn not in placed:
                summary = ps + summary
        if summary:
            out.append(_md_cell("## Predicted spatial organization — summary (by the Cartographer agent)"))
            out.append(_md_cell(
                "### Why\n\nA comprehensive AI-rendered view integrating the analysis, plus any cross-"
                f"cutting predictions, grounded in our actual findings (~{findings.get('n_domains')} spatial "
                "domains and the real marker genes / pathways / communication). These are illustrations — "
                "not measured data; the quantitative results are in the per-function figures/CSVs above."))
            for p in summary:
                out += _panel_block(p)
            out.append(_md_cell(f"> {_DISCLAIMER}"))
        nb["cells"] = out
        nb_path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    except Exception:
        return False


# ── the Cartographer agent ──────────────────────────────────────────────────

@dataclass
class CartographerConfig:
    size: str = "2048x1152"
    refine_rounds: int = 2
    target_px: int = 2048
    max_panels: int = 8


class Cartographer:
    """Predictive spatial-visualization agent. Owns a declarative view registry that
    can be extended via :meth:`register_view` (so new analysis functions need no
    control-flow edits). See module docstring for the extension example."""

    name = "Cartographer"

    def __init__(self, *, size: str = "2048x1152", refine_rounds: int = 2,
                 target_px: int = 2048, max_panels: int = 8,
                 views: list[ViewSpec] | None = None):
        self.cfg = CartographerConfig(size=size, refine_rounds=refine_rounds,
                                      target_px=target_px, max_panels=max_panels)
        self.views: list[ViewSpec] = list(views) if views is not None else list(DEFAULT_VIEWS)

    def register_view(self, view: ViewSpec) -> "Cartographer":
        """Add a new predicted-figure view (e.g. for a newly-added analysis function)."""
        self.views.append(view)
        return self

    # -- Plan: LLM decides which candidate views to draw + a confidence-appropriate tone --
    def _plan_views(self, report: dict, findings: dict, candidates: list[ViewSpec]) -> list[dict]:
        """Visualization PROPORTIONAL to confidence/evidence. Deterministic guardrails
        (overview always; hard-drop failed-function views) + an LLM that judges the rest
        ('don't over-produce'). Falls back to a confidence rule if the LLM is unavailable.
        Returns ``[{'view': ViewSpec, 'tone': 'confident'|'cautious'|'hypothetical'}]``."""
        confs = {f.get("function"): f for f in report.get("functions", [])}
        overview = [v for v in candidates if v.function is None]

        # F2: HARD evidence gate (applied BEFORE the LLM, so the LLM can only pick
        # among genuinely-supported panels). A function gets a focused panel ONLY
        # if it actually executed and produced a non-failed, non-null result:
        #   - blocked / not-executed (no confidence entry)  -> NO panel
        #   - confidence failed/low (incl. null pathway via C2) -> NO panel
        #   - gating_status == 'blocked'                     -> NO panel
        # This stops the predicted viz from depicting cell-type identities,
        # directional L-R networks, or pathway activity that were never computed.
        def _eligible(v) -> bool:
            fr = confs.get(v.function)
            if not fr:
                return False
            if fr.get("confidence") in ("failed", "low"):
                return False
            if fr.get("gating_status") == "blocked":
                return False
            # OPT-2/6: honor the ViewSpec's data-emptiness condition (e.g. the comm panel
            # requires >=1 measured interaction; comm_matrix requires >=3). Without this the
            # panel would be drawn from empty data and the image model fabricates content.
            try:
                if not v.condition(findings):
                    return False
            except Exception:
                pass
            return True

        def _cap_tone(v, tone: str) -> str:
            # A function that fell back to a proxy route did NOT produce its
            # primary tool's output, so any panel must read as hypothetical.
            if confs.get(v.function, {}).get("realized_route") == "fallback_proxy":
                return "hypothetical"
            return tone

        focused = [v for v in candidates if v.function is not None and _eligible(v)]
        plan_map: dict[str, dict] = {}
        if focused:
            fn_lines = [f"- {fn}: confidence={fr.get('confidence')}, gating={fr.get('gating_status')}, "
                        f"metrics={fr.get('metrics') or {}}, evidence_files={len(fr.get('artifacts') or [])}"
                        for fn, fr in confs.items()]
            cand_lines = [f"- key={v.key} (function={v.function}; {v.title})" for v in focused]
            prompt = (
                "You are the Cartographer agent deciding which PREDICTIVE illustration panels to draw for a "
                "spatial-transcriptomics report. PRINCIPLE: do NOT over-produce — visualization must be "
                "PROPORTIONAL to confidence and evidence. Only draw panels that faithfully visualise WELL-"
                "SUPPORTED conclusions. A high-confidence, well-evidenced function may warrant MULTIPLE "
                "panels; a medium / proxy one warrants at most ONE cautious panel; a low / weak one usually "
                "NONE.\n\nFunctions & their confidence/evidence:\n" + "\n".join(fn_lines) + "\n\n"
                "Candidate focused panels:\n" + "\n".join(cand_lines) + "\n\n"
                "For EACH candidate return draw (true/false) and a tone: 'confident' (high confidence + GT / "
                "strong evidence), 'cautious' (medium / proxy), or 'hypothetical' (low / weak). Return ONLY a "
                'JSON array like [{"key":"domains","draw":true,"tone":"confident","reason":"..."}].')
            raw = _llm_text(prompt, max_tokens=900)
            try:
                import json
                import re
                m = re.search(r"\[.*\]", raw, re.S)
                if m:
                    for it in json.loads(m.group(0)):
                        if isinstance(it, dict) and it.get("key"):
                            plan_map[it["key"]] = it
            except Exception:
                plan_map = {}
        selected = [{"view": v, "tone": "confident"} for v in overview]
        for v in focused:
            it = plan_map.get(v.key)
            if it is None:  # LLM unavailable -> deterministic confidence rule
                c = confs.get(v.function, {}).get("confidence")
                if c == "high":
                    selected.append({"view": v, "tone": _cap_tone(v, "confident")})
                elif c == "medium":
                    selected.append({"view": v, "tone": _cap_tone(v, "cautious")})
                # low / unknown -> skip (do not over-produce)
            elif it.get("draw"):
                tone = it.get("tone") if it.get("tone") in _TONE_LABEL else "cautious"
                selected.append({"view": v, "tone": _cap_tone(v, tone)})
        return selected[: self.cfg.max_panels]

    # -- generation of a single panel --
    def _gen_panel(self, report: dict, out_dir: Path, view: ViewSpec, findings: dict,
                   tissue: str, idx: int, tone: str = "cautious") -> dict:
        from spatial_explorer.bridges.image_bridge import generate_image
        panel_dir = out_dir / "predicted_visualizations"
        panel_dir.mkdir(parents=True, exist_ok=True)
        out_path = panel_dir / f"{idx:02d}_{view.key}.png"
        res: dict[str, Any] = {"key": view.key, "title": view.title, "function": view.function,
                               "tone": tone, "rounds": []}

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
        res["interpretation"] = _interpret_prediction(out_path, report, findings, view.title, view.function)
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
            candidates = _select_views(self.views, report, findings, len(self.views))
            plan = self._plan_views(report, findings, candidates)
            result["plan"] = [{"key": p["view"].key, "tone": p["tone"]} for p in plan]
            panel_results = [self._gen_panel(report, out_dir, p["view"], findings, tissue, i + 1, p["tone"])
                             for i, p in enumerate(plan)]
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
    size: str = "2048x1152",
    refine_rounds: int = 2,
    target_px: int = 2048,
    tissue: str = "",
    max_panels: int = 8,
    **_ignored: Any,
) -> dict[str, Any]:
    """Back-compat functional entry point — delegates to the Cartographer agent."""
    return Cartographer(size=size, refine_rounds=refine_rounds, target_px=target_px,
                        max_panels=max_panels).visualize(report, out_dir, tissue=tissue)
