---
name: Tissue Microenvironment
category: tissue_microenvironment
tools: [squidpy, spacia, cellnest, scanpy]
---
## Overview
Characterize the tissue microenvironment by analyzing spatial relationships between cell types, signaling patterns, and extracellular matrix composition.

## Workflow
1. **Spatial neighborhoods** — Tool: squidpy | Define spatial neighborhoods and compute neighborhood composition
2. **Microenvironment scoring** — Score spots by microenvironment features (immune infiltration, hypoxia, ECM)
3. **Cell-cell proximity** — Tool: squidpy/spacia | Analyze spatial proximity between specific cell type pairs
4. **TME subtypes** — Tool: cellnest | Identify distinct microenvironment subtypes
5. **Functional interpretation** — Relate microenvironment features to biological outcomes

## Key Considerations
- For tumor samples, characterize the tumor microenvironment (TME) immune landscape
- Consider multiple spatial scales: immediate neighbors vs. broader microenvironment
- Spacia infers cell-cell interactions considering spatial distance
- CellNEST uses graph neural networks for microenvironment characterization

## Output Files
| File | Description |
|------|-------------|
| tme_spatial.png | Microenvironment classification on tissue |
| immune_infiltration.png | Immune cell spatial distribution |
| tme_features.png | Microenvironment feature scores |
| tme_composition.csv | Microenvironment composition table |
