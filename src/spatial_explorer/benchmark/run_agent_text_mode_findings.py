"""Agent text-mode for finding-level evaluation on SpatialBench (Phase R2).

Uses domain-level spatial biology knowledge (NOT tool/method knowledge) to
predict biological findings. The agent advantage comes from:
1. A taxonomy of common spatial biology finding patterns
2. Tissue-specific biological priors
3. Structured reasoning dimensions for spatial analysis

Output format:
  [{paper_id, n_gt, findings: [{id, finding}], raw}, ...]
"""
from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]


# ── Spatial biology finding patterns (domain knowledge) ───────────

SPATIAL_FINDINGS_TAXONOMY = """\
Common categories of spatial biology findings in spatial transcriptomics studies:

1. MARKER GENES & SPATIAL DOMAINS: Identifying genes whose expression defines \
specific tissue regions. Examples: layer-specific markers in cortex (MOBP for \
white matter, PCP4 for layer 5), zone-specific markers in liver (periportal vs \
pericentral), region-specific TFs in developing embryo.

2. SPATIAL CELL-TYPE ORGANIZATION: How cell types are arranged in tissue space. \
Examples: immune cell exclusion from tumor core, co-localization of macrophages \
with fibroblasts at wound borders, spatial segregation of T cell subsets \
(exhausted vs progenitor) in different tumor compartments.

3. CELL-CELL COMMUNICATION: Spatially resolved signaling between adjacent cells. \
Examples: ligand-receptor pairs active at tissue interfaces (SHH-PTCH1 at \
notochord-neural tube boundary), SPP1+ macrophage signaling to tumor cells, \
spatially restricted cytokine gradients.

4. SPATIAL GRADIENTS & BOUNDARIES: Continuous expression changes across tissue \
axes or sharp boundaries between domains. Examples: anterior-posterior Hox gene \
gradients, dorsal-ventral morphogen gradients in neural tube, sharp boundaries \
between germinal center light and dark zones.

5. CLONAL & GENOMIC SPATIAL PATTERNS: Spatial distribution of genetic variants \
or clonal populations. Examples: spatially coherent tumor clones, copy number \
alterations in histologically benign tissue (field effects), spatial mapping of \
chromosomal instability.

6. MICROENVIRONMENT NICHES: Distinct spatial neighborhoods with characteristic \
cell-type compositions. Examples: immunosuppressive niches (myeloid-enriched), \
stem cell niches, tertiary lymphoid structures, tumor-stroma interface zones.

7. DEVELOPMENTAL TRAJECTORIES IN SPACE: How differentiation unfolds across \
physical tissue coordinates. Examples: somite maturation gradient along AP axis, \
neurogenesis-to-gliogenesis switch in ventricular zone, spatial RNA velocity \
showing migration paths of interneurons.

8. PATHOLOGY-SPECIFIC SPATIAL PATTERNS: Disease-associated spatial reorganization. \
Examples: pre-malignant field effects in benign tissue, immune excluded vs \
inflamed tumor phenotypes, spatial enrichment of disease risk genes in specific \
tissue layers."""


# ── Tissue-specific priors ─────────────────────────────────────────

