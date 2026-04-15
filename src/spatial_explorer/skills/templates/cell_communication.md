---
name: Cell-Cell Communication
category: cell_communication
tools: [squidpy, cellchat, commot, liana, spacia, fastccc]
---
## Overview
Identify ligand-receptor interactions and cell-cell communication patterns in spatial context, leveraging spatial proximity information.

## Workflow
1. **Spatial neighborhood** — Tool: squidpy | Build spatial graph and compute neighborhood enrichment
2. **L-R analysis (spatial)** — Tool: squidpy/commot | Run `sq.gr.ligrec()` or COMMOT for spatially-aware L-R inference
3. **L-R analysis (expression)** — Tool: cellchat/liana | Run expression-based L-R analysis for comparison
4. **Visualization** — Tool: squidpy/cellchat | Plot significant interactions, chord diagrams, spatial maps
5. **Pathway aggregation** — Tool: cellchat | Aggregate L-R pairs into signaling pathways

## Key Considerations
- Spatial methods (COMMOT, squidpy ligrec) are preferred over expression-only methods for spatial data
- Filter by spatial adjacency: only consider L-R pairs between cell types that are spatial neighbors
- Report both number of interactions and their strength/specificity
- Cross-validate top interactions with known biology (e.g., immune cell signaling in tumor microenvironment)

## Output Files
| File | Description |
|------|-------------|
| lr_interactions.png | Significant L-R pairs heatmap |
| communication_network.png | Cell-cell communication network diagram |
| lr_spatial_map.png | Spatial map of top interactions |
| interactions_table.csv | Full interaction results table |
