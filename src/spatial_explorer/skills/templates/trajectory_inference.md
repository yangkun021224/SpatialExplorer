---
name: Trajectory Inference
category: trajectory_inference
tools: [scvelo, cellrank, slingshot, monocle3]
---
## Overview
Infer developmental trajectories and RNA velocity in spatial context. Useful for understanding differentiation paths and dynamic processes in tissue.

## Workflow
1. **Velocity estimation** — Tool: scvelo | Compute RNA velocity from spliced/unspliced counts
2. **Velocity embedding** — Tool: scvelo | Project velocities onto UMAP or spatial coordinates
3. **Trajectory construction** — Tool: cellrank/slingshot | Build lineage trajectories using velocity + spatial information
4. **Pseudotime** — Tool: cellrank/monocle3 | Compute pseudotime ordering along trajectories
5. **Spatial velocity map** — Tool: scvelo/scanpy | Overlay velocity arrows on tissue coordinates

## Key Considerations
- RNA velocity requires spliced/unspliced count layers (check `adata.layers`)
- CellRank combines velocity with spatial graph for more robust trajectories
- Slingshot works well for tree-like topologies without velocity data
- In spatial context, verify trajectories follow biologically meaningful spatial paths

## Output Files
| File | Description |
|------|-------------|
| velocity_umap.png | Velocity stream plot on UMAP |
| velocity_spatial.png | Velocity arrows on tissue coordinates |
| pseudotime_spatial.png | Pseudotime coloring on tissue |
| trajectory_genes.csv | Top driver genes along trajectories |
