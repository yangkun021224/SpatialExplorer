---
name: Multi-Sample Comparison
category: multi_sample_comparison
tools: [scanorama, bbknn, staligner, paste, scanpy]
---
## Overview
Compare spatial transcriptomics data across multiple samples, conditions, or timepoints while accounting for technical batch effects.

## Workflow
1. **Data loading** — Tool: scanpy | Load and preprocess multiple spatial samples
2. **Batch integration** — Tool: scanorama/bbknn | Integrate samples while preserving biological differences
3. **Joint clustering** — Tool: scanpy | Cluster integrated data to find shared and unique spatial domains
4. **Differential analysis** — Compare cell type proportions, gene expression, and spatial patterns between samples
5. **Spatial alignment** — Tool: paste/staligner | Optionally align tissue sections for direct spatial comparison

## Key Considerations
- Distinguish biological differences from technical batch effects
- Use PASTE for spatial alignment when tissue orientation varies
- For condition comparisons (e.g., disease vs. control), focus on domain composition changes
- Report both shared patterns and sample-specific features

## Output Files
| File | Description |
|------|-------------|
| comparison_umap.png | Joint UMAP colored by sample and cluster |
| composition_comparison.png | Cell type proportions per sample |
| differential_domains.png | Domain differences between conditions |
| comparison_table.csv | Statistical comparison results |
