---
name: Morphology Analysis
category: morphology_analysis
tools: [tissue_aware_vlm, instanseg, squidpy]
---
## Overview
Analyze tissue morphology from H&E histology images using VLM (Vision-Language Models) and cell segmentation to guide spatial analysis.

## Workflow
1. **VLM tissue analysis** — Tool: tissue_aware_vlm | Analyze H&E image for tissue regions, cell types, pathological features
2. **Cell segmentation** — Tool: instanseg | Segment individual cells from H&E image
3. **Morphological features** — Tool: squidpy | Extract morphological features with `sq.im.calculate_image_features()`
4. **Region mapping** — Map VLM-identified regions to spatial transcriptomics coordinates
5. **Hypothesis generation** — Generate analysis hypotheses based on morphological observations

## Key Considerations
- VLM analysis provides expert-level tissue interpretation without manual annotation
- Cell segmentation enables subcellular resolution analysis
- Morphological features can be used as additional clustering features
- Always cross-validate VLM observations with gene expression data

## Output Files
| File | Description |
|------|-------------|
| morphology_regions.png | Annotated tissue regions from VLM |
| cell_segmentation.png | Cell segmentation overlay |
| hypothesis_seeds.json | Generated analysis hypotheses |
