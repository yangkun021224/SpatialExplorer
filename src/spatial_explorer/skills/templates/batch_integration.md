---
name: Batch Integration
category: batch_integration
tools: [scanorama, bbknn, harmonypy, scvi, scanpy]
---
## Overview
Integrate multiple spatial transcriptomics samples or batches while preserving biological variation and spatial information.

## Workflow
1. **Concatenation** — Tool: scanpy | Merge multiple AnnData objects with batch labels
2. **Integration (graph)** — Tool: bbknn/scanorama | Correct batch effects in neighbor graph or embedding
3. **Integration (latent)** — Tool: scvi/harmonypy | Learn batch-corrected latent representation
4. **Evaluation** — Tool: scanpy | Compare UMAP before/after integration, check mixing metrics
5. **Joint analysis** — Proceed with clustering/DE on integrated data

## Key Considerations
- BBKNN and Scanorama modify the neighbor graph, preserving raw expression
- scVI learns a probabilistic latent space (best for large datasets)
- Harmony is fast and works well for moderate batch effects
- Verify integration didn't remove biological signal (e.g., tissue-specific cell types should remain distinct)

## Output Files
| File | Description |
|------|-------------|
| integration_umap.png | UMAP before and after integration |
| batch_mixing.png | Batch mixing metrics visualization |
| integrated.h5ad | Integrated AnnData object |