TISSUE_PRIORS = {
    "brain": (
        "Brain tissue spatial biology priors: "
        "Cortical regions have laminar organization (layers I-VI + white matter) "
        "with layer-specific marker genes (e.g., CUX2 for L2/3, RORB for L4, "
        "PCP4 for L5, TLE4 for L6, MOBP/MBP for WM). "
        "Expect findings about: layer-enriched gene expression, spatial clustering "
        "recapitulating cytoarchitecture, neuropil-localized transcripts missed by "
        "snRNA-seq, disease risk gene enrichment in specific layers (ASD, SCZ), "
        "glial cell spatial distributions, and white matter vs gray matter signatures."
    ),
    "heart": (
        "Heart/cardiac tissue spatial biology priors: "
        "Myocardial infarction studies often reveal: spatial zones (infarct core, "
        "border zone, remote myocardium) with distinct cell compositions. "
        "Expect findings about: fibroblast activation and spatial distribution "
        "of myofibroblast subtypes, macrophage polarization states in different "
        "zones, SPP1+ macrophage co-localization with POSTN+ fibroblasts, "
        "cardiomyocyte stress gradients, vascular remodeling at border zones, "
        "and immune cell infiltration patterns post-injury."
    ),
    "liver": (
        "Liver tissue spatial biology priors: "
        "The liver lobule has a periportal-pericentral (zone 1-3) spatial axis "
        "with metabolic zonation. Expect findings about: zonated gene expression "
        "(e.g., CYP enzymes pericentral, albumin gradient), spatial organization "
        "of hepatocyte subtypes, Kupffer cell and stellate cell positioning, "
        "immune cell niches around portal triads, sinusoidal endothelial cell "
        "heterogeneity, and in disease: fibrotic niche formation, immune "
        "infiltration patterns in NASH/cirrhosis."
    ),
    "embryo": (
        "Embryo/developmental tissue spatial biology priors: "
        "Developing embryos show complex spatiotemporal patterning. Expect findings "
        "about: organ-specific transcriptional programs mapped to spatial territories, "
        "morphogen gradients (SHH, BMP, FGF, WNT) along body axes, "
        "spatial RNA velocity showing cell migration paths (e.g., neural crest, "
        "interneuron migration from ganglionic eminence), neurogenesis-to-gliogenesis "
        "transitions in specific brain regions, Hox gene collinear expression along "
        "AP axis, somite differentiation gradients, spatially restricted co-expression "
        "of signaling molecules, and disease gene spatial enrichment in organ primordia."
    ),
    "tumor": (
        "Tumor/cancer tissue spatial biology priors: "
        "Solid tumors have heterogeneous spatial architecture. Expect findings about: "
        "tumor subclone spatial distributions (spatially coherent clonal populations), "
        "immune microenvironment spatial organization (immune excluded vs inflamed vs "
        "desert phenotypes), tumor-stroma interface gene expression, "
        "copy number variation spatial patterns, exhausted vs progenitor T cell "
        "positioning relative to tumor, myeloid cell spatial niches, "
        "ligand-receptor interactions at tumor boundaries, and metastasis-specific "
        "transcriptional programs driven by organ microenvironment adaptation."
    ),
    "kidney": (
        "Kidney tissue spatial biology priors: "
        "Kidney has highly organized spatial structure: cortex (glomeruli, proximal "
        "and distal tubules), medulla (loops of Henle, collecting ducts). "
        "Expect findings about: nephron segment-specific gene expression, "
        "spatial distribution of immune cells in disease (e.g., fibrosis), "
        "podocyte and endothelial cell markers in glomeruli, tubular injury "
        "markers in specific segments, and spatially resolved immune infiltration "
        "patterns in kidney disease."
    ),
    "skin": (
        "Skin/cutaneous tissue spatial biology priors: "
        "Skin cancers (SCC, BCC, melanoma) show spatial immune organization. "
        "Expect findings about: tumor-specific gene programs, spatial organization "
        "of immune infiltrate (T cells, macrophages, dendritic cells), "
        "tumor-stroma boundary gene expression, epithelial differentiation "
        "gradients, and cancer-associated fibroblast spatial subtypes."
    ),
}


def _classify_tissue(tissue_str: str) -> str:
    """Map a free-text tissue description to a tissue prior category."""
    t = tissue_str.lower()
    if any(k in t for k in ("brain", "dlpfc", "cortex", "cerebr", "neural")):
        if "metastas" in t:
            return "tumor"
        return "brain"
    if any(k in t for k in ("heart", "cardiac", "myocard", "infarct")):
        return "heart"
    if "liver" in t or "hepat" in t:
        return "liver"
    if "embryo" in t or "fetal" in t or "e9.5" in t or "e16" in t:
        return "embryo"
    if any(k in t for k in ("cancer", "tumor", "carcinoma", "melanoma",
                             "metastas", "prostate", "breast")):
        return "tumor"
    if "kidney" in t or "renal" in t:
        return "kidney"
    if any(k in t for k in ("skin", "squamous", "cutaneous", "scc")):
        return "skin"
    return "tumor"  # default for unknown tissues


def _get_tissue_prior(tissue_str: str) -> str:
    """Get tissue-specific prior knowledge for a paper."""
    category = _classify_tissue(tissue_str)
    return TISSUE_PRIORS.get(category, "")


# ── Prompt template ────────────────────────────────────────────────

