# SpatialExplorer Nature Methods Core-5 Collection Master

更新时间：2026-06-02

## Purpose For Web GPT / External Research Assistant

This single document is designed to be uploaded to a web-based GPT or research assistant. The task is to help collect, verify, and organize tools, papers, benchmark datasets, metrics, and implementation notes for the five remaining core SpatialExplorer functions beyond SDD.

Please do not treat this as a request to run code. The immediate goal is evidence collection and curation.

## Project Goal

SpatialExplorer aims to become a screening and acceleration agent for spatial transcriptomics:

```text
Input a new spatial transcriptomics dataset
  -> profile data format, platform, coordinates, labels, image/reference availability
  -> choose suitable tools per function
  -> execute feasible analyses
  -> validate output contracts
  -> arbitrate primary / secondary / rejected results
  -> produce screening-grade recommendations and prediction reports
```

The six core functions are:

1. QC
2. SDD spatial domain detection
3. SVG spatially variable genes
4. pathway enrichment
5. deconvolution
6. cell communication

Current status: SDD already has the validated prototype loop. The collection target is the remaining five functions:

```text
SVG
deconvolution
cell communication
pathway enrichment
QC
```

## What To Collect

For every tool, paper, dataset, or metric, collect these fields:

```text
function:
tool_or_resource:
paper_title:
paper_url:
code_url:
dataset_url:
benchmark_url:
input_requirements:
output_contract:
metrics:
platforms:
install_notes:
license_or_access_notes:
why_it_matters:
status: raw | verified | rejected
```

## Current Scope Matrix

| Function | Paper role | Current status | Required next evidence |
|---|---|---|---|
| QC | core claim | taxonomy exists, runtime loop not validated | QC tool coverage, spatial QC datasets/simulations, before/after metrics |
| SDD | core claim | validated on four representative datasets | maintain and expand evidence; no immediate collection priority |
| SVG | core claim | tool coverage thin, no runtime loop | missing tools, benchmark datasets, ranking metrics |
| Pathway enrichment | core claim | basic tools/APIs exist, no spatial report loop | gene set resources, marker/SVG inputs, enrichment metrics |
| Deconvolution | core claim | partial tool coverage, no runtime loop | missing benchmark tools, ST+scRNA datasets, proportion metrics |
| Cell communication | core claim | good base coverage, missing newest benchmark tools | CCI benchmark tools/datasets, LR recovery/neighborhood metrics |

## Extension Boundary

These are useful extensions but should not block the core five-function collection:

| Function | Role | Reason |
|---|---|---|
| cell type annotation | extension demo | depends on reference quality and label ontology |
| segmentation | extension demo | requires image/molecule/cell boundary inputs |
| image/WSI | extension demo | needs image-coordinate contracts |
| batch alignment | extension demo | requires multi-slice or multi-sample datasets |
| trajectory | assumption-gated | spatial location alone does not prove lineage/time |
| CNV | assumption-gated | requires tumor context and genomic signal assumptions |

## Missing Tools Priority Summary

| Priority | Function | Tools to evaluate/add |
|---|---|---|
| P0 | SVG | `SPARK-X`, `nnSVG`, `MERINGUE`, `scGCO`, `Trendsceek`, `BOOST-GP` |
| P0 | deconvolution | `SPOTlight`, `Stereoscope`, `DestVI`, `SpatialDWLS`, `STRIDE`, `novoSpaRc`, `SpaOTsc` |
| P0 | cell communication | `SpaTalk`, `SpaCCI`, `SCOTIA`, `NicheDE`, `NATMI`, `ICELLNET`, `stMLnet` |
| P1 | pathway enrichment | `fgsea`, `GSVA`, `ssGSEA`, `MSigDB/GSEA`, `Enrichr`, `WebGestalt`, `PROGENy`, `DoRothEA` |
| P1 | QC | `SpatialQC`, `Seurat`, `SpatialExperiment`, `Voyager`, `STUtility`, platform QC metadata support |

---

## 1. SVG Spatially Variable Genes

### Current Project Coverage

Existing tools:

