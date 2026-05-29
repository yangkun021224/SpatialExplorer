# SpatialExplorer — Tool Usage Guide

> **Purpose**: how the agent **uses** the tools currently registered in `src/spatial_explorer/tool_registry/tools.json`. This is a usage reference, not an install manual. For install choreography see `docs/phase_wsl2_tools/` (stage 2–4 logs).
>
> **Generated from**: `tools.json` v2.4.0 · 2026-04-23 · 190 unique tools (191 entries, 1 duplicate `scanorama`).
> **Audience**: humans writing instructions for the agent, or Claude Code editing `tools.json`. The agent itself reads the JSON directly — it never reads this markdown.

## 1. How the tool registry plugs into the agent

```
DataScoutAgent.scout(adata)
  └─ ToolSelector.match_by_data_features(profile, topology)
       └─ reads tools.json → ranks tools per category → returns top-5
             │
             ▼
PlannerAgent.generate_plan_llm(scout_report)
  └─ injects top-5 tool names per step into the plan prompt
        │
        ▼
AnalystAgent.execute_step_direct(step)
  └─ _build_direct_prompt assembles:
       · top 1–3 tools → full card (code_template + notes)
       · tools 4–8      → brief card (trigger + anti)
  └─ single LLM call → Python code → Jupyter kernel
```

**Fields that matter most** in a `tools.json` entry:

