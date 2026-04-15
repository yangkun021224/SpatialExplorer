---
name: Niche Analysis
category: niche_analysis
tools: [squidpy, banksy, novae, cellnest]
---
## Overview
Identify and characterize tissue microenvironments (niches) based on local cell type composition and spatial organization.

## Workflow
1. **Neighborhood enrichment** — Tool: squidpy | Run `sq.gr.nhood_enrichment()` to identify cell type co-localization
2. **Co-occurrence analysis** — Tool: squidpy | Compute `sq.gr.co_occurrence()` for distance-dependent co-localization
3. **Niche identification** — Tool: banksy/novae | Identify niches considering both expression and spatial context
4. **Niche characterization** — Determine dominant cell types and gene signatures per niche
5. **Spatial mapping** — Tool: scanpy | Visualize niches on tissue coordinates

## Key Considerations
- Niches are defined by local cell type composition, not just gene expression
- BANKSY augments expression with spatial neighbor information for niche-aware clustering
- Novae uses graph neural networks for tissue niche identification
- Compare niches across tissue regions to identify conserved microenvironments

## Output Files
| File | Description |
|------|-------------|
| niche_map.png | Spatial niche assignments on tissue |
| nhood_enrichment.png | Neighborhood enrichment heatmap |
| co_occurrence.png | Cell type co-occurrence plots |
| niche_composition.csv | Cell type proportions per niche |
