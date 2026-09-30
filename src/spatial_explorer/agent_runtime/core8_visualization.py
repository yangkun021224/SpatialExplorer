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
import json
import os
import threading
import time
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
    # Do NOT fabricate a domain count: when the real n_clusters is unavailable (e.g. SDD degenerate on
    # a non-domain dataset like 71-cell seqFISH+), leave n_domains=None so the authoritative card OMITS
    # the "N spatial domains" line instead of printing a magic number (fixes the run19 seqfish defect).
    # authoritative real metrics from the assembled benchmark_metrics (overrides CSV if present)
    try:
        bm = {m.get("metric"): m for m in (report.get("benchmark_metrics") or [])}
        for key, metric in (("sdd_ari", "ARI"), ("sdd_nmi", "NMI"),
                            ("downstream_ari", "downstream_clustering_ARI"),
                            ("pathway_f1", "pathway_f1")):
            val = bm.get(metric, {}).get("agent_value")
            if val is not None:
                f[key] = round(float(val), 4)
    except Exception:
        pass
    # ── richer REAL fields: surface MORE of what actually ran, each carried WITH its
    #    method/confidence so the figure expresses the reasoning without overstating it ──
    try:
        fns = {fn.get("function"): fn for fn in report.get("functions", [])}

        def _fm(name: str) -> tuple:
            fn = fns.get(name) or {}
            return (fn.get("metrics") or {}, fn.get("route") or fn.get("gating_status"))

        def _to_int(v):
            return int(float(v)) if v not in (None, "") else None

        # per-function + overall confidence — the 'reasoning' the figure should state honestly
        f["confidence"] = {k: v.get("confidence") for k, v in fns.items() if v.get("confidence")}
        f["overall_confidence"] = report.get("overall_confidence")
        # QC
        qm, _ = _fm("quality_control")
        if qm:
            f["n_spots"] = qm.get("n_total") or qm.get("scored")
            if qm.get("doublet_rate") not in (None, ""):
                f["doublet_rate"] = round(float(qm["doublet_rate"]) * 100, 2)
            f["n_doublets"] = _to_int(qm.get("n_predicted_doublets"))
            f["qc_evidence"] = qm.get("evidence_level")
        # SVG total gene count
        sm, _ = _fm("spatial_variable_genes")
        f["n_genes_total"] = _to_int(sm.get("n_genes"))
        # pathway significance counts (e.g. 11/39 ORA significant)
        pm, _ = _fm("pathway_enrichment")
        f["n_pathways_sig"] = _to_int(pm.get("ora_sig"))
        f["n_pathways_tested"] = _to_int(pm.get("ora"))
        # CCI count + route (proxy honesty)
        cm, cr = _fm("cell_communication")
        f["n_cci"] = _to_int(cm.get("interactions"))
        if cr:
            f["cci_route"] = cr
        # GRN edge count (key is 'n_edges' on some runs, 'edges' on others) + TF count
        gm, _ = _fm("gene_regulatory_network")
        f["n_grn_edges"] = _to_int(gm.get("n_edges") or gm.get("edges"))
        f["n_grn_tfs"] = _to_int(gm.get("tfs"))
        bmx = {m.get("metric"): m for m in (report.get("benchmark_metrics") or [])}
        # cell-type annotation — n cells annotated + method + measured accuracy (primary for
        # the cell-type datasets, previously omitted from the figure)
        ctm, _ = _fm("cell_type_annotation")
        if ctm:
            f["n_celltyped"] = _to_int(ctm.get("predicted"))
            if "stamapper" in str(ctm.get("output_col") or "").lower():
                f["celltype_method"] = "STAMapper"
            acc = bmx.get("Accuracy", {}).get("agent_value")
            if acc is not None:
                f["celltype_accuracy"] = round(float(acc), 4)
        # deconvolution — n reference cell types + method + measured JSD
        dm, _ = _fm("deconvolution")
        if dm:
            f["n_deconv_refs"] = _to_int(dm.get("reference_items"))
            if "dwls" in str(dm.get("mode") or "").lower():
                f["deconv_method"] = "Giotto DWLS"
            jsd = (bmx.get("JSD") or bmx.get("deconvolution_JSD") or {}).get("agent_value")
            if jsd is not None:
                f["deconv_jsd"] = round(float(jsd), 4)
        # GRN top edges from the REAL edge CSV (so the network panel never invents TF names):
        #   - co-expression proxy: grn_coexpression_proxy_edges.csv (gene_a/gene_b, UNDIRECTED ↔)
        #   - arboreto/GRNBoost2:  grn_adapter_bridge/*/grn_edges*.csv (regulator→target, DIRECTED →)
        if out_dir and Path(out_dir).exists():
            import pandas as pd
            od = Path(out_dir)
            cand = [od / "csv" / "grn_coexpression_proxy_edges.csv"]
            cand += sorted(od.glob("csv/grn_adapter_bridge/*/grn_edges*.csv"))
            for ge in cand:
                if not ge.exists():
                    continue
                try:
                    gdf = pd.read_csv(ge)
                except Exception:  # noqa: BLE001
                    continue
                cl = {str(c).lower(): c for c in gdf.columns}
                directed = any(c in cl for c in ("regulator", "tf", "source"))
                a = next((cl[c] for c in ("regulator", "tf", "source", "gene1", "gene_a") if c in cl), None)
                b = next((cl[c] for c in ("target", "gene2", "tf_target", "gene_b") if c in cl), None)
                wt = next((cl[c] for c in ("importance", "weight", "score", "coexpression",
                                           "abs_correlation", "correlation") if c in cl), None)
                if a and b:
                    if wt:
                        gdf = gdf.sort_values(wt, ascending=False)
                    arrow = "→" if directed else "↔"   # directed = inferred regulation; ↔ = co-expr
                    f["grn_top_edges"] = [f"{r[a]}{arrow}{r[b]}" for _, r in gdf.head(6).iterrows()]
                    f["grn_directed"] = directed
                    break
            # REAL cell-type NAMES (so the cell-type panel uses true types, never invents them)
            ctp = sorted(od.glob("csv/cell_type_adapter_bridge/*/stamapper_predictions.csv"))
            if not ctp:  # fallback: exclude per-member consensus dirs so we read the canonical, not member_0
                ctp = [p for p in sorted(od.glob("csv/**/stamapper_predictions.csv"))
                       if "/member_" not in p.as_posix()]
            for cf in ctp:
                try:
                    cdf = pd.read_csv(cf)
                except Exception:  # noqa: BLE001
                    continue
                col = next((c for c in cdf.columns
                            if "celltype" in str(c).lower() or "label" in str(c).lower()), None)
                if col:
                    vc = cdf[col].astype(str).value_counts()
                    f["celltypes"] = [str(t) for t in vc.head(12).index.tolist()]
                    break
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


