---
name: Spatial Domain Detection
category: spatial_domain_detection
tools: [squidpy, banksy, stagate, bayesspace, spagcn, graphst, stlearn, mender, prost]
---
## Overview
Identify spatial domains (tissue regions with coherent gene expression) using graph-based or Bayesian spatial clustering methods. This is typically the first analytical step.

## Workflow
1. **Spatial graph construction** — Tool: squidpy | Build spatial neighbor graph with `sq.gr.spatial_neighbors()`
2. **Domain detection (primary)** — Tool: banksy/bayesspace/stagate | Run spatial-aware clustering
3. **Domain detection (secondary)** — Tool: spagcn/graphst/leiden | Run alternative method for comparison
4. **Visualization** — Tool: squidpy/scanpy | Plot domains on tissue coordinates with `sc.pl.spatial()`
5. **Validation** — Tool: squidpy | Compute Moran's I (`sq.gr.spatial_autocorr`) for spatial coherence of domain labels

## Key Considerations
- Compare at least 2 methods for robustness (e.g., BayesSpace + Leiden)
- Validate detected domains against H&E morphology if image is available
- Use `resolution` parameter sweeps to find biologically meaningful number of domains
- Check spatial continuity: domains should form contiguous regions, not scattered spots

## Output Files
| File | Description |
|------|-------------|
| spatial_domains.png | Domain map overlaid on tissue coordinates |
| domain_comparison.png | Side-by-side comparison of 2+ methods |
| domain_markers.csv | Top marker genes per domain from `sc.tl.rank_genes_groups` |

## Output Requirement
The analysis code MUST add a NEW categorical column to adata.obs containing the
detected spatial domains.  Suggested column names: `spagcn_domains`,
`stagate_clusters`, `banksy_labels`, `leiden_spatial`, `bayesspace_domains`.

**Do NOT overwrite or reuse `cluster` or `leiden`** — those are pre-existing
annotations.  The new column will be compared against ground-truth labels using
ARI/NMI, so it must reflect the actual output of a spatial clustering algorithm.

Example (Leiden on spatial graph):
```python
import squidpy as sq
sq.gr.spatial_neighbors(adata, coord_type="generic", n_neighs=6)
import scanpy as sc
sc.tl.leiden(adata, adjacency=adata.obsp["spatial_connectivities"],
             key_added="leiden_spatial", resolution=0.5)
```

