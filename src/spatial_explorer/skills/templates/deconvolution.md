---
name: Spatial Deconvolution
category: deconvolution
tools: [cell2location, tangram, stereoscope, spatialdwls, destde, rctd]
---
## Overview
Estimate cell type proportions within each spatial spot using reference single-cell data or marker-based approaches. Essential for Visium-resolution data where spots contain multiple cells.

## Workflow
1. **Reference preparation** — Tool: scanpy | Load and preprocess scRNA-seq reference dataset
2. **Deconvolution (primary)** — Tool: cell2location/tangram | Run deconvolution with scRNA-seq reference
3. **Deconvolution (marker-based)** — Tool: spatialdwls/stereoscope | Run marker-based deconvolution as alternative
4. **Proportion visualization** — Tool: scanpy | Plot cell type proportions spatially with `sc.pl.spatial()`
5. **Validation** — Compare deconvolution results with direct marker gene expression

## Key Considerations
- Cell2location and Tangram are the most widely validated for spatial data
- If no scRNA-seq reference is available, use marker-based approaches (SpatialDWLS)
- Validate deconvolution results by checking if estimated proportions correlate with known marker expression
- Consider spot size: Visium spots (~55um) typically contain 5-20 cells

## Output Files
| File | Description |
|------|-------------|
| deconvolution_proportions.png | Spatial maps of cell type proportions |
| deconvolution_pie.png | Pie charts per spatial domain |
| proportions_table.csv | Cell type proportion matrix (spots x types) |