def _grn_edges_text(f: dict) -> str:
    """Real top GRN edges for the panel — regulator→target (inferred regulation) or gene↔gene
    (co-expression). Empty -> instruct UNLABELLED nodes (never let the model invent gene names)."""
    edges = f.get("grn_top_edges") or []
    if not edges:
        return "the measured top edges (leave nodes UNLABELLED — no real gene names are available)"
    kind = "regulator→target links" if f.get("grn_directed") else "co-expressed gene pairs"
    return f"the REAL measured {kind} {', '.join(edges[:6])} (use ONLY these gene names, invent none)"


def _celltype_names_text(f: dict) -> str:
    """The REAL annotated cell-type names so the legend never invents types."""
    cts = f.get("celltypes") or []
    if cts:
        return (" The cell-type legend MUST use ONLY these measured types (invent no others): "
                + ", ".join(cts[:12]) + ".")
    return (" No cell-type names are available — label the legend with neutral ids (CT1, CT2, …); "
            "do NOT invent cell-type names.")


def _celltype_text(f: dict) -> str:
    """Real cell-type annotation specifics (n cells / method / measured accuracy) for the panel."""
    if not f.get("n_celltyped"):
        return ""
    bits = [f"{f['n_celltyped']} cells annotated"]
    if f.get("celltype_method"):
        bits.append(f"via {f['celltype_method']}")
    if f.get("celltype_accuracy") is not None:
        bits.append(f"measured accuracy {f['celltype_accuracy']} vs reference")
    return " ".join(bits)


def _deconv_text(f: dict) -> str:
    """Real deconvolution specifics (n reference types / method / measured JSD) for the panel."""
    if not f.get("n_deconv_refs"):
        return ""
    bits = [f"{f['n_deconv_refs']} reference cell types"]
    if f.get("deconv_method"):
        bits.append(f"({f['deconv_method']})")
    if f.get("deconv_jsd") is not None:
        bits.append(f"measured JSD {f['deconv_jsd']}")
    return " ".join(bits)