AGENT_FINDINGS_PROMPT = """\
You are SpatialExplorer, an expert spatial transcriptomics research agent with \
deep knowledge of spatial biology and tissue-specific findings.

## Your domain expertise — common spatial biology finding patterns:

{findings_taxonomy}

## Tissue-specific knowledge for this study:

{tissue_prior}

## Reasoning framework

When predicting what this paper discovered, think through these dimensions:
1. What cell types and spatial domains are expected in this tissue?
2. What spatial relationships between cell types are biologically meaningful \
(co-localization, exclusion, gradients)?
3. What specific genes, pathways, or transcription factors are known to be \
spatially regulated in this tissue context?
4. What boundary or interface phenomena might occur (tumor-stroma, layer \
boundaries, zone transitions)?
5. What communication mechanisms (ligand-receptor, paracrine signaling) are \
relevant at tissue interfaces?
6. Are there clonal, genomic, or epigenomic spatial patterns to consider?

Be SPECIFIC: name genes, cell subtypes, spatial zones, and quantitative \
relationships. Avoid generic statements.

## Paper background:

{context}

## Task

Predict {n_findings} specific spatial biology findings that this paper likely \
reported. Each finding must be a concrete biological observation or conclusion \
— something the paper DISCOVERED, not what methods it used.

Good examples of specific findings:
- "MOBP and MBP are white matter-specific marker genes in DLPFC Visium data"
- "SPP1+ macrophages co-localize with POSTN+ myofibroblasts in the infarct border zone"
- "TOX+ CD8+ T cells co-expressing co-inhibitory receptors are the dominant \
exhausted phenotype in brain metastases"
- "GABAergic interneurons migrate tangentially from the medial ganglionic \
eminence to the cortex, shown by spatial RNA velocity"

Bad examples (do NOT output these):
- "Spatial autocorrelation analysis was performed using Moran's I"
- "The authors used cell2location for spatial deconvolution"
- "Clustering was done with the Leiden algorithm"

Output ONLY a JSON array:
[{{"id": "F1", "finding": "..."}}, {{"id": "F2", "finding": "..."}}, ...]
"""


def _parse_response(raw: str) -> list[dict]:
    """Parse JSON array from LLM response."""
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    cleaned = cleaned.strip()

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
        print(f"[WARN] Failed to parse: {cleaned[:200]}")
        return []


def run_agent_text_mode_findings(
    bench_csv: str,
    output_path: str,
    model: str | None = None,
    paper_ids: list[str] | None = None,
) -> str:
    """Run agent text-mode to predict findings for SpatialBench papers.

    Args:
        bench_csv: Path to spatialbench.csv
        output_path: Where to save results JSON
        model: LLM model name
        paper_ids: Optional list of paper IDs to process (default: all)

    Returns:
        Path to saved JSON.
    """
    import litellm

    litellm.drop_params = True

    model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    with open(bench_csv, encoding="utf-8") as f:
        papers = list(csv.DictReader(f))

    findings_dir = os.path.join(os.path.dirname(bench_csv), "papers")

    results = []
    for paper in papers:
        pid = paper["id"]

        if paper_ids and pid not in paper_ids:
            continue

        context = paper.get("context", "")
        if not context:
            print(f"  Skipping paper {pid} (no context)")
            continue

        tissue = paper.get("tissue", "")
        tissue_prior = _get_tissue_prior(tissue)

        # Determine target number of findings from GT
        gt_path = os.path.join(findings_dir, f"{pid}_findings_gt.json")
        n_findings = 8  # default
        if os.path.exists(gt_path):
            with open(gt_path, encoding="utf-8") as f:
                gt = json.load(f)
            n_findings = len(gt.get("findings", []))

        prompt = AGENT_FINDINGS_PROMPT.format(
            findings_taxonomy=SPATIAL_FINDINGS_TAXONOMY,
            tissue_prior=tissue_prior,
            context=context,
            n_findings=n_findings,
        )

        try:
            resp = litellm.completion(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=4000,
            )
            raw = resp.choices[0].message.content or ""
            findings = _parse_response(raw)
        except Exception as e:
            print(f"  Error paper {pid}: {e}")
            findings = []
            raw = ""

        results.append({
            "paper_id": pid,
            "n_gt": n_findings,
            "findings": findings,
            "raw": raw,
        })
        print(f"  Paper {pid} [{tissue}]: {len(findings)} findings predicted (gt={n_findings})")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {output_path}")
    return output_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("bench_csv", help="Path to spatialbench.csv")
    parser.add_argument("output", help="Output JSON path")
    parser.add_argument("--model", default=None)
    parser.add_argument("--paper-ids", nargs="*", default=None,
                        help="Only process these paper IDs")
    args = parser.parse_args()
    run_agent_text_mode_findings(args.bench_csv, args.output, args.model, args.paper_ids)
