---
name: Pathway Enrichment
category: pathway_enrichment
tools: [gseapy, decoupler, gprofiler_api, enrichr_api]
---
## Overview
Perform gene set enrichment analysis and pathway activity estimation to interpret differentially expressed or spatially variable genes.

## Workflow
1. **Gene set preparation** — Collect DE genes or SVGs from previous analysis steps
2. **Over-representation analysis** — Tool: gseapy/gprofiler_api | Run ORA on gene lists (GO, KEGG, Reactome)
3. **GSEA** — Tool: gseapy | Run gene set enrichment analysis on ranked gene lists
4. **Pathway activity** — Tool: decoupler | Estimate per-spot pathway activity scores with PROGENy
5. **Spatial pathway mapping** — Tool: scanpy | Plot pathway activity scores on tissue coordinates

## Key Considerations
- Use multiple gene set databases (GO:BP, KEGG, Reactome) for comprehensive coverage
- Compare ORA (requires cutoff) with GSEA (rank-based, no cutoff) for robustness
- decoupler's pathway activity scores enable spatial mapping of pathway activity
- Report both enrichment score and FDR-corrected p-value

## Output Files
| File | Description |
|------|-------------|
| enrichment_barplot.png | Top enriched pathways bar chart |
| gsea_plot.png | GSEA enrichment plots for top gene sets |
| pathway_spatial.png | Pathway activity scores on tissue |
| enrichment_results.csv | Full enrichment results table |