def _run_summary_text(f: dict) -> str:
    """Compact, DATA-DENSE summary of the run's REAL measured results for an on-figure stats box.
    Every item is a measured value; proxy / smoke / confidence labels are kept inline so the figure
    expresses the analysis richly WITHOUT overstating low-evidence results (accuracy first)."""
    bits: list[str] = []
    if f.get("n_spots"):
        bits.append(f"{f['n_spots']} spots/cells")
    # Decouple metrics from the domain COUNT: render real ARI/NMI/downstream-ARI whenever present;
    # show the domain count only when it is actually known (never fabricate it).
    sdd_acc = [f"{lbl} {f[k]}" for k, lbl in
               (("sdd_ari", "ARI"), ("sdd_nmi", "NMI"), ("downstream_ari", "downstream ARI"))
               if f.get(k) is not None]
    if f.get("n_domains") or sdd_acc:
        dm = f"{f['n_domains']} spatial domains" if f.get("n_domains") else "spatial domains"
        if sdd_acc:
            dm += f" ({', '.join(sdd_acc)} vs annotation)"
        bits.append(dm)
    if f.get("n_genes_total"):
        g = f"{f['n_genes_total']} genes profiled"
        if f.get("genes"):
            g += f"; top SVGs {', '.join(f['genes'][:5])}"
        bits.append(g)
    if f.get("n_pathways_sig") is not None and f.get("n_pathways_tested") is not None:
        p = f"{f['n_pathways_sig']}/{f['n_pathways_tested']} pathways significant"
        if f.get("pathways_scored"):
            t, s = f["pathways_scored"][0]
            p += f" (top {t} {f.get('pathway_score_label', 'score')} {s})"
        bits.append(p)
    if f.get("pathway_f1") is not None:
        bits.append(f"pathway-F1 {f['pathway_f1']}")
    if f.get("n_celltyped"):
        ct = f"{f['n_celltyped']} cells cell-typed"
        meta = []
        if f.get("celltype_method"):
            meta.append(f["celltype_method"])
        if f.get("celltype_accuracy") is not None:
            meta.append(f"accuracy {f['celltype_accuracy']}")
        if meta:
            ct += f" ({', '.join(meta)})"
        bits.append(ct)
    if f.get("n_deconv_refs"):
        dc = f"deconvolution over {f['n_deconv_refs']} reference cell types"
        meta = []
        if f.get("deconv_method"):
            meta.append(f["deconv_method"])
        if f.get("deconv_jsd") is not None:
            meta.append(f"JSD {f['deconv_jsd']}")
        if meta:
            dc += f" ({', '.join(meta)})"
        bits.append(dc)
    if f.get("n_cci") is not None:
        c = f"{f['n_cci']} inter-domain spatial contacts"
        if any(x in str(f.get("cci_route", "")).lower() for x in ("proxy", "contact")):
            c += " (spatial-proximity proxy, not ligand-receptor)"
        bits.append(c)
    if f.get("n_grn_edges") is not None:
        if f.get("grn_directed"):
            g = f"{f['n_grn_edges']} gene-regulatory network edges"
            if f.get("n_grn_tfs"):
                g += f" over {f['n_grn_tfs']} TFs"
            bits.append(g + " (GRNBoost2 inference, not validated)")
        else:
            bits.append(f"{f['n_grn_edges']} gene co-expression network edges (proxy)")
    if f.get("doublet_rate") is not None:
        bits.append(f"{f['doublet_rate']}% predicted doublets")
    if f.get("overall_confidence"):
        bits.append(f"overall confidence: {f['overall_confidence']}")
    return "; ".join(bits)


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
        key="grn", title="Gene regulatory network", function="gene_regulatory_network",
        # GRN ran but previously had NO panel. Draw an ABSTRACT topology only — NO gene-name labels:
        # gpt-image-2 cannot render uncommon gene symbols reliably (it typo'd Crabp2->Grabp2 etc.),
        # so the real regulators live in the reliable text channels (summary box / interpretation /
        # manifest), NOT on the graph. This kills both fabrication AND misspelling at once.
        condition=lambda f: bool(f.get("n_grn_edges")),
        focus=lambda f, nd: (f"FOCUS OF THIS PANEL: an ABSTRACT gene-network diagram showing the TOPOLOGY of the "
                             f"{f.get('n_grn_edges')} measured edges"
                             + (f" over {f.get('n_grn_tfs')} regulators" if f.get("n_grn_tfs") else "")
                             + " — draw nodes as small UNLABELLED dots with a few larger hub nodes and connecting "
                             "edges, plus the edge/regulator COUNT as a caption. CRITICAL: print NO gene or TF "
                             "NAMES anywhere on the graph (uncommon gene symbols cannot be rendered reliably; the "
                             "real regulators are reported in the figure text, not drawn). Label it explicitly as "
                             + ("an INFERRED regulatory network (GRNBoost2 importance, NOT validated TF-binding)."
                                if f.get("grn_directed") else
                                "a CO-EXPRESSION PROXY network (undirected, NOT causal regulation).")),
        overview_element=lambda f: (f"a small ABSTRACT gene-network inset ({f.get('n_grn_edges')} edges"
                                    + (f", {f.get('n_grn_tfs')} regulators" if f.get("n_grn_tfs") else "")
                                    + ") drawn with UNLABELLED nodes — print NO gene names on it")),
    ViewSpec(
        key="celltype", title="Cell-type spatial distribution", function="cell_type_annotation",
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise the spatial distribution of annotated cell "
                             "types across the tissue, with a cell-type legend."
                             + (f" Measured: {_celltype_text(f)}." if _celltype_text(f) else "")
                             + _celltype_names_text(f)),
        overview_element=lambda f: ("spatially distributed cell types with a cell-type legend"
                                    + (f" ({_celltype_text(f)})" if _celltype_text(f) else "")
                                    + (f"; legend MUST use ONLY these measured types: "
                                       + ", ".join((f.get("celltypes") or [])[:8])
                                       if f.get("celltypes") else ""))),
    ViewSpec(
        key="composition", title="Cell-type composition", function="deconvolution",
        focus=lambda f, nd: ("FOCUS OF THIS PANEL: emphasise per-region cell-type composition across the "
                             "tissue (stacked-bar / pie composition per region)."
                             + (f" Measured: deconvolution over {_deconv_text(f)}." if _deconv_text(f) else "")),
        overview_element=lambda f: ("per-spot cell-type composition"
                                    + (f" (deconvolution over {_deconv_text(f)})" if _deconv_text(f) else ""))),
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

def _laminar_geometry_hint(tissue: str) -> str:
    """Biologically-grounded geometry for the spatial-domain layout. gpt-image-2 has no real
    coordinates, so without a hint it defaults to arbitrary blobs; LAMINAR tissues (cortex, retina,
    skin…) have domains that are PARALLEL CURVED LAYER BANDS, not patches. Empty for tissues with no
    single characteristic geometry (the generic anatomical clause then applies)."""
    t = (tissue or "").lower()
    laminar_kw = ("cortex", "cortical", "dlpfc", "prefrontal", "cerebral", "cerebellum",
                  "hippocamp", "retina", "epiderm", "skin")
    if any(k in t for k in laminar_kw):
        return (" CRITICAL DOMAIN GEOMETRY: this tissue is LAMINAR — render the spatial domains as a "
                "stack of PARALLEL, SMOOTHLY CURVED LAYER BANDS following the tissue curvature (like "
                "cortical layers from the outer/pial surface inward to the white matter); they must "
                "read as ordered layers, NOT as isolated blobs, patches, islands or a jigsaw map. "
                "Label the bands by DOMAIN ID ONLY (D1, D2, … in spatial order); do NOT assign "
                "specific anatomical layer numbers or names (e.g. 'Layer 1', 'Layer 4', 'white "
                "matter') to particular bands — the domain-to-named-layer correspondence was NOT "
                "computed (ARI is permutation-invariant). Any per-gene spatial signal is typically "
                "CONCENTRATED in specific bands, not a uniform whole-tissue gradient.")
    return ""


