---
name: Pathway Enrichment
category: pathway_enrichment
tools: [gseapy, decoupler, gprofiler_api, enrichr_api]
---
## Overview
Perform gene set enrichment analysis and pathway activity estimation to interpret differentially expressed or spatially variable genes.

## Workflow
1. **Gene set preparation** — Collect DE genes or SVGs from previous analysis steps
2. **Over-representation analysis** — Tool: gseapy/gprofiler_api | Run ORA on gene lists (GO, KEGG, Reactome)
3. **GSEA** — Tool: gseapy | Run gene set enrichment analysis on ranked gene lists
4. **Pathway activity** — Tool: decoupler | Estimate per-spot pathway activity scores with PROGENy
5. **Spatial pathway mapping** — Tool: scanpy | Plot pathway activity scores on tissue coordinates

## Key Considerations
- Use multiple gene set databases (GO:BP, KEGG, Reactome) for comprehensive coverage
- Compare ORA (requires cutoff) with GSEA (rank-based, no cutoff) for robustness
- decoupler's pathway activity scores enable spatial mapping of pathway activity
- Report both enrichment score and FDR-corrected p-value
- **🚨 GROUND-TRUTH LEAK — FORBIDDEN.** The `groupby` argument of `sc.tl.rank_genes_groups()` (and any equivalent DE / marker / pathway-grouping call) **MUST NEVER** be set to a `ground_truth_*`, `annotation`, `manual_*`, `_gt`, `gt_*`, or `*_cell_type` column. Computing per-domain markers from the GT label and then evaluating those markers against the GT is circular — the resulting metric is invalid.

## Allowed `groupby` columns — priority order
Inspect `adata.obs.columns` and pick the FIRST that exists:
```
graphst_domains > stagate_domains > banksy_domains > novae_domains
> spagcn_domains > bayesspace_domains > best_domains
> *_leiden_fallback > spatial_leiden_auto_fallback > leiden_for_de
```
Reject any column whose name contains `ground_truth`, `annotation`, `manual`, `_gt`, `gt_`, or `cell_type`.

## If no allowed cluster column exists — run leiden FIRST (NEVER fall back to GT)
```python
import scanpy as sc

_AGENT_CLUSTER_PRIORITY = [
    'graphst_domains', 'stagate_domains', 'banksy_domains',
    'novae_domains', 'spagcn_domains', 'bayesspace_domains',
    'best_domains', 'spatial_leiden_auto_fallback', 'leiden_for_de',
]
_FORBIDDEN = ('ground_truth', 'annotation', 'manual', '_gt', 'gt_', 'cell_type')

groupby_col = None
for _c in _AGENT_CLUSTER_PRIORITY:
    if _c in adata.obs.columns:
        groupby_col = _c
        break
if groupby_col is None:
    for _c in adata.obs.columns:
        if _c.endswith('_leiden_fallback') and not any(f in _c.lower() for f in _FORBIDDEN):
            groupby_col = _c
            break

# Still nothing? Run leiden — DO NOT fall back to GT.
if groupby_col is None:
    if 'neighbors' not in adata.uns:
        sc.pp.neighbors(adata, n_neighbors=15, random_state=42)
    sc.tl.leiden(adata, resolution=0.5, key_added='leiden_for_de',
                 random_state=42, flavor='igraph', n_iterations=2, directed=False)
    groupby_col = 'leiden_for_de'

assert not any(f in groupby_col.lower() for f in _FORBIDDEN), \
    f"FORBIDDEN groupby col: {groupby_col} contains a GT-leak token"
print(f"PATHWAY_GROUPBY: {groupby_col}  (n_groups={adata.obs[groupby_col].nunique()})")

sc.tl.rank_genes_groups(adata, groupby=groupby_col, method='wilcoxon')
# ... then run gseapy / enrichr on the marker gene lists
```

## Output Files
| File | Description |
|------|-------------|
| enrichment_barplot.png | Top enriched pathways bar chart |
| gsea_plot.png | GSEA enrichment plots for top gene sets |
| pathway_spatial.png | Pathway activity scores on tissue |
| enrichment_results.csv | Full enrichment results table |
