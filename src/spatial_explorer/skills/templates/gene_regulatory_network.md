---
name: Gene Regulatory Network
category: gene_regulatory_network
tools: [pyscenic, scoexp, decoupler]
---
## Overview
Infer gene regulatory networks and transcription factor activities from spatial gene expression data.

## Workflow
1. **TF activity estimation** — Tool: decoupler | Estimate TF activities using DoRothEA regulons with `dc.run_mlm()`
2. **GRN inference** — Tool: pyscenic | Run SCENIC pipeline (GRNBoost2 + cisTarget + AUCell)
3. **Spatial TF patterns** — Tool: scanpy | Visualize TF activity scores on tissue coordinates
4. **Regulon analysis** — Identify domain-specific regulons and their target genes
5. **Network visualization** — Plot key regulatory circuits

## Key Considerations
- SCENIC is computationally intensive; consider subsetting to highly variable genes
- decoupler with DoRothEA is faster for TF activity estimation
- Verify that identified regulons are active in expected cell types/regions
- SCoExp identifies spatially co-expressed gene modules

## Output Files
| File | Description |
|------|-------------|
| tf_activity_spatial.png | TF activity scores on tissue |
| regulon_heatmap.png | Top regulons per spatial domain |
| grn_table.csv | TF-target gene pairs with scores |