| Field | Effect |
|---|---|
| `id` | Stable key used everywhere (`selected_tools`, column normalizer, tool_fidelity). Must match the `AGENT_COLUMN_TOKENS` frozenset if the tool writes a named obs column. |
| `name` | Human-readable name shown in plan / report. |
| `category` | Skill-category slot. Drives `ToolSelector` grouping + which skill template gets injected. |
| `tier` | `A` (use by default) / `B` (use when tier-A doesn't fit) / `C` (use only with explicit trigger match). |
| `trigger_conditions` | Bullet list the selector's rule layer matches against the `DataProfile`. First 2 bullets also appear in the brief tool card. |
| `anti_conditions` | "Do not use when …" clauses. Prevents wrong-tool-for-data selection. |
| `code_template` | **Paper-accurate** Python code injected verbatim for the top-1 tool. LLM may adjust marked parameters but MUST NOT skip the template. 149/190 tools currently have one. |
| `code_template_notes` | What's tunable vs frozen in the template above. |
| `alternatives` | Fallback IDs if this tool's anti_conditions match. |
| `install.method` | `pip` / `github` / `R_cran` / `R_bioconductor` / `R_github` / `isolated_uv_venv` / `vendored` / `local_weights` / `binary` / `rust_cargo` / `api`. Informational — the agent does not install anything. |
| `install.requires_env` | Conda/venv name the tool runs in (e.g. `r_env`, `celloracle_env`, `scenicplus_env`, `deepcell_env`). |
| `availability_status` | `verified_linux` / `verified_windows` / `deferred_phase6` / `deprecated`. Tools not `verified_*` are still listed but the selector down-weights them. |

**Naming contract**: a tool that writes a clustering / annotation column to `adata.obs` must name it `<id>_domains` (e.g. `graphst_domains`). If the real library fails and the code falls back to Leiden on a spatial graph, the column MUST use the suffix `_leiden_fallback` (e.g. `graphst_leiden_fallback`). This is enforced by `agents/tool_fidelity.py` and the skill template for `spatial_domain_detection`.

## 2. Environments

The 190 tools don't fit in one env. The agent calls Python tools directly from `spatialexplorer` (main) and shells out to others via `bridges/`.

| Env | Purpose | Notes |
|---|---|---|
| `spatialexplorer` (main) | 90% of Python tools | torch ≥ 2.2; never downgrade |
| `r_env` | All `R_*` methods | `rpy2` bridge lives in `src/spatial_explorer/bridges/r_tools/common.py` |
| `celloracle_env` (uv) | CellOracle | Python 3.10 — version-pinned |
| `scenicplus_env` (uv) | SCENIC+ | Python 3.11 |
| `deepcell_env` (uv) | Mesmer / DeepCell | Isolated to avoid TF conflicts |
| Julia 1.10 | Baysor | Binary install; called via subprocess |
| Rust cargo | Proseg | Binary in `$PATH` |

## 3. Tools by category

Rules of thumb for reading the tables:

- **Tier A**: scout's default picks; usually have a verified `code_template`.
- **Tier B**: used when A doesn't fit the data shape (e.g. no GPU available).
- **Tier C**: specialized / experimental — selected only if `trigger_conditions` match a specific scenario.
- `vendored/` tools live in `vendored/<toolname>/` (not `pip install`able). Their code_template imports from the vendored path.
- `HF weights` tools have binaries in `tools/<toolname>/` (.pth / .bin / .safetensors). The `fm_*` family share the LazySlide / timm / transformers loader.
- `HTTP API` tools make outbound requests only — no install. Subject to rate limits; some (OMIM, DrugBank, MetaCyc) require keys.

### Core data framework (4)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `anndata` | AnnData | A | pip | Need to create, merge, subset, or manipulate the central data object used by all spatial tools |
| `giotto` | Giotto Suite | A | R/r_env | Giotto Suite — multi-task spatial analysis |
| `scanpy` | Scanpy | A | pip | Any single-cell or spatial transcriptomics analysis — scanpy is always imported as the foundational framework |
| `spatialdata` | SpatialData | A | pip | Working with multi-modal spatial data that includes images, labels, shapes, and expression tables together |

### Quality control (doublets / ambient RNA / droplet filtering) (6)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `cellbender` | CellBender | B | pip | Need to remove doublets or ambient RNA contamination from spatial data |
| `dropletutils` | DropletUtils | A | R/r_env | DropletUtils — emptyDrops barcoded ranks |
| `scdblfinder` | scDblFinder | A | R/r_env | scDblFinder — doublet detection |
| `scrublet` | Scrublet | B | pip | Need to remove doublets or ambient RNA contamination from spatial data |
| `singlecelltk` | singleCellTK | A | R/r_env | singleCellTK — integrated QC platform |
| `soupx` | SoupX | A | R/r_env | SoupX — ambient RNA removal |

### Spatial domain detection (ARI-critical) (18)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `banksy` | BANKSY | B | pip | Tissue has anatomically discrete regions (brain nuclei, tumor vs stroma, hippocampal subfields) |
| `bayesspace` | BayesSpace | A | R/r_env | BayesSpace — Bayesian spatial clustering (Zhao 2021) |
| `bayestme` | BayesTME | C | pip+github | Need Bayesian probabilistic domain detection with built-in uncertainty quantification |
| `ccst` | CCST | C | vendored/ | Need graph-contrastive learning-based domain detection with DGI (Deep Graph Infomax) framework |
| `const` | conST | C | vendored/ | Need self-supervised contrastive spatial embedding for domain detection |
| `deepst` | DeepST | C | vendored/ | Have high-quality H&E histology image and want CNN-based morphology features fused with expression |
| `graphst` | GraphST | B | pip | Need multi-sample/multi-slice joint domain detection with built-in batch correction |
| `mender` | MENDER | C | pip+github | Have multiple spatial transcriptomics slices from same tissue and want consensus domain boundaries |
| `novae` | Novae | A | pip | Need zero-shot spatial domain detection without any training — Novae is pre-trained on 30M cells across 18 tissues |
| `precast` | PRECAST | A | R/r_env | PRECAST — multi-sample spatial integration |
| `prost` | PROST | C | pip+github | Need probabilistic spatial domain detection with uncertainty quantification per spot |
| `scan_it` | SCAN-IT | C | pip+github | Small-to-moderate spatial dataset where graph attention models are computationally tractable |
| `sedr` | SEDR | C | pip+github | Need graph autoencoder with deep residual embedding for spatial domain detection |
| `spaceflow` | SpaceFlow | C | pip | Developmental or differentiation studies where spatial pseudotime ordering is the primary goal |
| `spacel` | SPACEL | C | pip | Have multiple adjacent tissue slices and need joint 3D alignment + domain detection |
| `spagcn` | SpaGCN | A | pip | Have both spatial expression data AND H&E histology image — SpaGCN integrates both for domain detection |
| `stagate` | STAGATE_pyG | B | pip | Tissue shows continuous gradient or layered structure (cortical layers, developmental zones, olfactory bulb) |
| `stlearn` | stlearn | B | pip | Need an integrated spatial pipeline (preprocessing + SME normalization + domain + pseudotime + CCI) |

**ARI milestone note**: `milestone-dlpfc-0.54` was produced by running `graphst` + `stagate` in parallel on DLPFC and letting downstream ARI pick the winner. See `CLAUDE.md` "Soft guardrails" for the parallel-tool rule.

### Spatially variable gene detection (5)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `hotspotsc` | HotSpot | B | pip | Need to detect spatially variable genes with statistical significance |
| `sepal` | Sepal | B | pip | Need to detect spatially variable genes with statistical significance |
| `somde` | SOMDE | B | pip | Need to detect spatially variable genes with statistical significance |
| `spark` | SPARK / SPARK-X | A | R/r_env | SPARK / SPARK-X — spatially variable genes |
| `spatialde` | SpatialDE | A | pip | Need rigorous statistical detection of spatially variable genes with Gaussian process p-values |

Default pipeline uses `squidpy.gr.spatial_autocorr` for the fast Moran's I sweep; the tools above are used when statistical rigor is needed (p-values, multi-test correction).

### Cell-type annotation (2)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `celltypist` | CellTypist | A | pip | Need automated cell type annotation with pre-trained reference models |
| `singler` | SingleR | A | R/r_env | SingleR — reference-based annotation |

### Deconvolution (spot → cell-type proportions) (10)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `card` | CARD | A | R/r_env | CARD — conditional autoregressive deconvolution |
| `cell2location` | Cell2location | A | pip | User needs to know each Visium spot's cell type composition with absolute cell counts (not just proportions) |
| `cytospace` | CytoSPACE | C | pip+github | Need to estimate cell type composition at each spatial location |
| `flashdeconv` | FlashDeconv | A | pip | Need fast spatial deconvolution for large datasets (>10k spots) |
| `novosparc` | novoSpaRc | B | pip | Need to estimate cell type composition at each spatial location |
| `rctd` | RCTD (spacexr) | B | R/r_env | Reference-based spatial deconvolution with well-matched scRNA-seq reference |
| `spacedeconv` | spacedeconv | A | R/r_env | spacedeconv — 31 deconvolution methods in one |
| `starfysh` | Starfysh | B | pip | Need to estimate cell type composition at each spatial location |
| `stdeconvolve` | STdeconvolve | A | R/r_env | STdeconvolve — reference-free LDA deconvolution |
| `tangram` | Tangram | A | pip | Need quick cell-to-spot mapping without GPU — Tangram runs in minutes on CPU |

**`dominant_cell_type` contract** (in `skills/templates/deconvolution.md`): the column MUST be derived from per-cell-type scores (`idxmax(axis=1)`) or deconvolution proportions — **never** copied from a clustering column. For DLPFC, `score_genes()` with cortical layer markers (L2/3=CUX2, L4=RORB, L5=BCL11B/FEZF2, L6=TBR1/FOXP2, WM=MBP/PLP1) is the acceptable fallback when no scRNA-seq reference is available.

### Cell-cell communication (12)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `cellchat` | CellChat | B | R/r_env | Established reference method for LR analysis in R ecosystem |
| `cellphonedb` | CellPhoneDB | B | pip | Need to identify ligand-receptor interactions between cell types in tissue |
| `commot` | COMMOT | B | pip | Need to identify ligand-receptor interactions between cell types in tissue |
| `deeptalk` | DeepTalk | C | pip+github | Need to identify ligand-receptor interactions between cell types in tissue |
| `dialogue` | DIALOGUE | A | R/r_env | DIALOGUE — multicellular programs via CCA |
| `fastccc` | FastCCC | B | pip | Need fast cell-cell communication analysis without permutation testing |
| `instant` | InSTAnT | C | pip+github | Need to identify ligand-receptor interactions between cell types in tissue |
| `liana` | LIANA+ | A | pip | Need to identify ligand-receptor interactions between cell types or spatial domains — LIANA+ is the default CCC tool |
| `monkeybread` | MonkeyBread | B | pip | Need to identify ligand-receptor interactions between cell types in tissue |
| `nichenetr` | nichenetr | A | R/r_env | nichenetr — ligand-receptor-target CCI |
| `spacia` | Spacia | C | vendored/ | Need to identify ligand-receptor interactions between cell types in tissue |
| `spatialdm` | SpatialDM | B | pip | Need to identify ligand-receptor interactions between cell types in tissue |

### Spatial interaction (pathway-aware) (1)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `mistyr` | MISTy | A | R/r_env | MISTy — multi-view spatial interaction |

### Spatial statistics (1)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `squidpy` | Squidpy | A | pip | Need to compute spatial autocorrelation (Moran's I) to validate whether a gene is spatially variable |

### Batch correction / multi-sample integration (5)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `bbknn` | BBKNN | B | pip | Need to integrate multiple spatial samples or remove batch effects |
| `harmonypy` | harmonypy | B | pip | Need to integrate multiple spatial samples or remove batch effects |
| `rliger` | LIGER | A | R/r_env | LIGER — linked inferred factorization |
| `scanorama` | Scanorama | B | pip | Need to integrate multiple spatial samples or remove batch effects |
| `staligner` | STAligner | C | pip+github | Need to integrate multiple spatial samples or remove batch effects |

### Spatial slice / 3D alignment (4)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `eggplant` | Eggplant | B | pip | Need to align multiple spatial transcriptomics tissue slices |
| `gpsa` | GPSA | B | pip | Need to align multiple spatial transcriptomics tissue slices |
| `paste_bio` | PASTE | B | pip | Need to align multiple spatial transcriptomics tissue slices |
| `stalign` | STalign | B | pip+github | Need to align multiple spatial transcriptomics tissue slices |

### CNV inference (4)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `copykat` | CopyKAT | A | R/r_env | CopyKAT — scRNA CNV inference for tumor |
| `infercnvpy` | infercnvpy | B | pip | Need to infer copy number variations from scRNA-seq/spatial transcriptomics |
| `numbat` | numbat | A | R/r_env | numbat — phased CNV + subclone |
| `scevan` | SCEVAN | A | R/r_env | SCEVAN — no-reference tumor CNV |

### Trajectory / pseudotime / RNA velocity (6)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `cellrank` | CellRank | A | pip | Need to compute cell fate probabilities — which terminal states each cell is likely to reach |
| `monocle3` | Monocle 3 | A | R/r_env | Monocle 3 — trajectory + pseudotime |
| `scfates` | scFates | B | pip | Need to infer developmental trajectories or differentiation paths in spatial data |
| `scvelo` | scVelo | A | pip | Have spliced and unspliced count data and need to estimate RNA velocity (direction of gene expression change) |
| `slingshot` | Slingshot | A | R/r_env | Slingshot — trajectory + pseudotime |
| `spatrack` | SpaTrack | B | pip | Need to infer developmental trajectories or differentiation paths in spatial data |

### Gene imputation (3)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `spage` | SpaGE | C | vendored/ | Need to impute missing gene expression in spatial data |
| `sprod` | Sprod | C | pip+github | Need to impute missing gene expression in spatial data |
| `stplus` | stPlus | C | pip+github | Need to impute missing gene expression in spatial data |

### Gene regulatory networks (4)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `celloracle` | CellOracle | A | uv venv (celloracle_env) | CellOracle — GRN inference + in silico perturbation |
| `deeplinc` | DeepLinc | C | vendored/ | Need to infer gene regulatory networks or transcription factor regulons |
| `dictys` | Dictys | B | pip | Need to infer gene regulatory networks or transcription factor regulons |
| `pyscenic` | pySCENIC | B | pip | Need to infer gene regulatory networks or transcription factor regulons |

### Regulatory pathway analysis (2)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `decoupler` | decoupler | A | pip | Need to estimate transcription factor (TF) activity per cell or per spatial spot from gene expression |
| `scenicplus` | SCENIC+ | A | uv venv (scenicplus_env) | SCENIC+ — scRNA+scATAC regulon inference |

### Enrichment analysis (2)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `clusterprofiler` | clusterProfiler | A | R/r_env | clusterProfiler — GO/KEGG/Reactome enrichment |
| `gseapy` | GSEApy | A | pip | Have a list of genes from a spatial domain or cluster and need to identify enriched pathways or GO terms |

### Cell / nucleus segmentation (6)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `baysor` | Baysor | A | binary dl | MERFISH / Xenium / Stereo-seq single-molecule segmentation |
| `cellpose` | Cellpose | A | pip | Need to segment nuclei or whole cells from H&E, DAPI, or fluorescence microscopy images |
| `instanseg` | InstanSeg | C | pip+github | Need to segment individual cells or nuclei from microscopy images |
| `mesmer` | Mesmer (DeepCell) | A | uv venv (deepcell_env) | Mesmer — whole-cell segmentation for multiplexed imaging |
| `proseg` | Proseg | B | cargo | Xenium / CosMx single-molecule segmentation |
| `stardist` | StarDist | B | pip | Need to segment individual cells or nuclei from microscopy images |

### Whole-slide image / H&E foundation models (14)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `bento` | bento-tools | B | pip | Need to analyze whole slide images or sub-cellular resolution data |
| `comseg` | ComSeg | C | pip | Need to analyze whole slide images or sub-cellular resolution data |
| `fm_conch_v1_5` | CONCH v1.5 | A | HF weights | H&E image morphology feature extraction |
| `fm_h_optimus_0` | H-Optimus-0 | A | HF weights | H&E image morphology feature extraction |
| `fm_hibou_l` | Hibou-L | A | HF weights | H&E image morphology feature extraction |
| `fm_lazyslide` | LazySlide | A | HF weights | H&E image morphology feature extraction |
| `fm_loki` | Loki (OmiCLIP) | A | HF weights | H&E image morphology feature extraction |
| `fm_plip` | PLIP | A | HF weights | H&E image morphology feature extraction |
| `fm_quiltnet_b16` | QuiltNet-B-16 | A | HF weights | H&E image morphology feature extraction |
| `fm_titan` | TITAN | A | HF weights | H&E image morphology feature extraction |
| `fm_uni2h` | UNI2-h | A | HF weights | H&E image morphology feature extraction |
| `fm_virchow2` | Virchow2 | A | HF weights | H&E image morphology feature extraction |
| `lazyslide` | LazySlide | A | pip | Need to analyze whole slide images (WSI) with pathology foundation models (UNI2, Virchow2, CONCH, TITAN) |
| `troutpy` | troutpy | B | pip | Need to analyze whole slide images or sub-cellular resolution data |

Morphology-feature embeddings (`fm_*`) are read by `src/spatial_explorer/tissue_aware/morphology_analyzer.py` and feed `TopologyClassifier.classify(..., morphology_summary=...)`. Weights live in `tools/<name>/`; SHA256 sums in `docs/phase_wsl2_tools/FM_SHA256.txt`.

### Multi-omics integration (1)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `muon` | muon | B | pip | Working with multi-modal data (RNA + protein, ATAC + RNA) |

### Deep-learning spatial models (4)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `cellcharter` | CellCharter | B | pip | Need GPU-accelerated deep learning for spatial analysis |
| `cellnest` | CellNEST | C | vendored/ | Need GPU-accelerated deep learning for spatial analysis |
| `ficture` | FICTURE | B | pip | Need GPU-accelerated deep learning for spatial analysis |
| `scvi_tools` | scvi-tools | B | pip | Need GPU-accelerated deep learning for spatial analysis |

### Knowledge database (local) (2)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `mygene` | MyGene.info | B | pip | Agent discovers spatially variable genes and needs to understand their biological function, pathways, and GO terms |
| `omnipath` | OmniPath | B | pip | Need a comprehensive ligand-receptor interaction database to feed into LIANA+ or COMMOT for CCC analysis |

### Literature search (2)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `biopython` | Biopython (Entrez) | B | pip | Need to validate a spatial finding by searching PubMed for prior evidence |
| `semanticscholar` | Semantic Scholar API | B | pip | Need semantic (meaning-based) literature search — finds relevant papers even when exact keywords differ |

### Visualization (4)

| Tool ID | Name | Tier | Install | Use when |
|---|---|:---:|---|---|
| `napari` | napari | B | pip | Need advanced visualization of spatial data beyond basic scanpy plots |
| `nichepca` | NichePCA | B | pip | Need advanced visualization of spatial data beyond basic scanpy plots |
| `sopa` | sopa | B | pip | Need advanced visualization of spatial data beyond basic scanpy plots |
| `spatialdata_plot` | spatialdata-plot | B | pip | Need advanced visualization of spatial data beyond basic scanpy plots |

### REST API (no install — HTTP queries) (68)

HTTP APIs are tools the agent invokes via `requests`. No package install; the `code_template` contains a minimal `requests.get(...)` example. Rate-limited; some require keys. Grouped by theme for navigation:

**Literature / metadata**: `api_crossref`, `api_openalex`, `api_biorxiv`, `api_europepmc`

**Gene & protein**: `api_ensembl`, `api_hgnc`, `api_uniprot`, `api_pdb`, `api_alphafold`, `api_string`, `api_biogrid`

**Expression atlas**: `api_allen`, `api_gtex`, `api_hpa`, `api_tabula`, `api_hca`, `api_heca`, `api_cellxgene_census`, `api_scatlas`, `api_scea`

**Cell type / marker**: `api_azimuth`, `api_cellmarker`, `api_cellmarker_v2`, `api_sctype`, `api_panglaodb`

**Pathway / enrichment**: `api_enrichr`, `api_enrichr_kg`, `api_gprofiler`, `api_david`, `api_kegg`, `api_reactome`, `api_wikipathways`, `api_pathbank`, `api_metacyc`, `api_smpdb`

**Disease / drug**: `api_omim`, `api_disgenet`, `api_clinvar`, `api_open_targets`, `api_drugbank`, `api_pubchem`, `api_depmap`, `api_gdsc`, `api_tcga`, `api_gwas`

**Ontology**: `api_ols`, `api_monarch`, `api_hmdb`

**Spatial / cancer databases**: `api_sodb`, `api_stomicsdb`, `api_soar`, `api_spatialdb`, `api_stellaris`, `api_spascer`, `api_crost`, `api_aquila`, `api_stereo_seq_portal`, `api_xenium_public`, `api_10x_datasets`, `api_single_cell_portal`, `api_cellatlas_search`, `api_tcia`, `api_pathologyoutlines`

**Immunology**: `api_iedb`, `api_vdjdb`

**Model organism**: `api_flybase`, `api_mgi`, `api_wormbase`

Full per-API field list (name, trigger, sample code) lives in `tools.json`. Search by `"category": "rest_api"`.

## 4. How to add or change a tool

Edit `src/spatial_explorer/tool_registry/tools.json`. No schema migration — the JSON is read by `ToolSelector` at import time and `tools` is a flat list.

Minimum new entry:

```json
{
  "id": "mytool",
  "name": "MyTool",
  "category": "<existing category — see §3>",
  "phase": "2",
  "tier": "B",
  "install": { "method": "pip", "command": "pip install mytool", "layer": 2 },
  "import_statement": "import mytool",
  "trigger_conditions": [
    "First-bullet sentence that appears in brief tool card",
    "Second-bullet sentence"
  ],
  "anti_conditions": [
    "Don't use when <specific alternative tool> fits better"
  ],
  "code_template": "# paste paper-accurate code here (optional but strongly recommended for tier A)",
  "code_template_notes": "Which params are tunable vs frozen",
  "input_format": "AnnData with ...",
  "output_format": "adata.obs['mytool_domains'] (categorical)",
  "alternatives": ["similar_tool_id"],
  "priority": "high",
  "gpu_required": false,
  "publication": "Author et al., Journal YEAR",
  "availability_status": "verified_linux"
}
```

**Required for spatial_domain_detection / cell_type_annotation / deconvolution tools**: if the tool writes a named obs column, add the token to `AGENT_COLUMN_TOKENS` in `src/spatial_explorer/agents/column_naming.py` so the column normalizer + tool_fidelity layer recognize it.

**Required after any edit**:
- Run `pytest tests/integration/test_tools_json_schema.py -v` (schema validation is forgiving but catches obvious shape errors).
- For tier-A tools with `code_template`: run `pytest tests/test_direct_prompt_injection.py -v` to confirm the card renders.
- Commit message template: `tools(<category>): add|update|remove <tool_id> — <one-line reason>`.

## 5. Adjacent source files

| Path | Role |
|---|---|
| `src/spatial_explorer/tool_registry/tools.json` | **The registry itself** |
| `src/spatial_explorer/tool_registry/tool_selector.py` | `ToolSelector.select_tools(task, mode="hybrid", top_k)` |
| `src/spatial_explorer/tool_registry/tool_match.py` | Rule-layer matcher — scores tools against `DataProfile` features |
| `src/spatial_explorer/tool_registry/verified_tools_linux_2026-04-23.json` | Snapshot of the last environment verification sweep (Stage 4) |
| `src/spatial_explorer/agents/analyst_agent.py::_format_tool_card_full` | How `code_template` + notes are assembled into the LLM prompt |
| `src/spatial_explorer/agents/column_naming.py::AGENT_COLUMN_TOKENS` | Canonical set of tool-name tokens used by `column_normalizer` and `tool_fidelity` |
| `src/spatial_explorer/agents/tool_fidelity.py` | Detects silent leiden-fallback when a tier-A tool was declared but didn't run |
| `src/spatial_explorer/skills/templates/spatial_domain_detection.md` | Skill-level contract (naming, fallback, parallel execution) |
| `docs/phase_wsl2_tools/STAGE3_COMPLETE.md` / `STAGE4_COMPLETE.md` | Environment verification results — which tools are `verified_linux` |
| `docs/phase_wsl2_tools/AUDIT_108_tools_windows_vs_linux.md` | Windows → Linux migration audit |
| `tools/<fm_name>/` | Binary weights for H&E foundation models |
| `vendored/<name>/` | Source trees for non-pip tools (CCST, conST, DeepST, CellNEST, DeepLinc, SpaGE, MEBOCOST, Spacia) |

## 6. Known gaps (Phase 6 candidates)

- **Scanorama duplicate**: two entries with `id: scanorama` in `batch_correction`. Harmless (selector deduplicates) but should be cleaned up.
- **`language` field missing**: all 190 entries show `language=?` when queried. Not a hard requirement but would help the R-bridge router skip Python tools early.
- **Tier-A without code_template**: a handful of tier-A tools (the `fm_*` family, `stalign`, `rctd`) don't yet have a paper-accurate code_template — they fall back to the generic skill template. Candidate: add for the top-5 used in DLPFC + mouse_brain runs.
- **Parallel outcome voting**: when planner picks 2–3 tools in parallel (the ARI floor-raiser from `milestone-dlpfc-0.54`), there's no automated tie-breaker on datasets without ground truth. Candidate: add a `proxy_metric` field per tool (silhouette / Moran's I on labels) and break ties on it.
- **`availability_status` audit**: `_meta.stage3_smoke_verified` says 101 linux-verified. 4 deferred to Phase 6 (CellNEST, DeepST, conST, CCST rely on older torch APIs). Re-verify on the next torch bump.

For the full audit history and install logs, see `docs/phase_wsl2_tools/`.
