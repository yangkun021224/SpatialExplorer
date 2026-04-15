---
name: Cell Type Annotation
category: cell_type_annotation
tools: [celltypist, sctype, cellassign, scanpy]
---
## Overview
Annotate cell types from spatial transcriptomics data using reference-based or marker-based methods. Uses hierarchical annotation (broad category first, then specific subtype).

## Workflow
1. **Preprocessing** — Tool: scanpy | Normalize, log-transform, select HVGs, compute PCA/neighbors
2. **Broad annotation** — Tool: celltypist/sctype | Assign Level-1 cell type labels (e.g., T cell, Macrophage)
3. **Subtype annotation** — Tool: celltypist/cellassign | Refine to Level-2 subtypes (e.g., CD8+ T cell, Treg)
4. **Marker validation** — Tool: scanpy | Plot known markers with `sc.pl.dotplot` to verify assignments
5. **Spatial visualization** — Tool: scanpy/squidpy | Map cell types on tissue coordinates

## Key Considerations
- Use the cell_type_ontology.json as reference for expected cell types per tissue
- Cross-validate automatic annotations with known marker genes
- For spatial data, consider spatial context: cell types should be in biologically plausible locations
- Report annotation confidence scores when available

## Output Files
| File | Description |
|------|-------------|
| cell_types_spatial.png | Cell type map on tissue |
| cell_type_markers.png | Dotplot of marker genes per cell type |
| cell_type_counts.csv | Cell type composition table |
