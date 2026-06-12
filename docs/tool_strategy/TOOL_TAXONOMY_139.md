# SpatialExplorer 139-Tool Taxonomy

更新时间：2026-06-02

## 目的

本文档把 `src/spatial_explorer/tool_registry/tools.json` 中的 139 个工具，从 registry category 提升为 agent 可使用的功能分类。它服务于后续三件事：

1. Data Analyst Agent 判断数据能做哪些任务。
2. Tool Selector Agent 按功能模块选择候选工具。
3. Planner Agent 只接收经过 hard filters 和 output contract 约束的工具候选。

原则：

- 不做一个全局工具排行榜。
- 每个功能模块单独选择工具。
- 工具必须按输入需求、输出合同和任务用途分类。
- REST API、知识库、文献检索类工具多为 supporting tools，不应直接和 SDD / deconvolution / SVG 主工具混排。

## Registry 快照

当前 `tools.json`：

- version: `2.4.0`
- tool count: `139`
- `data_feature_match` populated: `17 / 139`
- 注意：registry description 已修正为实际 139 工具计数；后续 registry 增长应由 schema test 防止元数据再次过期。

| Registry category | Count | Agent role |
|---|---:|---|
| rest_api | 31 | supporting evidence / external knowledge |
| spatial_domain_detection | 21 | primary executable |
| wsi_analysis | 10 | primary or supporting image analysis |
| deconvolution | 7 | primary executable when inputs satisfy reference/format constraints |
| cell_communication | 7 | primary or proxy executable depending on ligand-receptor support |
| cell_segmentation | 6 | primary image/molecule preprocessing |
| quality_control | 6 | primary preprocessing / validation |
| batch_correction | 5 | primary integration |
| trajectory_analysis | 5 | primary biological trajectory when temporal/lineage assumptions hold |
| svg_detection | 5 | primary executable |
| core_framework | 4 | infrastructure |
| deep_learning | 4 | primary or specialized executable |
| gene_network | 4 | primary regulatory/network analysis |
| cnv_analysis | 4 | primary cancer/genomic alteration analysis |
| visualization | 4 | visualization and rendering support |
| literature_search | 2 | supporting evidence |
| cell_type_annotation | 2 | primary executable when reference/model assumptions hold |
| enrichment_analysis | 2 | primary pathway/enrichment |
| regulatory_analysis | 2 | primary regulatory activity |
| knowledge_database | 2 | supporting evidence |
| spatial_alignment | 2 | primary spatial/multi-slice alignment |
| spatial_interaction | 1 | primary/proxy spatial interaction modeling |
| multi_omics | 1 | infrastructure / multi-modal integration |
| imputation | 1 | primary preprocessing when missingness task is explicit |
| spatial_statistics | 1 | primary/supporting spatial statistics |

## Functional Groups

### 1. Data Foundation

Purpose: load, validate, normalize, QC, impute, and visualize base data.

Registry categories:

- `core_framework`
- `quality_control`
- `imputation`
- `visualization`
- `multi_omics`

Tools:

- Core framework: `anndata`, `giotto`, `scanpy`, `spatialdata`
- QC: `cellbender`, `dropletutils`, `scdblfinder`, `scrublet`, `singlecelltk`, `soupx`
- Imputation: `spage`
- Visualization: `napari`, `nichepca`, `sopa`, `spatialdata_plot`
- Multi-omics: `muon`

Selection notes:

- These tools are often prerequisite or supporting steps, not final biological conclusions.
- Output contracts should focus on validated `AnnData`, QC reports, normalized layers, imputed matrices, or figures.
- QC tools must not silently remove data without recording filtering rules and before/after counts.

### 2. Spatial Structure

Purpose: identify spatial domains, spatially variable genes, spatial statistics, and multi-slice/spatial alignment.

Registry categories:

- `spatial_domain_detection`
- `svg_detection`
- `spatial_statistics`
- `spatial_alignment`

Tools:

- SDD: `banksy`, `bayesspace`, `bayestme`, `ccst`, `const`, `deepst`, `graphst`, `mender`, `nicheformer`, `novae`, `precast`, `sedr`, `spaceflow`, `spagcn`, `spatialpca`, `stagate`, `stlearn`, `adept`, `bass`, `spatialmgcn`, `spacel`
- SVG: `hotspotsc`, `sepal`, `somde`, `spark`, `spatialde`
- Spatial statistics: `squidpy`
- Alignment: `paste_bio`, `stalign`

Selection notes:

- SDD output must create canonical `adata.obs["<tool>_domains"]` or an explicitly documented equivalent normalized by downstream code.
- SVG output must be a ranked gene table with score and statistical support when available.
- Alignment tools require multi-slice, paired coordinate systems, or image alignment assumptions.
- SDD ranking must be platform-aware; DLPFC/Visium, STARmap, MERFISH targeted panels, and Stereo-seq should not share a single default ranking.

### 3. Cell Identity and Composition

Purpose: infer cell type identity, cell type proportions, or segment cells from images/molecules.

Registry categories:

- `cell_type_annotation`
- `deconvolution`
- `cell_segmentation`

Tools:

- Annotation: `celltypist`, `singler`
- Deconvolution: `card`, `cell2location`, `cytospace`, `rctd`, `spacedeconv`, `stdeconvolve`, `tangram`
- Segmentation: `baysor`, `cellpose`, `instanseg`, `mesmer`, `proseg`, `stardist`

Selection notes:

- Reference-dependent deconvolution or annotation tools require scRNA reference, marker reference, or pretrained models.
- Image/molecule segmentation tools require image, molecule coordinates, or cell boundary inputs depending on tool.
- If reference is missing, the system may produce honest proxy labels, but must label them as proxy, not true cell type annotation.

### 4. Spatial Biology

Purpose: characterize cell-cell communication, spatial interactions, enrichment, regulatory activity, and gene networks.

Registry categories:

- `cell_communication`
- `spatial_interaction`
- `enrichment_analysis`
- `gene_network`
- `regulatory_analysis`
- `knowledge_database`
- selected `rest_api`

Tools:

- Cell communication: `cellchat`, `cellphonedb`, `commot`, `instant`, `liana`, `nichenetr`, `spatialdm`
- Spatial interaction: `mistyr`
- Enrichment: `clusterprofiler`, `gseapy`
- Gene network: `celloracle`, `deeplinc`, `dictys`, `pyscenic`
- Regulatory: `decoupler`, `scenicplus`
- Knowledge database: `mygene`, `omnipath`

Selection notes:

- Ligand-receptor tools require cell groups, cell type labels, or spatial neighborhoods.
- If only domain labels exist, communication output must be labeled as spatial contact proxy unless ligand-receptor inference is truly run.
- Pathway/enrichment steps require gene sets, ranked genes, DE tables, or marker summaries.
- Regulatory tools often require motif databases, TF resources, or single-cell assumptions.

### 5. Multi-sample, Temporal, and Genomic Alteration

Purpose: handle batch integration, trajectory inference, CNV inference, and cross-sample comparisons.

Registry categories:

- `batch_correction`
- `trajectory_analysis`
- `cnv_analysis`

Tools:

- Batch correction: `bbknn`, `harmonypy`, `rliger`, `scanorama`, `staligner`
- Trajectory: `cellrank`, `monocle3`, `scfates`, `scvelo`, `slingshot`
- CNV: `copykat`, `infercnvpy`, `numbat`, `scevan`

Selection notes:

- Batch tools require batch/slice/sample labels; otherwise the correct action is an identity/no-op report, not fake integration.
- Trajectory tools require meaningful pseudo-time, temporal, lineage, or RNA velocity assumptions.
- CNV tools require cancer context and adequate expression/genomic signal; they should not be triggered by generic spatial clustering tasks.

### 6. Image and Foundation Models

Purpose: use H&E/WSI/image foundation models and image analysis for morphology, segmentation, and visual evidence.

Registry categories:

- `wsi_analysis`
- selected `deep_learning`
- selected `visualization`

Tools:

- WSI/foundation models: `bento`, `fm_conch_v1_5`, `fm_h_optimus_0`, `fm_hibou_l`, `fm_lazyslide`, `fm_loki`, `fm_plip`, `fm_titan`, `fm_uni2h`, `fm_virchow2`
- Deep learning: `cellcharter`, `cellnest`, `ficture`, `scvi_tools`
- Visualization/rendering support: `napari`, `sopa`, `spatialdata_plot`

