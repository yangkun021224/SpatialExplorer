---
name: 3D Spatial Alignment
category: 3d_alignment
tools: [stalign, staligner, paste]
---
## Overview
Align multiple spatial transcriptomics tissue sections for 3D reconstruction or cross-section comparison.

## Workflow
1. **Pairwise alignment** — Tool: stalign/paste | Align adjacent tissue sections using spatial coordinates and expression
2. **Registration** — Tool: staligner | Register sections accounting for rotation, scaling, and deformation
3. **3D reconstruction** — Stack aligned sections to create 3D tissue map
4. **Cross-section analysis** — Compare gene expression patterns across aligned sections
5. **Visualization** — Plot aligned sections and 3D views

## Key Considerations
- STalign uses LDDMM (diffeomorphic) alignment — best for non-rigid deformations
- PASTE uses optimal transport for probabilistic alignment
- STAligner focuses on batch-corrected integration across sections
- Alignment quality depends on tissue section quality and landmark features

## Output Files
| File | Description |
|------|-------------|
| aligned_sections.png | Overlay of aligned tissue sections |
| 3d_reconstruction.png | 3D visualization of stacked sections |
| alignment_metrics.csv | Alignment quality scores per pair |
