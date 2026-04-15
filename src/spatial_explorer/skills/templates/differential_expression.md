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

## Output Files
| File | Description |
|------|-------------|
| de_dotplot.png | Dotplot of top DE genes per group |
| de_volcano.png | Volcano plot for pairwise comparison |
| de_spatial.png | Spatial maps of top DE genes |
| de_results.csv | Full DE results table |
