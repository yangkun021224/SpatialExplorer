"""R4 phase D — QUANTITATIVE, leakage-free plausibility of the agent's BLIND outputs.

For each no-GT tissue we curate canonical biology (markers / TFs / ligand-receptor pairs / pathway
keywords) FROM TEXTBOOK KNOWLEDGE — never from the agent's output — then measure overlap with what the
agent produced blind (top SVGs, GRN regulators+targets, CCI pairs, enriched pathways). This turns the
qualitative "biologically coherent" judgement into a per-tissue number for the paper. GT is never used;
the reference is tissue-TYPE biology, not any per-dataset published answer (leakage-free, as in R4).

Usage: PYTHONPATH=src python scripts/r4_plausibility_score.py [tissue ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent.parent

# ── curated canonical biology (leakage-free; from standard references, not the agent) ──────────────
# Mouse brain (coronal + sagittal anterior/posterior share core CNS biology; posterior adds cerebellum).
_BRAIN = {
    "markers": ["Snap25", "Meg3", "Nrgn", "Plp1", "Mbp", "Mobp", "Mal", "Mog", "Olig1", "Olig2",
                "Gfap", "Aqp4", "Slc1a2", "Camk2a", "Nefl", "Nefm", "Calb1", "Calb2", "Pcp2", "Pcp4",
                "Gabra6", "Prox1", "Neurod6", "Cck", "Sst", "Vip", "Gad1", "Gad2", "Th", "Mobp"],
    "tfs": ["Olig1", "Olig2", "Sox10", "Neurod1", "Neurod2", "Neurod6", "Mef2c", "Foxg1", "Tbr1",
            "Sox2", "Egr1", "Fos", "Myt1l", "Nr2f1", "Bcl11b", "Satb2"],
    "lr_pairs": [("NRXN1", "NLGN1"), ("BDNF", "NTRK2"), ("EFNA5", "EPHA4"), ("PSAP", "GPR37")],
    "pathways": ["neuro", "synap", "axon", "myelin", "glial", "oligodendro", "calcium",
                 "neurotransmitt", "gaba", "glutamat", "nervous"],
}
TISSUE_REF = {
    "mouse_brain_coronal": _BRAIN,
    "mouse_brain_anterior": _BRAIN,
    "mouse_brain_posterior": {**_BRAIN, "markers": _BRAIN["markers"] + ["Calb1", "Pcp2", "Gabra6", "Cbln3", "Car8"]},
    "human_lymph_node": {
        "markers": ["MS4A1", "CD19", "CD79A", "CD79B", "CD3D", "CD3E", "CD8A", "IL7R", "MZB1", "XBP1",
                    "IGHG1", "IGHG3", "IGKC", "IGLC2", "BCL6", "CXCL13", "CCL19", "CCL21", "CXCR5",
                    "CCR7", "CD52", "PTPRC", "CD74", "HLA-DRA"],
        "tfs": ["XBP1", "BCL6", "PRDM1", "IRF4", "PAX5", "SPIB", "MEF2B", "FOXP3", "EBF1", "POU2AF1"],
        "lr_pairs": [("CXCL13", "CXCR5"), ("CCL21", "CCR7"), ("CCL19", "CCR7"), ("CXCL12", "CXCR4")],
        "pathways": ["immun", "b cell", "t cell", "chemokine", "interferon", "allograft", "complement",
                     "myc", "lymph", "inflammat", "antigen"],
    },
    "breast_cancer": {
        "markers": ["KRT8", "KRT18", "KRT19", "EPCAM", "ESR1", "GATA3", "FOXA1", "ERBB2", "MKI67",
                    "COL1A1", "FN1", "PGR", "KRT5", "KRT14", "CDH1", "MUC1", "KRT7", "TACSTD2"],
        "tfs": ["ESR1", "GATA3", "FOXA1", "SPDEF", "XBP1", "MYC", "TFAP2A", "TFAP2C", "GRHL2"],
        "lr_pairs": [("COL1A1", "ITGB1"), ("FN1", "ITGB1"), ("CXCL12", "CXCR4")],
        "pathways": ["estrogen", "emt", "epithelial", "prolifer", "myc", "e2f", "breast", "mammary",
                     "apical", "keratin"],
    },
    "human_heart": {
        "markers": ["TNNT2", "TNNI3", "MYH6", "MYH7", "ACTC1", "NPPA", "NPPB", "TTN", "MYL2", "MYL7",
                    "PLN", "RYR2", "PECAM1", "VWF", "DCN", "COL1A1", "COL3A1", "MYBPC3", "CSRP3", "TNNC1"],
        "tfs": ["GATA4", "NKX2-5", "TBX5", "MEF2A", "MEF2C", "MYOCD", "TBX20", "HAND1", "HAND2", "GATA6"],
        "lr_pairs": [("COL1A1", "ITGB1"), ("COL3A1", "ITGB1"), ("NPPA", "NPR1")],
        "pathways": ["cardiac", "muscle", "myocardi", "oxidative phosphor", "fatty acid", "contracti",
                     "sarcomere", "calcium", "heart", "mitochond"],
    },
}

TOP_SVG = 50
TOP_GRN_TF = 25
TOP_GRN_TARGET = 100


def _ci(s):  # case-insensitive set
    return {str(x).upper() for x in s}


def score_tissue(key: str, out_dir: Path) -> dict:
    ref = TISSUE_REF[key]
    D = out_dir / "csv"
    res = {"tissue": key, "svg": None, "grn_tf": None, "grn_target": None, "cci": None, "pathway": None,
           "highlights": []}

    # SVG — top-K spatially variable genes ∩ canonical markers
    svg_f = D / "spatial_variable_genes.csv"
    if svg_f.exists():
        df = pd.read_csv(svg_f)
        col = "gene" if "gene" in df.columns else ("feature_name" if "feature_name" in df.columns else df.columns[0])
        top = list(df.sort_values("rank")[col].head(TOP_SVG)) if "rank" in df.columns else list(df[col].head(TOP_SVG))
        hits = sorted(_ci(top) & _ci(ref["markers"]))
        res["svg"] = {"k": TOP_SVG, "n_hits": len(hits), "hits": hits}
        if hits:
            res["highlights"].append(f"SVG∩markers: {', '.join(hits[:8])}")

    # GRN — top regulators ∩ canonical TFs; top targets ∩ markers
    grn_f = D / "grn_adapter_bridge" / "arboreto_grnboost2" / "grn_edges.v1.csv"
    if grn_f.exists():
        g = pd.read_csv(grn_f)
        topreg = list(g.sort_values("importance", ascending=False)["regulator"].drop_duplicates().head(TOP_GRN_TF))
        tgt = list(g.sort_values("importance", ascending=False)["target"].drop_duplicates().head(TOP_GRN_TARGET))
        tf_hits = sorted(_ci(topreg) & _ci(ref["tfs"]))
        tgt_hits = sorted(_ci(tgt) & _ci(ref["markers"]))
        res["grn_tf"] = {"k": TOP_GRN_TF, "n_hits": len(tf_hits), "hits": tf_hits}
        res["grn_target"] = {"k": TOP_GRN_TARGET, "n_hits": len(tgt_hits), "hits": tgt_hits}
        if tf_hits:
            res["highlights"].append(f"GRN regulators (canonical TFs): {', '.join(tf_hits[:8])}")
        if tgt_hits:
            res["highlights"].append(f"GRN targets (markers): {', '.join(tgt_hits[:8])}")

    # CCI — blind ligand-receptor pairs ∩ canonical pairs
    cci_f = D / "cell_communication_adapter_bridge" / "spacci" / "spacci_global_result.v1.csv"
    if cci_f.exists():
        c = pd.read_csv(cci_f)
        if {"ligand", "receptor"} <= set(c.columns):
            blind_pairs = _ci({f"{l}-{r}" for l, r in zip(c["ligand"], c["receptor"])})
            ref_pairs = _ci({f"{l}-{r}" for l, r in ref["lr_pairs"]})
            hits = sorted(blind_pairs & ref_pairs)
            res["cci"] = {"n_blind": len(blind_pairs), "n_hits": len(hits), "hits": hits}
            if hits:
                res["highlights"].append(f"CCI pairs (canonical): {', '.join(hits[:6])}")

    # Pathway — enriched terms matching expected tissue-process keywords
    terms = []
    for pf in [D / "pathway_adapter_bridge" / "gseapy_dual" / "pathway_ora_result.v1.csv",
               D / "pathway_adapter_bridge" / "gseapy_dual" / "pathway_prerank_result.v1.csv"]:
        if pf.exists():
            p = pd.read_csv(pf)
            tcol = "Term" if "Term" in p.columns else ("term" if "term" in p.columns else None)
            if tcol:
                terms += list(p[tcol].astype(str))
    if terms:
        kws = ref["pathways"]
        # normalize underscores -> spaces so multi-word keywords ("fatty acid") match HALLMARK_FATTY_ACID_*
        matched = sorted({t for t in terms if any(kw in t.lower().replace("_", " ") for kw in kws)})
        res["pathway"] = {"n_terms": len(terms), "n_matched": len(matched), "matched": matched[:10]}
        if matched:
            res["highlights"].append(f"pathways (expected): {', '.join(t[:32] for t in matched[:5])}")
    return res


def main() -> None:
    runs = {
        "mouse_brain_coronal": "outputs/r4_deployment/mouse_brain_coronal",
        "human_lymph_node": "outputs/r4_deployment/human_lymph_node",
        "breast_cancer": "outputs/r4_deployment/human_breast_cancer",
        "human_heart": "outputs/r4_deployment/human_heart",
        "mouse_brain_anterior": "outputs/r4_deployment/mouse_brain_anterior",
        "mouse_brain_posterior": "outputs/r4_deployment/mouse_brain_posterior",
    }
    keys = sys.argv[1:] or list(runs)
    all_res = []
    for k in keys:
        out = REPO / runs[k]
        if not (out / "analysis_report.json").exists():
            print(f"[{k}] no report yet — skipping"); continue
        r = score_tissue(k, out)
        all_res.append(r)
        print(f"\n===== {k} =====")
        for fn in ("svg", "grn_tf", "grn_target", "cci", "pathway"):
            v = r.get(fn)
            if v:
                nh = v.get("n_hits", v.get("n_matched"))
                print(f"  {fn:11s}: {nh} hit(s)  {v.get('hits', v.get('matched'))}")
        print("  HIGHLIGHTS:")
        for h in r["highlights"]:
            print(f"    - {h}")
    outp = REPO / "outputs/r4_deployment/plausibility_scores.json"
    outp.write_text(json.dumps(all_res, indent=2), encoding="utf-8")
    print(f"\nwrote {outp}")


if __name__ == "__main__":
    main()