def _tissue_clause(tissue: str) -> str:
    tissue = (tissue or "").strip()
    if not tissue or tissue.lower() == "unknown":
        return ""
    return (f" The tissue is a real {tissue} sample — render it as {tissue} tissue with anatomically "
            f"appropriate domain/region identities; do NOT relabel it as a different tissue type "
            f"(e.g. do not call {tissue} 'epithelial/stromal' if that is wrong)."
            + _laminar_geometry_hint(tissue))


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
    "measured, never an idealized full-organ atlas or extra cell types. "
    "CRITICAL — NO INVENTED NAMES: any gene, transcription-factor (TF), regulator, or cell-type "
    "NAME you print MUST be one explicitly listed in the findings above. If a network/legend needs "
    "node or category labels and none are provided, leave the nodes UNLABELLED or use neutral ids "
    "(e.g. 'Gene 1', 'CT1') — NEVER fill in plausible real gene/TF/cell-type names from background "
    "knowledge (e.g. do NOT add ESR1, FOXA1, GATA3, MYC just because the tissue is breast cancer)."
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
    summary = _run_summary_text(findings)
    summary_clause = (
        " Also render a compact MEASURED-RESULTS stats box (a small boxed panel in a corner) listing "
        f"these REAL measured values verbatim and legibly — '{summary}' — keeping every proxy / "
        "confidence label exactly as written (do NOT round, alter or drop them)." if summary else "")
    prompt = (
        "Create a PUBLICATION-QUALITY, PHOTOREALISTIC spatial-transcriptomics figure of a "
        f"real {platform} {dataset} tissue section, in the style of an expertly annotated "
        "H&E / multiplexed-fluorescence micrograph: true-to-life tissue morphology, fine "
        "cellular texture, smooth anatomical region boundaries (NOT a cartoon, NOT flat "
        "vector icons, NOT a dot/bubble diagram). Compose a COMPLETE, beautifully annotated "
        "scientific figure overlaid on the realistic tissue that communicates these analysis "
        f"findings: {body}.{summary_clause}{_tissue_clause(tissue)} Include a scale bar and a small "
        "domain-map inset. Use thin leader lines with small labels, compact well-organised legends "
        "along the right side, a sophisticated scientific colour palette, and microscopy-grade detail. "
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
    # express the REASONING honestly: state this panel's measured confidence verbatim
    conf = (findings.get("confidence") or {}).get(view.function) if view.function else None
    conf_clause = (f" In a small corner note state this result's measured confidence: "
                   f"'{conf} confidence' (render verbatim — do not upgrade it)." if conf else "")
    prompt = (
        f"Create a PUBLICATION-QUALITY, PHOTOREALISTIC {platform} {dataset} tissue-section figure "
        f"(annotated H&E / fluorescence micrograph style; realistic, NOT a cartoon)."
        f"{_tissue_clause(tissue)} {focus_text}{conf_clause} Centre the whole tissue with margins so nothing is "
        "cropped. IMPORTANT: render ALL English text and labels SHARP, high-contrast and clearly "
        f"legible. Title at the top: '{view.title} — {dataset}'. Small bottom caption: 'AI-generated "
        "from analysis findings - not raw microscopy'."
    )
    prompt += _NO_FABRICATION_CLAUSE
    if feedback:
        prompt += f" Revision needed - fix: {feedback[:400]}"
    return prompt


# ── VLM check / interpret / image post-process ──────────────────────────────

def _encode_png(path: Path, max_px: int = 0) -> str | None:
    """Base64-encode a PNG for a VLM payload. If max_px>0, downscale the COPY sent to the model
    (the saved panel on disk is untouched) so a 4K panel doesn't become a ~5MB request that is
    slow / over the API's per-image limit — the VLM judges/describes fine at ~1.5K px."""
    try:
        import base64
        data = Path(path).read_bytes()
        if max_px:
            try:
                import io
                from PIL import Image
                img = Image.open(io.BytesIO(data))
                if max(img.size) > max_px:
                    scale = max_px / max(img.size)
                    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
                    img = img.resize((max(1, int(img.size[0] * scale)),
                                      max(1, int(img.size[1] * scale))), resample)
                    buf = io.BytesIO()
                    img.convert("RGB").save(buf, format="PNG")
                    data = buf.getvalue()
            except Exception:  # noqa: BLE001 — any PIL issue -> send the original bytes
                pass
        return base64.b64encode(data).decode("ascii")
    except Exception:
        return None


def _vlm(content_text: str, image_path: Path, *, max_tokens: int, temperature: float,
         provider_start: int = 0) -> str:
    """One image+text VLM call against the gateway. Returns text or '' on failure."""
    b64 = _encode_png(image_path, max_px=int(os.getenv("SE_VLM_IMAGE_MAX_PX", "1536")))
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
            max_tokens=max_tokens, temperature=temperature,
            timeout=float(os.getenv("SE_VLM_TIMEOUT", "150")))  # never hang a panel on the gateway
        if os.getenv("ANTHROPIC_BASE_URL"):
            kwargs["api_base"] = os.getenv("ANTHROPIC_BASE_URL")
        if os.getenv("ANTHROPIC_API_KEY"):
            kwargs["api_key"] = os.getenv("ANTHROPIC_API_KEY")
        resp = _completion_with_retry(provider_start=provider_start, **kwargs)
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
            max_tokens=max_tokens, temperature=temperature,
            timeout=float(os.getenv("SE_VLM_TIMEOUT", "150")))  # never hang on the gateway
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


def _vlm_consistency_check(image_path: Path, report: dict, findings: dict,
                           provider_start: int = 0) -> dict:
    """Ask a VLM whether the illustration matches the run's findings. Never raises."""
    out = {"consistent": True, "feedback": "", "raw": ""}
    funcs = ", ".join(sorted(x for x in _executed_functions(report) if x))
    want = (f"~{findings.get('n_domains') or 'several'} spatial domains; functions depicted: {funcs}; "
            f"marker genes: {', '.join(findings.get('genes', [])[:5])}; "
            f"communication pairs: {', '.join(findings.get('comm', [])[:4])}")
    text = (
        "You are checking an AI-generated CONCEPTUAL spatial-transcriptomics illustration against "
        "the analysis findings it should depict. Findings: " + want + ". Judge whether the image "
        "shows: the right number of clearly-separated coloured domains over a realistic (non-cartoon) "
        "tissue, readable legends/labels, and nothing important cropped. Reply EXACTLY as:\n"
        "VERDICT: CONSISTENT or INCONSISTENT\nFIX: <one sentence of concrete changes, or 'none'>")
    raw = _vlm(text, image_path, max_tokens=400, temperature=0, provider_start=provider_start)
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


def _image_parallel_workers(n_panels: int) -> int:
    """How many panels to render concurrently. Default 1 (sequential — the original, always-safe
    behavior). SE_IMAGE_PARALLEL=<int> opts into concurrent rendering across the image/LLM key
    pools (each panel starts on a different key via provider_start). Capped by panel count and a
    hard ceiling so we never oversubscribe the gateway. Env-driven so it stays endpoint-agnostic."""
    try:
        want = int(os.getenv("SE_IMAGE_PARALLEL", "1") or "1")
    except ValueError:
        want = 1
    if want <= 1 or n_panels <= 1:
        return 1
    return max(1, min(want, n_panels, 8))


