# Tool → Env → Docker Image Matrix

Generated from `tools.json` (135 tools).
Single source of truth for which env/image runs each tool.

## Summary by Docker image

| Image | Tools | Has Runner |
|---|---:|---:|
| `cellcharter` | 1 | 1 |
| `celloracle` | 1 | 0 |
| `deepcell` | 1 | 0 |
| `legacy_pyg` | 3 | 3 |
| `main` | 68 | 4 |
| `mender` | 1 | 1 |
| `modern_pyg` | 3 | 3 |
| `n/a` | 31 | 0 |
| `nicheformer` | 1 | 1 |
| `r_spatial` | 24 | 3 |
| `scenicplus` | 1 | 0 |

## Summary by env

| Env | Tools |
|---|---:|
| `cellcharter_env` | 1 |
| `celloracle_env` | 1 |
| `deepcell_env` | 1 |
| `legacy_pyg` | 3 |
| `mender_env` | 1 |
| `modern_pyg` | 3 |
| `n/a (HTTP)` | 31 |
| `nicheformer_env` | 1 |
| `r_spatial` | 24 |
| `scenicplus_env` | 1 |
| `spatial-explorer` | 68 |

## Per-tool detail

| Tool ID | Name | Method | Env | Image | Runner | Category | Tier | GPU |
|---|---|---|---|---|---|---|---|---|
| `cellcharter` | CellCharter | pip | `cellcharter_env` | `cellcharter` | `baselines/runners/cellcharter_runner.py` | deep_learning | B | ✓ |
| `celloracle` | CellOracle | isolated_uv_venv | `celloracle_env` | `celloracle` | — | gene_network | A |  |
| `mesmer` | Mesmer (DeepCell) | isolated_uv_venv | `deepcell_env` | `deepcell` | — | cell_segmentation | A | ✓ |
| `ccst` | CCST | vendored | `legacy_pyg` | `legacy_pyg` | `baselines/runners/ccst_runner.py` | spatial_domain_detection | C | ✓ |
| `const` | conST | vendored | `legacy_pyg` | `legacy_pyg` | `baselines/runners/const_runner.py` | spatial_domain_detection | C | ✓ |
| `spaceflow` | SpaceFlow | pip | `legacy_pyg` | `legacy_pyg` | `baselines/runners/spaceflow_runner.py` | spatial_domain_detection | C | ✓ |
| `anndata` | AnnData | pip | `spatial-explorer` | `main` | — | core_framework | A |  |
| `banksy` | BANKSY | pip | `spatial-explorer` | `main` | `baselines/runners/banksy_runner.py` | spatial_domain_detection | B |  |
| `bayestme` | BayesTME | github | `spatial-explorer` | `main` | — | spatial_domain_detection | C | ✓ |
| `baysor` | Baysor | binary | `spatial-explorer` | `main` | — | cell_segmentation | A |  |
| `bbknn` | BBKNN | pip | `spatial-explorer` | `main` | — | batch_correction | B |  |
| `bento` | bento-tools | pip | `spatial-explorer` | `main` | — | wsi_analysis | B |  |
| `biopython` | Biopython (Entrez) | pip | `spatial-explorer` | `main` | — | literature_search | B |  |
| `cell2location` | Cell2location | pip | `spatial-explorer` | `main` | — | deconvolution | A | ✓ |
| `cellbender` | CellBender | pip | `spatial-explorer` | `main` | — | quality_control | B |  |
| `cellnest` | CellNEST | vendored | `spatial-explorer` | `main` | — | deep_learning | C | ✓ |
| `cellphonedb` | CellPhoneDB | pip | `spatial-explorer` | `main` | — | cell_communication | B |  |
| `cellpose` | Cellpose | pip | `spatial-explorer` | `main` | — | cell_segmentation | A | ✓ |
| `cellrank` | CellRank | pip | `spatial-explorer` | `main` | — | trajectory_analysis | A |  |
| `celltypist` | CellTypist | pip | `spatial-explorer` | `main` | — | cell_type_annotation | A |  |
| `commot` | COMMOT | pip | `spatial-explorer` | `main` | — | cell_communication | B |  |
| `cytospace` | CytoSPACE | github | `spatial-explorer` | `main` | — | deconvolution | C |  |
| `decoupler` | decoupler | pip | `spatial-explorer` | `main` | — | regulatory_analysis | A |  |
| `deeplinc` | DeepLinc | vendored | `spatial-explorer` | `main` | — | gene_network | C | ✓ |
| `dictys` | Dictys | pip | `spatial-explorer` | `main` | — | gene_network | B |  |
| `ficture` | FICTURE | pip | `spatial-explorer` | `main` | — | deep_learning | B | ✓ |
| `fm_conch_v1_5` | CONCH v1.5 | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_h_optimus_0` | H-Optimus-0 | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_hibou_l` | Hibou-L | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_lazyslide` | LazySlide | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_loki` | Loki (OmiCLIP) | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_plip` | PLIP | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_titan` | TITAN | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_uni2h` | UNI2-h | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_virchow2` | Virchow2 | local_weights | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `graphst` | GraphST | pip | `spatial-explorer` | `main` | `baselines/runners/graphst_runner.py` | spatial_domain_detection | B | ✓ |
| `gseapy` | GSEApy | pip | `spatial-explorer` | `main` | — | enrichment_analysis | A |  |
| `harmonypy` | harmonypy | pip | `spatial-explorer` | `main` | — | batch_correction | B |  |
| `hotspotsc` | HotSpot | pip | `spatial-explorer` | `main` | — | svg_detection | B |  |
| `infercnvpy` | infercnvpy | pip | `spatial-explorer` | `main` | — | cnv_analysis | B |  |
| `instanseg` | InstanSeg | github | `spatial-explorer` | `main` | — | cell_segmentation | C |  |
| `instant` | InSTAnT | github | `spatial-explorer` | `main` | — | cell_communication | C |  |
| `liana` | LIANA+ | pip | `spatial-explorer` | `main` | — | cell_communication | A |  |
| `muon` | muon | pip | `spatial-explorer` | `main` | — | multi_omics | B |  |
| `mygene` | MyGene.info | pip | `spatial-explorer` | `main` | — | knowledge_database | B |  |
| `napari` | napari | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `nichepca` | NichePCA | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `novae` | Novae | pip | `spatial-explorer` | `main` | `baselines/runners/novae_runner.py` | spatial_domain_detection | A |  |
| `omnipath` | OmniPath | pip | `spatial-explorer` | `main` | — | knowledge_database | B |  |
| `paste_bio` | PASTE | pip | `spatial-explorer` | `main` | — | spatial_alignment | B |  |
| `proseg` | Proseg | rust_cargo | `spatial-explorer` | `main` | — | cell_segmentation | B |  |
| `pyscenic` | pySCENIC | pip | `spatial-explorer` | `main` | — | gene_network | B |  |
| `scanorama` | Scanorama | pip | `spatial-explorer` | `main` | — | batch_correction | B |  |
| `scanpy` | Scanpy | pip | `spatial-explorer` | `main` | — | core_framework | A |  |
| `scfates` | scFates | pip | `spatial-explorer` | `main` | — | trajectory_analysis | B |  |
| `scrublet` | Scrublet | pip | `spatial-explorer` | `main` | — | quality_control | B |  |
| `scvelo` | scVelo | pip | `spatial-explorer` | `main` | — | trajectory_analysis | A |  |
| `scvi_tools` | scvi-tools | pip | `spatial-explorer` | `main` | — | deep_learning | B | ✓ |
| `semanticscholar` | Semantic Scholar API | pip | `spatial-explorer` | `main` | — | literature_search | B |  |
| `sepal` | Sepal | pip | `spatial-explorer` | `main` | — | svg_detection | B |  |
| `somde` | SOMDE | pip | `spatial-explorer` | `main` | — | svg_detection | B |  |
| `sopa` | sopa | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `spagcn` | SpaGCN | pip | `spatial-explorer` | `main` | — | spatial_domain_detection | A |  |
| `spage` | SpaGE | vendored | `spatial-explorer` | `main` | — | imputation | C |  |
| `spatialdata` | SpatialData | pip | `spatial-explorer` | `main` | — | core_framework | A |  |
| `spatialdata_plot` | spatialdata-plot | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `spatialde` | SpatialDE | pip | `spatial-explorer` | `main` | — | svg_detection | A |  |
| `spatialdm` | SpatialDM | pip | `spatial-explorer` | `main` | — | cell_communication | B |  |
| `squidpy` | Squidpy | pip | `spatial-explorer` | `main` | — | spatial_statistics | A |  |
| `stagate` | STAGATE_pyG | pip | `spatial-explorer` | `main` | `baselines/runners/stagate_runner.py` | spatial_domain_detection | B | ✓ |
| `stalign` | STalign | github | `spatial-explorer` | `main` | — | spatial_alignment | B |  |
| `stardist` | StarDist | pip | `spatial-explorer` | `main` | — | cell_segmentation | B |  |
| `stlearn` | stlearn | pip | `spatial-explorer` | `main` | — | spatial_domain_detection | B |  |
| `tangram` | Tangram | pip | `spatial-explorer` | `main` | — | deconvolution | A |  |
| `mender` | MENDER | github | `mender_env` | `mender` | `baselines/runners/mender_runner.py` | spatial_domain_detection | C |  |
| `deepst` | DeepST | vendored | `modern_pyg` | `modern_pyg` | `baselines/runners/deepst_runner.py` | spatial_domain_detection | C | ✓ |
| `sedr` | SEDR | github | `modern_pyg` | `modern_pyg` | `baselines/runners/sedr_runner.py` | spatial_domain_detection | C | ✓ |
| `staligner` | STAligner | github | `modern_pyg` | `modern_pyg` | `baselines/runners/staligner_runner.py` | batch_correction | C | ✓ |
| `api_10x_datasets` | 10X DATASETS | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_allen` | Allen Brain Atlas API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_biorxiv` | BIORXIV | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_cellmarker_v2` | CELLMARKER V2 | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_cellxgene_census` | CELLXGENE CENSUS | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_ensembl` | ENSEMBL | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_europepmc` | Europe PMC API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_gtex` | GTEx API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_hca` | HCA | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_hpa` | Human Protein Atlas API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_kegg` | KEGG API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_ols` | OLS | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_omim` | OMIM | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_open_targets` | OPEN TARGETS | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_openalex` | OPENALEX | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_panglaodb` | PanglaoDB API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_pdb` | PDB | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_pubchem` | PubChem API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_reactome` | Reactome API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_scatlas` | SCATLAS | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_scea` | SCEA | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_sctype` | SCTYPE | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_single_cell_portal` | SINGLE CELL PORTAL | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_spatialdb` | SPATIALDB | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_stellaris` | STELLARIS | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_string` | STRING API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_tabula` | Tabula Sapiens API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_tcga` | TCGA | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_tcia` | TCIA | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_uniprot` | UniProt API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `api_wikipathways` | WikiPathways API | api | `n/a (HTTP)` | `n/a` | — | rest_api | B |  |
| `nicheformer` | Nicheformer | pip | `nicheformer_env` | `nicheformer` | `baselines/runners/nicheformer_runner.py` | spatial_domain_detection | A | ✓ |
| `bayesspace` | BayesSpace | R_bioconductor | `r_spatial` | `r_spatial` | `baselines/runners/bayesspace.R` | spatial_domain_detection | A |  |
| `card` | CARD | R_github | `r_spatial` | `r_spatial` | — | deconvolution | A |  |
| `cellchat` | CellChat | R_github | `r_spatial` | `r_spatial` | — | cell_communication | B |  |
| `clusterprofiler` | clusterProfiler | R_bioconductor | `r_spatial` | `r_spatial` | — | enrichment_analysis | A |  |
| `copykat` | CopyKAT | R_github | `r_spatial` | `r_spatial` | — | cnv_analysis | A |  |
| `dropletutils` | DropletUtils | R_bioconductor | `r_spatial` | `r_spatial` | — | quality_control | A |  |
| `giotto` | Giotto Suite | R_github | `r_spatial` | `r_spatial` | — | core_framework | A |  |
| `mistyr` | MISTy | R_bioconductor | `r_spatial` | `r_spatial` | — | spatial_interaction | A |  |
| `monocle3` | Monocle 3 | R_github | `r_spatial` | `r_spatial` | — | trajectory_analysis | A |  |
| `nichenetr` | nichenetr | R_github | `r_spatial` | `r_spatial` | — | cell_communication | A |  |
| `numbat` | numbat | R_github | `r_spatial` | `r_spatial` | — | cnv_analysis | A |  |
| `precast` | PRECAST | R_github | `r_spatial` | `r_spatial` | `baselines/runners/precast.R` | spatial_domain_detection | A |  |
| `rctd` | RCTD (spacexr) | R_github | `r_spatial` | `r_spatial` | — | deconvolution | B |  |
| `rliger` | LIGER | R_cran | `r_spatial` | `r_spatial` | — | batch_correction | A |  |
| `scdblfinder` | scDblFinder | R_bioconductor | `r_spatial` | `r_spatial` | — | quality_control | A |  |
| `scevan` | SCEVAN | R_github | `r_spatial` | `r_spatial` | — | cnv_analysis | A |  |
| `singlecelltk` | singleCellTK | R_bioconductor | `r_spatial` | `r_spatial` | — | quality_control | A |  |
| `singler` | SingleR | R_bioconductor | `r_spatial` | `r_spatial` | — | cell_type_annotation | A |  |
| `slingshot` | Slingshot | R_bioconductor | `r_spatial` | `r_spatial` | — | trajectory_analysis | A |  |
| `soupx` | SoupX | R_cran | `r_spatial` | `r_spatial` | — | quality_control | A |  |
| `spacedeconv` | spacedeconv | R_github | `r_spatial` | `r_spatial` | — | deconvolution | A |  |
| `spark` | SPARK / SPARK-X | R_github | `r_spatial` | `r_spatial` | — | svg_detection | A |  |
| `spatialpca` | SpatialPCA | R_github | `r_spatial` | `r_spatial` | `baselines/runners/spatialpca.R` | spatial_domain_detection | A |  |
| `stdeconvolve` | STdeconvolve | R_bioconductor | `r_spatial` | `r_spatial` | — | deconvolution | A |  |
| `scenicplus` | SCENIC+ | isolated_uv_venv | `scenicplus_env` | `scenicplus` | — | regulatory_analysis | A |  |
