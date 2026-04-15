---
name: Gene Imputation
category: gene_imputation
tools: [tangram, stplus, spage, gimvi]
---
## Overview
Impute unobserved gene expression in spatial data using paired scRNA-seq reference. Useful when spatial platforms have limited gene panels.

## Workflow
1. **Reference alignment** — Tool: tangram/gimvi | Align spatial data with scRNA-seq reference
2. **Imputation** — Tool: tangram/stplus/spage | Predict missing gene expression in spatial spots
3. **Quality check** — Compare imputed vs. measured expression for genes present in both datasets
4. **Spatial visualization** — Tool: scanpy | Plot imputed genes on tissue coordinates
5. **Downstream use** — Use imputed expression for cell communication or pathway analysis

## Key Considerations
- Tangram provides both deconvolution and imputation in one framework
- stPlus uses auto-encoder approach (no reference needed for some modes)
- Always validate imputation accuracy on held-out genes before trusting results
- Imputed genes should show biologically plausible spatial patterns

## Output Files
| File | Description |
|------|-------------|
| imputed_genes_spatial.png | Spatial maps of key imputed genes |
| imputation_accuracy.png | Correlation of imputed vs. measured for validation genes |
| imputed_expression.h5ad | AnnData with imputed gene expression |