def _interpret_prediction(image_path: Path, report: dict, findings: dict, title: str = "",
                          fn: str | None = None, provider_start: int = 0) -> str:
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
    grn_txt = (f" GRN {_grn_edges_text(findings)}." if findings.get("grn_top_edges") else "")
    ctx = (f"Dataset: {report.get('dataset_name')} ({report.get('platform_guess')}). "
           f"~{findings.get('n_domains') or 'several'} spatial domains. Functions: {funcs}. "
           f"Marker genes: {', '.join(findings.get('genes', [])[:5])}. "
           f"Pathways: {'; '.join(findings.get('pathways', [])[:3])}. "
           f"Communication: {', '.join(findings.get('comm', [])[:4])}.{grn_txt}{evidence}")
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
    out = _vlm(text, image_path, max_tokens=650, temperature=0.2, provider_start=provider_start)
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


# (REMOVED) _maybe_upscale — STRICTLY FORBIDDEN (user rule, 2026-06-29): NO image upscaling anywhere.
# Faking higher resolution by Lanczos / any enlargement is banned; all figures MUST be gpt-image-2
# API-NATIVE resolution (SE_IMAGE_SIZE=2048x1365). If a render comes back smaller, fix the API call /
# wait window — never enlarge a smaller image.


def _stamp_conceptual_watermark(
    path: Path,
    text: str = "CONCEPTUAL AI ILLUSTRATION — NOT MEASURED DATA (see per-function figures/CSVs)",
) -> bool:
    """Deterministically stamp a 'conceptual, not data' banner onto a saved panel so it can NEVER be
    mistaken for a real data plot — we do not rely on the image model to render the caption. The real,
    data-derived matplotlib figures remain the measured-data evidence. Best-effort: never raises."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.open(path).convert("RGB")
        w, h = img.size
        draw = ImageDraw.Draw(img, "RGBA")
        bar_h = max(30, h // 22)
        draw.rectangle([0, h - bar_h, w, h], fill=(0, 0, 0, 150))      # translucent bottom strip
        size = max(15, bar_h // 2)
        font = None
        for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
            try:
                font = ImageFont.truetype(name, size)
                break
            except Exception:  # noqa: BLE001
                continue
        if font is None:
            font = ImageFont.load_default()
        draw.text((max(6, w // 100), h - bar_h + max(2, bar_h // 6)), text,
                  fill=(255, 255, 255, 235), font=font)
        img.save(path)
        return True
    except Exception:  # noqa: BLE001 — never sink a panel on a watermark failure
        return False


_FN_NICE = {
    "quality_control": "Quality control", "spatial_domain_detection": "Spatial domains",
    "spatial_variable_genes": "Spatially variable genes", "pathway_enrichment": "Pathway enrichment",
    "cell_communication": "Cell communication", "gene_regulatory_network": "Gene regulatory network",
    "cell_type_annotation": "Cell-type annotation", "deconvolution": "Deconvolution",
}


def _analysis_card_blocks(report: dict, f: dict) -> list[tuple]:
    """Deterministic, EXACT rich-text content for the reasoning card: the blind tool selection
    (the product's core innovation), key measured results, GRN regulators (reliable here, unlike
    on the gpt-image-2 graph), and the honesty caveat. All values come straight from report/findings."""
    b: list[tuple] = [("title", f"ANALYSIS & REASONING — {report.get('dataset_name','sample')} "
                                f"({report.get('platform_guess','spatial')})")]
    b.append(("header", "Blind tool selection  —  chosen WITHOUT ground truth (the agent's reasoning)"))
    for fn in report.get("functions", []):
        used, cand = fn.get("tool_used"), fn.get("tool_candidates") or []
        if used and cand:
            conf = fn.get("confidence")
            tag = f"   [{conf} confidence]" if conf else ""
            b.append(("bullet", f"{_FN_NICE.get(fn['function'], fn['function'])}: {used}  "
                                f"← from {{{', '.join(cand)}}}{tag}"))
    b.append(("header", "Key measured results"))
    if f.get("n_spots"):
        b.append(("bullet", f"{f['n_spots']} spots/cells profiled"))
    _sdd_acc = [f"{lbl} {f[k]}" for k, lbl in (("sdd_ari", "ARI"), ("sdd_nmi", "NMI"),
                                               ("downstream_ari", "downstream ARI")) if f.get(k) is not None]
    if f.get("n_domains") or _sdd_acc:
        _dm = f"{f['n_domains']} spatial domains" if f.get("n_domains") else "spatial domains"
        b.append(("bullet", _dm + (f"  —  {', '.join(_sdd_acc)} vs annotation" if _sdd_acc else "")))
    if f.get("n_genes_total"):
        b.append(("bullet", f"{f['n_genes_total']} genes profiled; top SVGs: {', '.join(f.get('genes', [])[:6])}"))
    if f.get("n_pathways_sig") is not None and f.get("n_pathways_tested") is not None:
        top = f.get("pathways_scored") or []
        extra = f"  —  top {top[0][0]} ({f.get('pathway_score_label', 'score')} {top[0][1]})" if top else ""
        b.append(("bullet", f"{f['n_pathways_sig']}/{f['n_pathways_tested']} pathways significant{extra}"))
    if f.get("n_celltyped"):
        m = [x for x in (f.get("celltype_method"),
                         f"accuracy {f['celltype_accuracy']}" if f.get("celltype_accuracy") is not None else None) if x]
        b.append(("bullet", f"{f['n_celltyped']} cells cell-typed" + (f" ({', '.join(m)})" if m else "")))
        if f.get("celltypes"):
            b.append(("bullet", f"     types: {', '.join(f['celltypes'][:8])}"))
    if f.get("n_deconv_refs"):
        m = [x for x in (f.get("deconv_method"),
                         f"JSD {f['deconv_jsd']}" if f.get("deconv_jsd") is not None else None) if x]
        b.append(("bullet", f"deconvolution over {f['n_deconv_refs']} reference cell types"
                            + (f" ({', '.join(m)})" if m else "")))
    if f.get("n_cci") is not None:
        b.append(("bullet", f"{f['n_cci']} inter-domain spatial contacts (spatial-proximity PROXY, "
                            "not ligand-receptor)"))
    if f.get("n_grn_edges") is not None:
        kind = "GRNBoost2 inference, not validated" if f.get("grn_directed") else "co-expression proxy"
        b.append(("bullet", f"{f['n_grn_edges']} GRN edges"
                            + (f" over {f['n_grn_tfs']} TFs" if f.get("n_grn_tfs") else "") + f" ({kind})"))
        if f.get("grn_top_edges"):
            b.append(("bullet", f"     top regulators: {', '.join(f['grn_top_edges'][:6])}"))
    if f.get("doublet_rate") is not None:
        b.append(("bullet", f"{f['doublet_rate']}% predicted doublets"))
    b.append(("header", "Overall"))
    if f.get("overall_confidence"):
        b.append(("bullet", f"overall confidence: {f['overall_confidence']}"))
    b.append(("note", "Tools were selected BLIND (no ground truth); GT used ONLY to score. proxy / "
                      "low-confidence results are labelled as such. The companion gpt-image-2 panels are "
                      "CONCEPTUAL illustrations — the data-derived plots live in figures/ and the CSVs."))
    return b


def _render_analysis_card(report: dict, findings: dict, out_path: Path) -> bool:
    """PIL-render the reasoning card with EXACT text (no gpt-image-2 typos). Best-effort; never raises."""
    try:
        from PIL import Image, ImageDraw, ImageFont

        def font(sz: int, bold: bool = False):
            for n in (("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), "DejaVuSans.ttf"):
                try:
                    return ImageFont.truetype(n, sz)
                except Exception:  # noqa: BLE001
                    continue
            return ImageFont.load_default()

        # width follows the configured render size (2K default) so the reasoning card matches the gpt-image
        # panels; fonts/spacing scale with it so the layout stays identical, just at higher resolution.
        try:
            W = int(os.getenv("SE_IMAGE_SIZE", "2048x2048").split("x")[0])
        except Exception:  # noqa: BLE001
            W = 2048
        S = W / 1536.0
        PAD = int(round(50 * S))
        SZ = {k: int(round(v * S)) for k, v in {"title": 34, "header": 25, "bullet": 21, "note": 18}.items()}
        FT = {"title": font(SZ["title"], True), "header": font(SZ["header"], True),
              "bullet": font(SZ["bullet"]), "note": font(SZ["note"])}
        blocks = _analysis_card_blocks(report, findings)
        scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))

        def wrap(text: str, fnt, maxw: int) -> list[str]:
            words, lines, cur = text.split(" "), [], ""
            for w in words:
                t = (cur + " " + w).strip()
                if scratch.textlength(t, font=fnt) <= maxw or not cur:
                    cur = t
                else:
                    lines.append(cur); cur = w
            if cur:
                lines.append(cur)
            return lines

        # lay out into (font, text, color, x) lines, computing total height
        laid: list[tuple] = []
        y = PAD
        for kind, text in blocks:
            fnt = FT[kind]
            lh = SZ[kind] + int(round((10 if kind == "bullet" else 8) * S))
            if kind in ("header", "title"):
                y += int(round(14 * S))
            indent = PAD + (int(round(26 * S)) if kind == "bullet" else 0)
            color = ((20, 20, 20) if kind == "title" else (10, 60, 120) if kind == "header"
                     else (90, 90, 90) if kind == "note" else (35, 35, 35))
            prefix = "• " if kind == "bullet" and not text.startswith(" ") else ""
            for ln in wrap(prefix + text, fnt, W - indent - PAD):
                laid.append((fnt, ln, color, indent, y)); y += lh
            if kind == "title":
                y += int(round(6 * S))
        H = int(y) + PAD
        img = Image.new("RGB", (W, H), (250, 250, 249))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W - 1, H - 1], outline=(210, 210, 210), width=2)
        # (removed per user request 2026-06-30) — no horizontal rule under the title.
        for fnt, ln, color, x, yy in laid:
            d.text((x, yy), ln, fill=color, font=fnt)
        img.save(out_path)
        return True
    except Exception:  # noqa: BLE001
        return False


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
    # Tagged, so a later embedding (a second pass that retries failed panels) replaces these cells instead
    # of appending a second copy of the whole prediction section.
    return {"cell_type": "markdown", "metadata": {"cartographer": True}, "source": text}


def _src(cell: dict) -> str:
    s = cell.get("source", "")
    return "".join(s) if isinstance(s, list) else str(s)


def _step_function(step_header_src: str) -> str | None:
    low = step_header_src.lower()
    for k, v in _TITLE_TO_FN.items():
        if k in low:
            return v
    return None


def _panel_block(panel: dict, out_dir: Path | None = None) -> list[dict]:
    """Markdown cells for one predicted panel: confidence-scaled honesty label + image +
    figure↔text↔evidence interpretation. A panel inside the run directory is linked by its relative path, so the
    notebook shows the native file as saved; inlining each 4K PNG as base64 made one notebook 80 MB (2026-09-29).
    A panel elsewhere is still inlined."""
    import base64
    from urllib.parse import quote
    cells = [_md_cell(f"#### {panel.get('title', 'Predicted view')}\n\n"
                      f"> {_TONE_LABEL.get(panel.get('tone', 'cautious'), _TONE_LABEL['cautious'])}")]
    p = Path(panel["path"])
    if p.exists():
        try:
            rel = p.resolve().relative_to(Path(out_dir).resolve()).as_posix() if out_dir is not None else None
        except ValueError:
            rel = None
        if rel:
            src = quote(rel)
        else:
            src = f"data:image/png;base64,{base64.b64encode(p.read_bytes()).decode('ascii')}"
        cells.append(_md_cell(f"![{panel.get('title', 'predicted')}]({src})"))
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
        # cells an earlier embedding placed come out first; the full current set goes back in below
        cells = [c for c in nb.get("cells", []) if not (c.get("metadata") or {}).get("cartographer")]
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
                        out += _panel_block(p, out_dir)
                    placed.add(fn)
        # focused panels whose function had no matching step fall back to the summary
        for fn, ps in by_fn.items():
            if fn not in placed:
                summary = ps + summary
        if summary:
            out.append(_md_cell("## Predicted spatial organization — summary (by the Cartographer agent)"))
            out.append(_md_cell(
                "### Why\n\nA comprehensive AI-rendered view integrating the analysis, plus any cross-"
                f"cutting predictions, grounded in our actual findings (~{findings.get('n_domains') or 'several'} spatial "
                "domains and the real marker genes / pathways / communication). These are illustrations — "
                "not measured data; the quantitative results are in the per-function figures/CSVs above."))
            for p in summary:
                out += _panel_block(p, out_dir)
            out.append(_md_cell(f"> {_DISCLAIMER}"))
        nb["cells"] = out
        nb_path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    except Exception:
        return False


# ── the Cartographer agent ──────────────────────────────────────────────────

@dataclass
class CartographerConfig:
    # gpt-image-2 renders TRUE native 2K ONLY at the square 2048x2048 — every other large aspect
    # (2048x1365, 2048x1536, 1792x1024 …) silently degrades to ~1254x1254 (verified by direct API
    # probe, 2026-06-29). So the native-2K size is the square. NEVER upscale (see no-upscale rule).
    size: str = "2048x2048"
    refine_rounds: int = 2
    target_px: int = 2048
    max_panels: int = 8


class Cartographer:
    """Predictive spatial-visualization agent. Owns a declarative view registry that
    can be extended via :meth:`register_view` (so new analysis functions need no
    control-flow edits). See module docstring for the extension example."""

    name = "Cartographer"

    def __init__(self, *, size: str | None = None, refine_rounds: int = 2,
                 target_px: int | None = None, max_panels: int = 8,
                 views: list[ViewSpec] | None = None):
        # Render size: TRUE native 2K from gpt-image-2 is the SQUARE 2048x2048 only (other large
        # aspects degrade to ~1254 — verified by API probe). env SE_IMAGE_SIZE overrides for the
        # current render pool. NO upscaling anywhere — a smaller render is fixed at the API, never enlarged.
        size = size or os.getenv("SE_IMAGE_SIZE", "2048x2048")
        if target_px is None:
            try:
                target_px = int(str(size).lower().split("x")[0])
            except Exception:
                target_px = 2048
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
    # The send ledger (predicted_visualizations/send_ledger.json) counts, per panel key, the image requests that were
    # sent and failed, across passes and processes. With SE_IMAGE_MAX_FAILED_SENDS=N a panel that has failed N times
    # is not sent again: the user allowed one redraw of a failed image, at most 2 sends (2026-09-29).
    _LEDGER_LOCK = threading.Lock()

    @staticmethod
    def _ledger_entry(panel_dir: Path, key: str) -> dict:
        try:
            return json.loads((panel_dir / "send_ledger.json").read_text(encoding="utf-8")).get(key) or {}
        except (OSError, ValueError):
            return {}

    @classmethod
    def _ledger_record_failure(cls, panel_dir: Path, key: str, error: str) -> None:
        with cls._LEDGER_LOCK:
            path = panel_dir / "send_ledger.json"
            try:
                ledger = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                ledger = {}
            entry = ledger.setdefault(key, {"failed_sends": 0, "errors": []})
            entry["failed_sends"] += 1
            entry["errors"].append({"at": time.strftime("%Y-%m-%d %H:%M:%S"), "error": str(error)[:300]})
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)

    def _gen_panel(self, report: dict, out_dir: Path, view: ViewSpec, findings: dict,
                   tissue: str, idx: int, tone: str = "cautious", provider_start: int = 0) -> dict:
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

        # A later pass over a finished run (scripts/generate_predicted_visuals.py) keeps panels an earlier pass
        # already drew, so only the failed ones cost another image request.
        skip_existing = os.getenv("SE_PREDICT_SKIP_EXISTING", "").strip().lower() in {"1", "true", "yes", "on"}
        if skip_existing and not out_path.exists():
            # the plan can number the same view differently on a later pass; the key names the panel
            drawn = sorted(panel_dir.glob(f"[0-9][0-9]_{view.key}.png"))
            out_path = drawn[0] if drawn else out_path
        if out_path.exists() and skip_existing:
            res.update(status="ok", path=str(out_path), reused=True)
            res["interpretation"] = _interpret_prediction(out_path, report, findings, view.title, view.function,
                                                           provider_start=provider_start)
            res["consistent"] = None
            return res
        max_failed = int(os.getenv("SE_IMAGE_MAX_FAILED_SENDS", "0") or 0)
        so_far = self._ledger_entry(panel_dir, view.key)
        if max_failed and so_far.get("failed_sends", 0) >= max_failed:
            last = (so_far.get("errors") or [{}])[-1].get("error", "")
            res.update(status="fail", error=f"not sent: {so_far['failed_sends']} failed sends already, the limit is "
                                            f"{max_failed} (last: {last})")
            return res
        rounds = self.cfg.refine_rounds if view.refine else 0
        prompt, ok = _prompt(), False
        for rnd in range(max(1, rounds + 1)):
            gen = generate_image(prompt, out_path=out_path, size=self.cfg.size,
                                 provider_start=provider_start)
            if gen.get("status") != "ok" and gen.get("sent"):
                self._ledger_record_failure(panel_dir, view.key, str(gen.get("error")))
            if gen.get("status") != "ok":
                # A failed request is not re-sent: the refine rounds exist to redraw an image the consistency check
                # rejected, and re-using them as retries resent failed requests (2026-09-29 gateway rules).
                res["rounds"].append({"round": rnd + 1, "gen": "fail", "error": gen.get("error")})
                break
            ok = True
            if rounds == 0:
                break
            check = _vlm_consistency_check(out_path, report, findings, provider_start=provider_start)
            res["rounds"].append({"round": rnd + 1, "consistent": check["consistent"], "feedback": check["feedback"]})
            if check["consistent"] or rnd >= rounds:
                break
            prompt = _prompt(check["feedback"])
        if not ok:
            res["status"] = "fail"
            return res
        # NO post-hoc upscaling — gpt-image-2 renders NATIVE 2K (SE_IMAGE_SIZE). Upscaling was removed so the
        # deployed figures are the model's true native resolution, never a Lanczos-enlarged smaller image.
        if os.getenv("SE_IMAGE_NATIVE_ONLY", "0").strip().lower() not in {"1", "true", "yes", "on"}:
            _stamp_conceptual_watermark(out_path)  # deterministic 'not measured data' banner
        if view.key == "overview":  # root copy for back-compat references
            try:
                import shutil
                shutil.copyfile(out_path, out_dir / "predicted_visualization.png")
            except Exception:
                pass
        res["status"] = "ok"
        res["path"] = str(out_path)
        res["interpretation"] = _interpret_prediction(out_path, report, findings, view.title, view.function,
                                                       provider_start=provider_start)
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
            workers = _image_parallel_workers(len(plan))
            if workers > 1:
                from concurrent.futures import ThreadPoolExecutor
                panel_results: list = [None] * len(plan)
                with ThreadPoolExecutor(max_workers=workers) as ex:
                    futs = {ex.submit(self._gen_panel, report, out_dir, p["view"], findings,
                                      tissue, i + 1, p["tone"], i): i
                            for i, p in enumerate(plan)}
                    for fut in futs:
                        i = futs[fut]
                        try:
                            panel_results[i] = fut.result()
                        except Exception as e:  # noqa: BLE001 — one panel must never sink the set
                            panel_results[i] = {"key": plan[i]["view"].key, "status": "fail",
                                                "error": f"{type(e).__name__}: {str(e)[:120]}"}
            else:
                panel_results = [self._gen_panel(report, out_dir, p["view"], findings, tissue,
                                                 i + 1, p["tone"], i)
                                 for i, p in enumerate(plan)]
            # Deterministic rich reasoning card (PIL, EXACT text): blind tool selection + key results
            # + GRN regulators — the analysis reasoning the gpt-image-2 panels can't render reliably.
            try:
                card = out_dir / "predicted_visualizations" / "00_analysis_card.png"
                if _render_analysis_card(report, findings, card):
                    panel_results.insert(0, {"key": "analysis_card", "title": "Analysis & reasoning",
                                             "status": "ok", "path": str(card)})
            except Exception:  # noqa: BLE001
                pass
            result["panels"] = panel_results
            ok_panels = [p for p in panel_results if p.get("status") == "ok"]
            if not ok_panels:
                result["status"] = "fail"
                result["error"] = "no prediction panels generated"
                return result
            result["status"] = "ok"
            result["n_panels"] = len(ok_panels)
            # A run where every API panel failed still reaches here, because the deterministic
            # PIL card always succeeds — so "ok" alone hides a total image-API outage. Say the
            # failures out loud and keep them in the manifest; a silent 1-panel run looked
            # identical to a healthy 8-panel one until this was added.
            failed = [p for p in panel_results if p.get("status") != "ok"]
            result["n_failed_panels"] = len(failed)
            if failed:
                first = next((str(p.get("error") or (p.get("rounds") or [{}])[-1].get("error"))
                              for p in failed), "")
                print(f"  [Core8] WARNING: {len(failed)}/{len(panel_results)} prediction panel(s) "
                      f"FAILED ({', '.join(p.get('key', '?') for p in failed)}); first error: "
                      f"{str(first)[:160]}")
            result["path"] = next((p["path"] for p in ok_panels if p["key"] == "overview"), ok_panels[0]["path"])
            result["embedded_in_notebook"] = _embed_prediction_into_notebook(out_dir, ok_panels, findings)
            self._write_manifest(out_dir, ok_panels, tissue, failed=failed)
        except Exception as e:  # noqa: BLE001
            result["status"] = "fail"
            result["error"] = f"{type(e).__name__}: {str(e)[:160]}"
        return result

    def _write_manifest(self, out_dir: Path, ok_panels: list, tissue: str,
                        *, failed: list | None = None) -> None:
        try:
            import json
            manifest = {"agent": self.name, "schema_version": VISUALIZATION_SCHEMA_VERSION,
                        "tissue": tissue, "n_panels": len(ok_panels),
                        "panels": [{"key": p["key"], "title": p["title"],
                                    "file": str(Path(p["path"]).relative_to(out_dir)),
                                    "consistent": p.get("consistent")} for p in ok_panels]}
            # Failures belong in the record too. Without them a manifest listing one panel
            # is indistinguishable from a run that only ever planned one.
            if failed:
                manifest["n_failed_panels"] = len(failed)
                manifest["failed_panels"] = [
                    {"key": p.get("key"),
                     "error": str(p.get("error")
                                  or (p.get("rounds") or [{}])[-1].get("error") or "")[:300]}
                    for p in failed]
            (out_dir / "predicted_visualizations" / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


def generate_predicted_visualization(
    report: dict,
    out_dir: str | Path,
    *,
    size: str | None = None,          # None -> SE_IMAGE_SIZE (4K default), 2K floor on >8min
    refine_rounds: int = 2,
    target_px: int | None = None,
    tissue: str = "",
    max_panels: int = 8,
    **_ignored: Any,
) -> dict[str, Any]:
    """Back-compat functional entry point — delegates to the Cartographer agent."""
    return Cartographer(size=size, refine_rounds=refine_rounds, target_px=target_px,
                        max_panels=max_panels).visualize(report, out_dir, tissue=tissue)
