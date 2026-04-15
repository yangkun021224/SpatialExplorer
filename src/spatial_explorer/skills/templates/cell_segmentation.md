---
name: Cell Segmentation
category: cell_segmentation
tools: [instanseg, baysor, squidpy]
---
## Overview
Segment individual cells from spatial transcriptomics imaging data (H&E, DAPI, or multiplex) to enable single-cell resolution analysis.

## Workflow
1. **Image preprocessing** — Prepare histology image (contrast, normalization)
2. **Segmentation** — Tool: instanseg/baysor | Segment cells from image or transcript coordinates
3. **Quality filtering** — Filter segmented cells by size, gene count, morphology
4. **Feature extraction** — Tool: squidpy | Extract per-cell morphological features
5. **Integration** — Assign gene expression to segmented cells and create single-cell AnnData

## Key Considerations
- InstanSeg works with H&E and fluorescence images
- Baysor segments based on transcript spatial coordinates (no image needed)
- Cell segmentation quality directly impacts all downstream analyses
- Validate segmentation visually on representative tissue regions

## Output Files
| File | Description |
|------|-------------|
| segmentation_overlay.png | Cell boundaries overlaid on tissue image |
| segmentation_stats.png | Cell size and gene count distributions |
| segmented_cells.h5ad | Single-cell resolution AnnData |