| tool | status |
|---|---|
| `spatialde` | present |
| `spark` | present |
| `somde` | present |
| `sepal` | present |
| `hotspotsc` | present |
| `squidpy` | supporting spatial statistics |

Current gap: coverage is too small for a Nature Methods-level core SVG claim.

### Tools To Collect / Add

| Tool | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `SPARK-X` | P0 | scalable SVG method common in benchmarks | expression matrix, spatial coordinates | ranked gene table with statistic, p-value/FDR |
| `nnSVG` | P0 | modern SVG benchmark method | expression matrix, spatial coordinates | ranked SVG table |
| `MERINGUE` | P0 | spatial autocorrelation/SVG method | expression matrix, spatial graph/coordinates | ranked gene table |
| `scGCO` | P0 | graph-cut spatial gene detection | expression matrix, spatial graph | ranked gene table and spatial patterns |
| `Trendsceek` | P0 | classic spatial trend method | expression matrix, coordinates | ranked gene table |
| `BOOST-GP` | P1 | Gaussian-process SVG method | expression matrix, coordinates | ranked gene table |
| `SMASH` | P1 | spatial marker/SVG method noted in reviews | expression matrix, coordinates | ranked marker/SVG table |
| `GLISS` | P1 | interpretable spatial gene module/signature method | expression, coordinates | gene/signature scores |
| `STANCE` | P1 | newer SVG/spatial pattern method | expression, coordinates | ranked gene table |

### Papers / Benchmarks To Track

| Source | Link | Use |
|---|---|---|
| Genome Biology 2025 SVG benchmark | https://genomebiology.biomedcentral.com/articles/10.1186/s13059-025-03731-2 | benchmark tools, 96 datasets, metrics |
| Nature Communications 2025 SVG method classification | https://www.nature.com/articles/s41467-025-56080-w | broad method taxonomy and missing methods |
| Nature Communications 2025 SVG/benchmark related article | https://www.nature.com/articles/s41467-025-57117-w | additional SVG method/evaluation context |

### Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| Visium tissue with known marker regions | domain/layer markers, coordinates | DLPFC is useful but not enough alone |
| Slide-seq / high-resolution ST | coordinates, high spatial resolution | good for spatial pattern recovery |
| MERFISH/STARmap targeted panels | known spatial marker genes | useful if gene panel has known biology |
| simulation / spike-in SVG benchmark | known true SVG/non-SVG labels | best for AUROC/AUPRC |

### Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| AUROC / AUPRC | GT/simulation | requires known SVG labels |
| top-k marker overlap | biological evidence | compare top SVGs to known regional markers |
| rank correlation | benchmark comparison | compare against paper/tool ranking |
| Moran's I / Geary's C consistency | non-GT evidence | supporting metric, not final proof |
| FDR calibration | statistical evidence | check p-value behavior when benchmark supports it |

### Agent Output Contract

```json
{
  "schema_version": "svg_result.v1",
  "ranked_genes": [
    {
      "gene": "string",
      "tool_id": "string",
      "score": 0.0,
      "p_value": 0.0,
      "fdr": 0.0,
      "evidence": ["spatial_autocorrelation", "regional_marker_overlap"]
    }
  ]
}
```

---

## 2. Deconvolution

### Current Project Coverage

Existing tools:

| tool | status |
|---|---|
| `card` | present |
| `cell2location` | present |
| `cytospace` | present |
| `rctd` | present |
| `spacedeconv` | present |
| `stdeconvolve` | present |
| `tangram` | present |

Current gap: key benchmark tools and reference-free/reference-dependent baselines are missing.

### Tools To Collect / Add

