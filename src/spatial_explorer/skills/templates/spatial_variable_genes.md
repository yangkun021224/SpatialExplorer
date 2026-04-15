---
name: Spatially Variable Genes
category: spatial_variable_genes
tools: [squidpy, somde, scanpy]
---
## Overview
Identify genes with significant spatial expression patterns using spatial autocorrelation and spatial variability tests.

## Workflow
1. **Spatial autocorrelation** — Tool: squidpy | Run `sq.gr.spatial_autocorr(mode='moran')` for Moran's I
2. **SVG detection** — Tool: somde/squidpy | Run SOMDE or Geary's C for alternative SVG detection
3. **Pattern classification** — Classify SVGs into pattern types: hotspot, gradient, periodic
4. **Visualization** — Tool: scanpy | Plot top SVGs on tissue with `sc.pl.spatial()`
5. **Functional annotation** — Annotate top SVGs with GO/pathway enrichment

## Key Considerations
- Moran's I > 0.3 typically indicates meaningful spatial autocorrelation
- Compare SVG lists across methods for robust identification
- Consider both positive (clustered) and negative (dispersed) spatial autocorrelation
- SVGs often correspond to tissue architecture and domain boundaries

## Output Files
| File | Description |
|------|-------------|
| svg_moran.png | Top spatially variable genes on tissue |
| svg_heatmap.png | Heatmap of SVG expression across domains |
| svg_table.csv | SVG list with Moran's I statistics |