Selection notes:

- Image tools require image availability and a clear mapping from image pixels to spatial coordinates.
- Foundation-model output should be used as evidence or feature extraction unless output contract defines a validated biological result.
- Prediction Rendering Agent is separate: it draws already-arbitrated predictions and must not invent scientific conclusions.

### 7. External Knowledge and Literature

Purpose: retrieve supporting evidence, citations, annotations, pathway databases, marker databases, and public dataset references.

Registry categories:

- `rest_api`
- `literature_search`
- `knowledge_database`

Tools:

- Literature: `biopython`, `semanticscholar`
- Knowledge database: `mygene`, `omnipath`
- APIs: `api_10x_datasets`, `api_allen`, `api_biorxiv`, `api_cellmarker_v2`, `api_cellxgene_census`, `api_ensembl`, `api_europepmc`, `api_gtex`, `api_hca`, `api_hpa`, `api_kegg`, `api_ols`, `api_omim`, `api_open_targets`, `api_openalex`, `api_panglaodb`, `api_pdb`, `api_pubchem`, `api_reactome`, `api_scatlas`, `api_scea`, `api_sctype`, `api_single_cell_portal`, `api_spatialdb`, `api_stellaris`, `api_string`, `api_tabula`, `api_tcga`, `api_tcia`, `api_uniprot`, `api_wikipathways`

Selection notes:

- These tools support report evidence, annotation, marker validation, pathway interpretation, and dataset discovery.
- They should not be counted as primary analysis tools unless the task is explicitly evidence retrieval.
- API failures must not alter primary biological outputs; they should be logged as missing supporting evidence.

## Per-function Candidate Strategy

| Function | Primary categories | Supporting categories | Required output contract |
|---|---|---|---|
| spatial_domain_detection | spatial_domain_detection | spatial_statistics, visualization | canonical domain column in `adata.obs` |
| svg_detection | svg_detection, spatial_statistics | visualization, rest_api | ranked gene table with score/statistics |
| deconvolution | deconvolution | cell_type_annotation, knowledge_database | cell type proportion matrix |
| cell_type_annotation | cell_type_annotation | rest_api, knowledge_database | annotation labels or documented proxy labels |
| cell_communication | cell_communication, spatial_interaction | enrichment_analysis, knowledge_database | interaction table and provenance |
| pathway_regulatory | enrichment_analysis, regulatory_analysis, gene_network | rest_api, literature_search | pathway/regulatory table with source gene set |
| batch_alignment | batch_correction, spatial_alignment | visualization | integrated embedding/alignment transform |
| image_segmentation | cell_segmentation, wsi_analysis | deep_learning, visualization | segmentation masks/cell boundaries/image features |
| qc_preprocessing | quality_control, core_framework, imputation | visualization | QC summary and modified/validated data layers |
| prediction_rendering | visualization, wsi_analysis | Report Agent output | annotated image with provenance metadata |

## Hard-filter Principles

Hard filters should run before LLM review.

- No spatial coordinates: block SDD, SVG, spatial statistics, spatial interaction, spatial alignment.
- No image: block image-only WSI/segmentation tools and image foundation models.
- No scRNA/reference: block reference-dependent deconvolution as primary route.
- No batch/slice/sample labels: block true batch correction and multi-slice integration; allow identity/no-op report.
- No cell groups/domain labels: block ligand-receptor communication until groups are generated.
- No ranked genes/DE/marker table: block pathway enrichment until upstream evidence exists.
- No molecule coordinates/cell boundaries: block molecule-level segmentation tools.
- No cancer context: block CNV tools unless explicitly requested or supported by metadata.

## Review Status

This taxonomy is a first deterministic documentation layer. It is not yet a runtime selector. Runtime use should wait until:

1. `tool_capability_matrix.csv` exists and passes row/coverage audit.
2. Schema contracts are documented.
3. Hard filters are implemented and tested on representative datasets.
4. Representative workflows still pass after any code integration.