| Tool | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `SPOTlight` | P0 | common deconvolution benchmark method | ST expression, scRNA reference, cell type labels | spot x cell-type proportion matrix |
| `Stereoscope` | P0 | common probabilistic benchmark method | ST expression, scRNA reference | proportion matrix |
| `DestVI` | P0 | scvi-tools deconvolution model | ST expression, scRNA reference | abundance/proportion estimates |
| `SpatialDWLS` | P0 | Giotto ecosystem deconvolution | ST expression, marker/signature matrix | proportion matrix |
| `STRIDE` | P0 | benchmarked deconvolution method | ST expression, scRNA reference | proportion matrix |
| `novoSpaRc` | P1 | spatial reconstruction / mapping | expression, reference, spatial constraints | mapped cell distribution |
| `SpaOTsc` | P1 | optimal transport mapping | scRNA, spatial expression | mapped cell distribution |
| `DSTG` | P1 | graph/deep method in benchmarks | ST/scRNA inputs | proportion matrix |
| `MuSiC` | P1 | classic bulk/scRNA deconvolution baseline | ST expression, scRNA reference | proportion matrix |

### Papers / Benchmarks To Track

| Source | Link | Use |
|---|---|---|
| Deconvolution benchmark article | https://pmc.ncbi.nlm.nih.gov/articles/PMC10027878/ | benchmark tools and metrics |
| Spotless benchmark repository | https://github.com/saeyslab/spotless-benchmark | data/code benchmark resource |
| Nature Reviews Genetics 2025 deconvolution review | https://www.nature.com/articles/s41576-025-00845-y | current review and method landscape |

### Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| Visium + matched scRNA reference | scRNA cell type labels, ST spots | main deconvolution setting |
| synthetic mixtures | known proportions | best for RMSE/correlation |
| spatial proteomics / imaging-derived cell type map | external cell composition evidence | useful for biological validation |
| spot-level ST with histology/cell-type annotation | weak GT/proxy | useful if no true proportions |

### Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| RMSE / MAE | GT/simulation | requires known proportions |
| Pearson / Spearman correlation | GT/simulation | per cell type and global |
| Jensen-Shannon / KL divergence | GT/simulation | distribution comparison |
| cell-type spatial pattern recovery | biological evidence | compare known tissue localization |
| marker consistency | non-GT evidence | inferred abundance should match marker expression |

### Agent Output Contract

```json
{
  "schema_version": "deconvolution_result.v1",
  "proportions": {
    "format": "obs_by_cell_type_matrix",
    "rows": "spots_or_cells",
    "columns": "cell_types"
  },
  "tool_id": "string",
  "reference_source": "string",
  "normalization": "string",
  "warnings": []
}
```

---

## 3. Cell Communication

### Current Project Coverage

Existing tools:

| tool | status |
|---|---|
| `cellchat` | present |
| `cellphonedb` | present |
| `commot` | present |
| `instant` | present |
| `liana` | present |
| `nichenetr` | present |
| `spatialdm` | present |
| `mistyr` | supporting spatial interaction |
| `cellnest` | present as deep learning/spatial interaction-adjacent tool |

Current gap: several recent spatial CCI benchmark tools are missing.

### Tools To Collect / Add

| Tool | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `SpaTalk` | P0 | spatial CCI benchmark tool | expression, cell type/domain labels, coordinates | LR interaction table |
| `SpaCCI` | P0 | benchmarked spatial CCI tool | expression, cell labels, coordinates | interaction table/network |
| `SCOTIA` | P0 | benchmarked spatial CCI tool | expression, spatial/cell labels | interaction table |
| `NicheDE` | P0 | differential niche interaction method | expression, cell labels, neighborhoods | niche/interaction evidence |
| `NATMI` | P1 | established LR communication baseline | expression, cell type labels | LR pair table |
| `ICELLNET` | P1 | established communication database/tool | expression, cell type labels | interaction scores |
| `stMLnet` | P1 | spatial LR/network tool | expression, spatial labels | LR/network table |
| `CellPhoneDB v5` | P1 | updated version of existing CellPhoneDB route | expression, cell labels | LR table |

### Papers / Benchmarks To Track

| Source | Link | Use |
|---|---|---|
| Spatial CCI benchmark, Genome Biology 2026 | https://link.springer.com/article/10.1186/s13059-026-04063-5 | benchmarked CCI tool list and metrics |
| CellNEST, Nature Methods 2025 | https://www.nature.com/articles/s41592-025-02721-3 | modern spatial CCI/deep tool |
| COMMOT, Nature Communications 2022 | https://www.nature.com/articles/s41467-022-32111-8 | major spatial communication method |

### Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| cell-level spatial transcriptomics with cell type labels | labels, expression, coordinates | Xenium/CosMx/MERFISH style |
| domain-level ST after SDD/deconvolution | domain labels or cell-type proportions | proxy communication if no cell labels |
| perturbation or known ligand-receptor biology | known interactions | best validation evidence |
| synthetic/simulated CCI benchmark | known LR truth | best for precision/recall |

### Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| LR pair precision/recall | GT/simulation | needs known interactions |
| pathway recovery | biological evidence | known signaling pathways in tissue |
| spatial neighborhood enrichment | non-GT evidence | interacting cell types should be spatially proximate |
| cross-tool consensus | non-GT evidence | supporting evidence only |
| literature-supported interactions | supporting evidence | use APIs/databases, not final proof |

### Agent Output Contract

```json
{
  "schema_version": "cell_communication_result.v1",
  "interactions": [
    {
      "sender": "string",
      "receiver": "string",
      "ligand": "string",
      "receptor": "string",
      "score": 0.0,
      "p_value": 0.0,
      "tool_id": "string",
      "evidence_type": "true_lr_inference|spatial_contact_proxy"
    }
  ]
}
```

---

## 4. Pathway Enrichment

### Current Project Coverage

Existing tools/resources:

| tool/resource | status |
|---|---|
| `clusterprofiler` | present |
| `gseapy` | present |
| `decoupler` | present |
| `api_kegg` | present |
| `api_reactome` | present |
| `api_wikipathways` | present |
| `api_string` | present |
| `omnipath` | present |

Current gap: pathway analysis needs standard gene-set resources, input evidence from SVG/DE/domain markers, and stable output contracts.

### Tools / Resources To Collect / Add

| Tool/resource | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `fgsea` | P0 | fast preranked GSEA standard | ranked gene list | pathway NES/FDR table |
| `GSVA` / `ssGSEA` | P0 | sample/domain-level pathway activity | expression matrix, gene sets | pathway score matrix |
| `MSigDB/GSEA official` | P0 | standard gene set source | gene list/ranked genes | pathway table |
| `Enrichr` | P0 | widely used enrichment database/API | gene list | enrichment table |
| `WebGestalt` | P1 | common web/API enrichment route | gene list | enrichment table |
| `PROGENy` | P1 | pathway activity inference | expression/signatures | pathway activity scores |
| `DoRothEA` | P1 | TF activity resource | expression/signatures | TF activity scores |
| `EnrichMap` | P1 | spatial enrichment visualization | enriched pathways + spatial data | enrichment map/figure |
| `simplifyEnrichment` | P1 | enrichment clustering/visualization | enrichment table | grouped pathway terms |

### Papers / Resources To Track

| Source | Link | Use |
|---|---|---|
| decoupler spatial Visium tutorial | https://decoupler.readthedocs.io/en/stable/notebooks/spatial/rna_visium.html | pathway/regulatory activity in spatial data |
| GSEApy documentation | https://gseapy.com/ | Python enrichment/GSEA route |
| EnrichMap repository | https://github.com/secrierlab/EnrichMap | spatial transcriptomics enrichment visualization |
| MSigDB/GSEA | https://www.gsea-msigdb.org/ | standard gene set source |
| Enrichr | https://maayanlab.cloud/Enrichr/ | enrichment resource/API |

### Dataset / Input Types Needed

| Input type | Required evidence | Notes |
|---|---|---|
| SDD domain labels + DE genes | domain labels, marker/DE table | most direct pipeline after SDD |
| SVG ranked genes | ranked SVG table | spatial gene programs |
| known tissue pathway biology | known pathways/markers | biological validation |
| perturbation/spatial disease datasets | condition labels | pathway recovery evidence |

### Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| known pathway recovery | biological evidence | compare expected tissue/disease pathways |
| NES/FDR consistency | statistical evidence | stable across tools/gene sets |
| top-k pathway overlap | benchmark/proxy | compare with paper-reported pathways |
| domain-pathway spatial consistency | non-GT evidence | pathway activity should align with spatial domains |
| resource provenance completeness | audit metric | every pathway result needs gene-set source |

