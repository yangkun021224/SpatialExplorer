# Core Function Scope Matrix

更新时间：2026-06-02

## Main Claim

| Function | Paper role | Current status | Required next evidence |
|---|---|---|---|
| QC | core claim | taxonomy exists, runtime loop not validated | QC tool coverage, spatial QC datasets/simulations, before/after metrics |
| SDD | core claim | validated on four representative datasets | maintain and expand evidence; no immediate collection priority |
| SVG | core claim | tool coverage thin, no runtime loop | missing tools, benchmark datasets, ranking metrics |
| Pathway enrichment | core claim | basic tools/APIs exist, no spatial report loop | gene set resources, marker/SVG inputs, enrichment metrics |
| Deconvolution | core claim | partial tool coverage, no runtime loop | missing benchmark tools, ST+scRNA datasets, proportion metrics |
| Cell communication | core claim | good base coverage, missing newest benchmark tools | CCI benchmark tools/datasets, LR recovery/neighborhood metrics |

## Extension Demos

These should be represented in taxonomy and maybe one or two demos, but should not block the main six-function claim.

| Function | Recommended paper role | Reason |
|---|---|---|
| cell type annotation | extension demo | often depends on reference quality and label ontology |
| segmentation | extension demo | requires image/molecule/cell boundary inputs |
| image/WSI | extension demo | modern and important, but separate image-coordinate contract is needed |
| batch alignment | extension demo | requires multi-slice or multi-sample datasets |

## Future / Assumption-Gated Modules

| Function | Recommended paper role | Risk |
|---|---|---|
| trajectory | supported under assumptions | spatial location alone does not prove temporal/lineage trajectory |
| CNV | supported under assumptions | requires tumor context, normal reference, genomic signal assumptions |
| GRN/regulatory network | supporting evidence | often requires motif/prior network resources and careful interpretation |

## Minimum Nature Methods Evidence Bar

For each main function except SDD:

- at least 6-10 credible tools reviewed
- at least 2-4 representative datasets or benchmark scenarios
- at least 2 evaluation metrics or evidence types
- one small real execution smoke
- one output contract test
- one result arbitration rule
