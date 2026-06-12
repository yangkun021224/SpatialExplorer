# Missing Tools and Priorities

更新时间：2026-06-02

## Priority Summary

| Priority | Function | Tools to evaluate/add |
|---|---|---|
| P0 | SVG | `SPARK-X`, `nnSVG`, `MERINGUE`, `scGCO`, `Trendsceek`, `BOOST-GP` |
| P0 | deconvolution | `SPOTlight`, `Stereoscope`, `DestVI`, `SpatialDWLS`, `STRIDE`, `novoSpaRc`, `SpaOTsc` |
| P0 | cell communication | `SpaTalk`, `SpaCCI`, `SCOTIA`, `NicheDE`, `NATMI`, `ICELLNET`, `stMLnet` |
| P1 | pathway enrichment | `fgsea`, `GSVA`, `ssGSEA`, `MSigDB/GSEA`, `Enrichr`, `WebGestalt`, `PROGENy`, `DoRothEA` |
| P1 | QC | `SpatialQC`, `Seurat`, `SpatialExperiment`, `Voyager`, `STUtility`, platform QC metadata support |

## Addition Rule

A missing tool should be added to `tools.json` only after the following fields are clear:

- function category
- install route
- required inputs
- blocked inputs
- output contract
- expected metric/evidence
- primary paper or benchmark citation
- whether it is executable now or review-only

## Do Not Add Blindly

- Do not add every method from every review if there is no maintained code.
- Do not add tools that only solve a niche subproblem unless they support one of the five collection targets.
- Do not promote a tool to auto-executable until hard filters and output contract are testable.