### Agent Output Contract

```json
{
  "schema_version": "pathway_enrichment_result.v1",
  "pathways": [
    {
      "term": "string",
      "source": "MSigDB|KEGG|Reactome|WikiPathways|GO|other",
      "score": 0.0,
      "p_value": 0.0,
      "fdr": 0.0,
      "input_gene_set": "svg|domain_de|marker_table",
      "tool_id": "string"
    }
  ]
}
```

---

## 5. QC

### Current Project Coverage

Existing tools/resources:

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

### Tools / Ecosystem To Collect / Add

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

### Papers / Resources To Track

| Source | Link | Use |
|---|---|---|
| SpatialQC, Bioinformatics 2024 | https://academic.oup.com/bioinformatics/article/40/8/btae458/7720780 | spatial-specific QC method |
| Giotto suite | https://giottosuite.com/ | R spatial workflow/QC ecosystem |
| Spatial data workflow benchmark / NeurIPS resource | https://proceedings.neurips.cc/paper_files/paper/2024/file/60a899cc31f763be0bde781a75e04458-Paper-Datasets_and_Benchmarks_Track.pdf | modern spatial data workflow context |
| Seurat spatial documentation | https://satijalab.org/seurat/articles/spatial_vignette.html | mainstream spatial workflow |
| Bioconductor SpatialExperiment | https://bioconductor.org/packages/SpatialExperiment/ | spatial data container ecosystem |

### Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| Visium with Space Ranger outputs | tissue position, image, count matrix, QC metadata | native QC route |
| Xenium/CosMx with cell/molecule metadata | segmentation/cell QC metrics | validates imaging/platform QC |
| noisy/simulated doublet/background datasets | known contamination/doublets | validates doublet/background tools |
| multi-slice datasets | slice-level QC differences | validates spatial QC summaries |

### Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| before/after cell or spot counts | audit metric | every QC step must report removals |
| mitochondrial/high-count/low-gene filtering rates | QC metric | platform dependent |
| doublet AUROC/AUPRC | GT/simulation | if known doublets/simulation exist |
| background removal effect | simulation/proxy | CellBender/SoupX-style evidence |
| spatial outlier detection | spatial QC | detect abnormal tissue regions or coordinate artifacts |
| downstream stability | pipeline metric | SDD/SVG result stability after QC |

### Agent Output Contract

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

---

## Collection Inbox Template

Use this template when adding new findings:

```text
function:
paper_or_tool:
url:
code_url:
dataset_url:
metric:
input requirements:
output:
notes:
status: raw|verified|rejected
```

## Implementation Roadmap

### Phase 1: Evidence Collection

Recommended order:

1. SVG
2. deconvolution
3. cell communication
4. QC
5. pathway enrichment

Deliverables:

- fill function-specific tool tables
- confirm missing tools with maintained code
- pick 2-4 representative datasets per function
- define GT/proxy metrics per function

### Phase 2: Registry Expansion

For each selected missing tool:

1. add or update `tools.json`
2. add capability matrix fields
3. add input hard filters
4. add output contract
5. add review status: `auto_eligible`, `review_only`, or `blocked_until_inputs_exist`

### Phase 3: Per-function Dry-run Reports

Extend the current SDD dry-run approach to:

```text
svg_detection
deconvolution
cell_communication
pathway_enrichment
quality_control
```

### Phase 4: Representative Real Execution

Minimum smoke target:

| Function | Minimum real smokes |
|---|---:|
| QC | 2 datasets |
| SVG | 2 datasets |
| pathway enrichment | 2 datasets, downstream of SVG/DE |
| deconvolution | 2 datasets with reference |
| cell communication | 2 datasets with labels/domains |

### Phase 5: Final Agent Report

Final report should present screening-grade outputs:

```text
QC recommendation
SDD primary domains
SVG ranked genes
pathway interpretation
deconvolution cell composition
cell communication candidates
limitations and assumptions
```

Important wording:

- This is a screening and acceleration agent.
- It recommends and executes suitable analyses.
- It does not claim causal biological discovery without validation.
