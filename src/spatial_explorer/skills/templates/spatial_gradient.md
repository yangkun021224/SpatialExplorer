---
name: Spatial Gradient Analysis
category: spatial_gradient
tools: [squidpy, scanpy]
---
## Overview
Identify and characterize gene expression gradients that span multiple spatial domains, revealing continuous biological processes across tissue architecture.

## Workflow
1. **SVG identification** — Tool: squidpy | Identify spatially variable genes with high Moran's I
2. **Gradient detection** — Fit spatial expression trends along tissue axes or domain boundaries
3. **Gradient characterization** — Classify gradients: linear, radial, boundary-associated
4. **Multi-gene patterns** — Identify co-varying gene modules along spatial gradients
5. **Biological interpretation** — Relate gradients to tissue function (e.g., cortical layers, tumor-stroma boundary)

## Key Considerations
- Focus on genes with strong spatial autocorrelation (Moran's I > 0.3)
- Consider both smooth gradients and sharp boundaries
- In layered tissues (cortex, epidermis), gradients often follow layer organization
- Gradients at tissue boundaries may indicate signaling or differentiation axes

## Output Files
| File | Description |
|------|-------------|
| gradient_spatial.png | Gene expression gradients on tissue |
| gradient_profile.png | Expression profiles along gradient axes |
| gradient_genes.csv | Genes with significant spatial gradients |
