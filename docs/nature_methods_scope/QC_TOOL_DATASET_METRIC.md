# QC: Tools, Datasets, Metrics

更新时间：2026-06-02

## Current Project Coverage

Existing tools/resources in `tools.json`:

| tool | status |
|---|---|
| `scanpy` | present |
| `anndata` | present |
| `spatialdata` | present |
| `squidpy` | present |
| `sopa` | present |
| `giotto` | present |
| `scrublet` | present |
| `scdblfinder` | present |
| `soupx` | present |
| `cellbender` | present |
| `dropletutils` | present |
| `singlecelltk` | present |

Current gap: spatial-specific QC, platform metadata, and R/Bioconductor/Seurat ecosystem coverage are incomplete.

## Tools / Ecosystem To Collect / Add

| Tool/resource | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `SpatialQC` | P0 | spatial-specific QC for ST data | expression, coordinates, platform metadata | QC report and flags |
| `Seurat` spatial | P0 | mainstream spatial transcriptomics ecosystem | expression, coordinates/images | QC metrics and normalized object |
| `SpatialExperiment` | P0 | Bioconductor spatial data container | expression, spatial coordinates | validated object/QC summary |
| `Voyager` | P1 | Bioconductor spatial analysis/QC ecosystem | SpatialExperiment object | QC/spatial statistics report |
| `STUtility` | P1 | Visium-oriented R workflow | Visium expression/images | QC/report |
| `Space Ranger` metadata support | P1 | platform-native Visium QC | 10x output files | platform QC summary |
| `Xenium Ranger` metadata support | P1 | platform-native Xenium QC | Xenium output bundle | platform QC summary |
| `CosMx` platform QC support | P1 | platform-native CosMx QC | CosMx output bundle | platform QC summary |

## Papers / Resources To Track

| Source | Link | Use |
|---|---|---|
| SpatialQC, Bioinformatics 2024 | https://academic.oup.com/bioinformatics/article/40/8/btae458/7720780 | spatial-specific QC method |
| Giotto suite | https://giottosuite.com/ | R spatial workflow/QC ecosystem |
| Spatial data workflow benchmark / NeurIPS resource | https://proceedings.neurips.cc/paper_files/paper/2024/file/60a899cc31f763be0bde781a75e04458-Paper-Datasets_and_Benchmarks_Track.pdf | modern spatial data workflow context |
| Seurat spatial documentation | https://satijalab.org/seurat/articles/spatial_vignette.html | mainstream spatial workflow |
| Bioconductor SpatialExperiment | https://bioconductor.org/packages/SpatialExperiment/ | spatial data container ecosystem |

## Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| Visium with Space Ranger outputs | tissue position, image, count matrix, QC metadata | native QC route |
| Xenium/CosMx with cell/molecule metadata | segmentation/cell QC metrics | validates imaging/platform QC |
| noisy/simulated doublet/background datasets | known contamination/doublets | validates doublet/background tools |
| multi-slice datasets | slice-level QC differences | validates spatial QC summaries |

## Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| before/after cell or spot counts | audit metric | every QC step must report removals |
| mitochondrial/high-count/low-gene filtering rates | QC metric | platform dependent |
| doublet AUROC/AUPRC | GT/simulation | if known doublets/simulation exist |
| background removal effect | simulation/proxy | CellBender/SoupX-style evidence |
| spatial outlier detection | spatial QC | detect abnormal tissue regions or coordinate artifacts |
| downstream stability | pipeline metric | SDD/SVG result stability after QC |

## Agent Contract

Input features required:

- platform type
- expression matrix
- spatial coordinates when spatial QC is requested
- platform-native metadata if available

Output contract:

```json
{
  "schema_version": "qc_result.v1",
  "before": {
    "n_obs": 0,
    "n_vars": 0
  },
  "after": {
    "n_obs": 0,
    "n_vars": 0
  },
  "filters": [
    {
      "name": "string",
      "threshold": "string",
      "n_removed": 0,
      "reason": "string"
    }
  ],
  "warnings": [],
  "tool_id": "string"
}
```

Implementation priority:

```text
First standardize Scanpy/Squidpy/SOPA QC report; then add SpatialQC and Seurat/SpatialExperiment bridges.
```
