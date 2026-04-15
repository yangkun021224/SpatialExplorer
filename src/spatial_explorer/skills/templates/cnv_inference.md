---
name: CNV Inference
category: cnv_inference
tools: [infercnvpy, scanpy]
---
## Overview
Infer copy number variations from spatial gene expression data to identify tumor subclones and chromosomal aberrations.

## Workflow
1. **Reference definition** — Identify normal (non-tumor) cells as reference for CNV baseline
2. **CNV inference** — Tool: infercnvpy | Run `cnv.tl.infercnv()` using normal cells as reference
3. **CNV scoring** — Tool: infercnvpy | Score CNV burden per spot with `cnv.tl.cnv_score()`
4. **Clone identification** — Tool: infercnvpy/scanpy | Cluster spots by CNV profile to identify subclones
5. **Spatial mapping** — Tool: scanpy | Map CNV clones and scores on tissue coordinates

## Key Considerations
- Requires identification of normal reference cells (e.g., immune cells, stromal cells)
- Best suited for cancer samples with expected large-scale CNV events
- inferCNVpy is the Python implementation of inferCNV (originally R-based)
- Validate CNV calls against known chromosomal alterations for the cancer type

## Output Files
| File | Description |
|------|-------------|
| cnv_heatmap.png | CNV profile heatmap (spots x chromosomes) |
| cnv_spatial.png | CNV score mapped on tissue |
| cnv_clones.png | Subclone spatial distribution |
| cnv_scores.csv | CNV scores per spot |
