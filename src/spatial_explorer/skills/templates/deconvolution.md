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
- **CRITICAL — `dominant_cell_type` column contract**: when a downstream step needs `adata.obs['dominant_cell_type']`, it MUST be derived from per-cell-type scores or proportions, NEVER copied from a clustering column (`graphst_domains` / `banksy_domains` / etc.). Silently falling back to a clustering label produces a scientifically meaningless column whose ARI mirrors the clustering and inflates the report.
- **Acceptable fallback chain for `dominant_cell_type`** (top to bottom): (1) cell2location/tangram with a scRNA-seq reference; (2) marker-based scoring via `sc.tl.score_genes()` over curated cell-type marker lists (PanglaoDB / CellMarker) — then `obs['dominant_cell_type'] = scores.idxmax(axis=1)`; (3) FAIL with `raise RuntimeError("Cannot assign dominant_cell_type: no reference and no marker scores.")`. Do NOT substitute clustering labels.
- **Reference hint for DLPFC**: brain cortical layer markers (Layer 1–6 + WM) are well-documented — use them for score_genes() when no scRNA-seq reference is provided. Example gene sets: Layer 2/3 = CUX2, CALB1; Layer 4 = RORB; Layer 5 = BCL11B, FEZF2; Layer 6 = TBR1, FOXP2; WM = MBP, PLP1.

## Output Files
| File | Description |
|------|-------------|
| deconvolution_proportions.png | Spatial maps of cell type proportions |
| deconvolution_pie.png | Pie charts per spatial domain |
| proportions_table.csv | Cell type proportion matrix (spots x types) |
