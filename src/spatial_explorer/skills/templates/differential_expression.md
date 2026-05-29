---
name: Differential Expression
category: differential_expression
tools: [scanpy, decoupler]
---
## Overview
Identify differentially expressed genes between spatial domains, cell types, or conditions using statistical tests appropriate for spatial data.

## Workflow
1. **Group definition** — Define comparison groups (domains, cell types, regions)
2. **DE analysis** — Tool: scanpy | Run `sc.tl.rank_genes_groups()` with Wilcoxon or t-test
3. **Activity estimation** — Tool: decoupler | Estimate pathway/TF activities per spot using `dc.run_mlm()`
4. **Visualization** — Tool: scanpy | Dotplot, volcano plot, spatial maps of top DE genes
5. **Interpretation** — Cross-reference DE genes with known biology and cell type markers

## Key Considerations
- Use Wilcoxon rank-sum test for spatial data (robust to non-normality)
- Apply multiple testing correction (Benjamini-Hochberg)
- For spatial DE, consider spatial autocorrelation-aware tests
- Report both fold change and adjusted p-value
- **🚨 GROUND-TRUTH LEAK — FORBIDDEN.** The `groupby` argument of `sc.tl.rank_genes_groups()` (and any equivalent DE call) **MUST NEVER** be set to a `ground_truth_*`, `annotation`, `manual_*`, `_gt`, `gt_*`, or `*_cell_type` column. Computing per-domain markers from the GT label and then evaluating them is circular and invalidates the metric.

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
import scanpy as sc, squidpy as sq

# Pick the first allowed cluster column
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
# Also accept any *_leiden_fallback column
if groupby_col is None:
    for _c in adata.obs.columns:
        if _c.endswith('_leiden_fallback') and not any(f in _c.lower() for f in _FORBIDDEN):
            groupby_col = _c
            break

# If still nothing, RUN leiden ourselves — DO NOT use GT
if groupby_col is None:
    if 'neighbors' not in adata.uns:
        sc.pp.neighbors(adata, n_neighbors=15, random_state=42)
    sc.tl.leiden(adata, resolution=0.5, key_added='leiden_for_de',
                 random_state=42, flavor='igraph', n_iterations=2, directed=False)
    groupby_col = 'leiden_for_de'

assert not any(f in groupby_col.lower() for f in _FORBIDDEN), \
    f"FORBIDDEN groupby col: {groupby_col} contains a GT-leak token"
print(f"DE_GROUPBY: {groupby_col}  (n_groups={adata.obs[groupby_col].nunique()})")

sc.tl.rank_genes_groups(adata, groupby=groupby_col, method='wilcoxon')
```

## Output Files
| File | Description |
|------|-------------|
| de_dotplot.png | Dotplot of top DE genes per group |
| de_volcano.png | Volcano plot for pairwise comparison |
| de_spatial.png | Spatial maps of top DE genes |
| de_results.csv | Full DE results table |
