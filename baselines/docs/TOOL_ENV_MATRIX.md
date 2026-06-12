# Tool → Env → Docker Image Matrix

Generated from `tools.json` (140 tools).
Single source of truth for which env/image runs each tool.

## Summary by Docker image

| Image | Tools | Has Runner |
|---|---:|---:|
| `cellcharter` | 1 | 1 |
| `celloracle` | 1 | 0 |
| `deepcell` | 1 | 0 |
| `legacy_pyg` | 3 | 3 |
| `main` | 97 | 7 |
| `mender` | 1 | 1 |
| `modern_pyg` | 3 | 3 |
| `n/a` | 31 | 0 |
| `nicheformer` | 1 | 1 |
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
| `scenicplus_env` | 1 |
| `spatial-explorer` | 97 |

## Per-tool detail

| Tool ID | Name | Method | Env | Image | Runner | Category | Tier | GPU |
|---|---|---|---|---|---|---|---|---|
| `cellcharter` | CellCharter | pip | `cellcharter_env` | `cellcharter` | `baselines/runners/cellcharter_runner.py` | deep_learning | B | ✓ |
| `celloracle` | CellOracle | source | `celloracle_env` | `celloracle` | — | gene_network | A |  |
| `mesmer` | Mesmer (DeepCell) | source | `deepcell_env` | `deepcell` | — | cell_segmentation | A | ✓ |
| `ccst` | CCST | vendored | `legacy_pyg` | `legacy_pyg` | `baselines/runners/ccst_runner.py` | spatial_domain_detection | C | ✓ |
| `const` | conST | vendored | `legacy_pyg` | `legacy_pyg` | `baselines/runners/const_runner.py` | spatial_domain_detection | C | ✓ |
| `spaceflow` | SpaceFlow | pip | `legacy_pyg` | `legacy_pyg` | `baselines/runners/spaceflow_runner.py` | spatial_domain_detection | C | ✓ |
| `adept` | ADEPT | conda | `spatial-explorer` | `main` | — | spatial_domain_detection | B |  |
| `anndata` | AnnData | pip | `spatial-explorer` | `main` | — | core_framework | A |  |
| `banksy` | BANKSY | pip | `spatial-explorer` | `main` | `baselines/runners/banksy_runner.py` | spatial_domain_detection | B |  |
| `bass` | BASS | conda | `spatial-explorer` | `main` | — | spatial_domain_detection | A |  |
| `bayesspace` | BayesSpace | source | `spatial-explorer` | `main` | `baselines/runners/bayesspace.R` | spatial_domain_detection | A |  |
| `bayestme` | BayesTME | github | `spatial-explorer` | `main` | — | spatial_domain_detection | C | ✓ |
| `baysor` | Baysor | source | `spatial-explorer` | `main` | — | cell_segmentation | A |  |
| `bbknn` | BBKNN | pip | `spatial-explorer` | `main` | — | batch_correction | B |  |
| `bento` | bento-tools | pip | `spatial-explorer` | `main` | — | wsi_analysis | B |  |
| `biopython` | Biopython (Entrez) | pip | `spatial-explorer` | `main` | — | literature_search | B |  |
| `card` | CARD | github | `spatial-explorer` | `main` | — | deconvolution | A |  |
| `cell2location` | Cell2location | pip | `spatial-explorer` | `main` | — | deconvolution | A | ✓ |
| `cellbender` | CellBender | pip | `spatial-explorer` | `main` | — | quality_control | B |  |
| `cellchat` | CellChat | github | `spatial-explorer` | `main` | — | cell_communication | B |  |
| `cellnest` | CellNEST | vendored | `spatial-explorer` | `main` | — | deep_learning | C | ✓ |
| `cellphonedb` | CellPhoneDB | pip | `spatial-explorer` | `main` | — | cell_communication | B |  |
| `cellpose` | Cellpose | pip | `spatial-explorer` | `main` | — | cell_segmentation | A | ✓ |
| `cellrank` | CellRank | pip | `spatial-explorer` | `main` | — | trajectory_analysis | A |  |
| `celltypist` | CellTypist | pip | `spatial-explorer` | `main` | — | cell_type_annotation | A |  |
| `clusterprofiler` | clusterProfiler | source | `spatial-explorer` | `main` | — | enrichment_analysis | A |  |
| `commot` | COMMOT | pip | `spatial-explorer` | `main` | — | cell_communication | B |  |
| `copykat` | CopyKAT | github | `spatial-explorer` | `main` | — | cnv_analysis | A |  |
| `cytospace` | CytoSPACE | github | `spatial-explorer` | `main` | — | deconvolution | C |  |
| `decoupler` | decoupler | pip | `spatial-explorer` | `main` | — | regulatory_analysis | A |  |
| `deeplinc` | DeepLinc | vendored | `spatial-explorer` | `main` | — | gene_network | C | ✓ |
| `dictys` | Dictys | pip | `spatial-explorer` | `main` | — | gene_network | B |  |
| `dropletutils` | DropletUtils | source | `spatial-explorer` | `main` | — | quality_control | A |  |
| `ficture` | FICTURE | pip | `spatial-explorer` | `main` | — | deep_learning | B | ✓ |
| `fm_conch_v1_5` | CONCH v1.5 | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_h_optimus_0` | H-Optimus-0 | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_hibou_l` | Hibou-L | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_lazyslide` | LazySlide | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_loki` | Loki (OmiCLIP) | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_plip` | PLIP | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_titan` | TITAN | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_uni2h` | UNI2-h | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `fm_virchow2` | Virchow2 | source | `spatial-explorer` | `main` | — | wsi_analysis | A | ✓ |
| `giotto` | Giotto Suite | github | `spatial-explorer` | `main` | — | core_framework | A |  |
| `graphst` | GraphST | pip | `spatial-explorer` | `main` | `baselines/runners/graphst_runner.py` | spatial_domain_detection | B | ✓ |
| `gseapy` | GSEApy | pip | `spatial-explorer` | `main` | — | enrichment_analysis | A |  |
| `harmonypy` | harmonypy | pip | `spatial-explorer` | `main` | — | batch_correction | B |  |
| `hotspotsc` | HotSpot | pip | `spatial-explorer` | `main` | — | svg_detection | B |  |
| `infercnvpy` | infercnvpy | pip | `spatial-explorer` | `main` | — | cnv_analysis | B |  |
| `instanseg` | InstanSeg | github | `spatial-explorer` | `main` | — | cell_segmentation | C |  |
| `instant` | InSTAnT | github | `spatial-explorer` | `main` | — | cell_communication | C |  |
| `liana` | LIANA+ | pip | `spatial-explorer` | `main` | — | cell_communication | A |  |
| `mistyr` | MISTy | source | `spatial-explorer` | `main` | — | spatial_interaction | A |  |
| `monocle3` | Monocle 3 | github | `spatial-explorer` | `main` | — | trajectory_analysis | A |  |
| `muon` | muon | pip | `spatial-explorer` | `main` | — | multi_omics | B |  |
| `mygene` | MyGene.info | pip | `spatial-explorer` | `main` | — | knowledge_database | B |  |
| `napari` | napari | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `nichenetr` | nichenetr | github | `spatial-explorer` | `main` | — | cell_communication | A |  |
| `nichepca` | NichePCA | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `novae` | Novae | pip | `spatial-explorer` | `main` | `baselines/runners/novae_runner.py` | spatial_domain_detection | A |  |
| `numbat` | numbat | github | `spatial-explorer` | `main` | — | cnv_analysis | A |  |
| `omnipath` | OmniPath | pip | `spatial-explorer` | `main` | — | knowledge_database | B |  |
| `paste_bio` | PASTE | pip | `spatial-explorer` | `main` | — | spatial_alignment | B |  |
| `precast` | PRECAST | github | `spatial-explorer` | `main` | `baselines/runners/precast.R` | spatial_domain_detection | A |  |
| `proseg` | Proseg | source | `spatial-explorer` | `main` | — | cell_segmentation | B |  |
| `pyscenic` | pySCENIC | pip | `spatial-explorer` | `main` | — | gene_network | B |  |
| `rctd` | RCTD (spacexr) | github | `spatial-explorer` | `main` | — | deconvolution | B |  |
| `rliger` | LIGER | source | `spatial-explorer` | `main` | — | batch_correction | A |  |
| `scanorama` | Scanorama | pip | `spatial-explorer` | `main` | — | batch_correction | B |  |
| `scanpy` | Scanpy | pip | `spatial-explorer` | `main` | — | core_framework | A |  |
| `scdblfinder` | scDblFinder | source | `spatial-explorer` | `main` | — | quality_control | A |  |
| `scevan` | SCEVAN | github | `spatial-explorer` | `main` | — | cnv_analysis | A |  |
| `scfates` | scFates | pip | `spatial-explorer` | `main` | — | trajectory_analysis | B |  |
| `scripro` | SCRIPro | isolated_uv_venv | `spatial-explorer` | `main` | — | gene_network | A |  |
| `scrublet` | Scrublet | pip | `spatial-explorer` | `main` | — | quality_control | B |  |
| `scvelo` | scVelo | pip | `spatial-explorer` | `main` | — | trajectory_analysis | A |  |
| `scvi_tools` | scvi-tools | pip | `spatial-explorer` | `main` | — | deep_learning | B | ✓ |
| `semanticscholar` | Semantic Scholar API | pip | `spatial-explorer` | `main` | — | literature_search | B |  |
| `sepal` | Sepal | pip | `spatial-explorer` | `main` | — | svg_detection | B |  |
| `singlecelltk` | singleCellTK | source | `spatial-explorer` | `main` | — | quality_control | A |  |
| `singler` | SingleR | source | `spatial-explorer` | `main` | — | cell_type_annotation | A |  |
| `slingshot` | Slingshot | source | `spatial-explorer` | `main` | — | trajectory_analysis | A |  |
| `somde` | SOMDE | pip | `spatial-explorer` | `main` | — | svg_detection | B |  |
| `sopa` | sopa | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `soupx` | SoupX | source | `spatial-explorer` | `main` | — | quality_control | A |  |
| `spacedeconv` | spacedeconv | github | `spatial-explorer` | `main` | — | deconvolution | A |  |
| `spacel` | SPACEL-Splane | conda | `spatial-explorer` | `main` | — | spatial_domain_detection | B |  |
| `spagcn` | SpaGCN | pip | `spatial-explorer` | `main` | — | spatial_domain_detection | A |  |
| `spage` | SpaGE | vendored | `spatial-explorer` | `main` | — | imputation | C |  |
| `spark` | SPARK / SPARK-X | github | `spatial-explorer` | `main` | — | svg_detection | A |  |
| `spatialdata` | SpatialData | pip | `spatial-explorer` | `main` | — | core_framework | A |  |
| `spatialdata_plot` | spatialdata-plot | pip | `spatial-explorer` | `main` | — | visualization | B |  |
| `spatialde` | SpatialDE | pip | `spatial-explorer` | `main` | — | svg_detection | A |  |
| `spatialdm` | SpatialDM | pip | `spatial-explorer` | `main` | — | cell_communication | B |  |
| `spatialmgcn` | Spatial-MGCN | conda | `spatial-explorer` | `main` | — | spatial_domain_detection | C |  |
| `spatialpca` | SpatialPCA | github | `spatial-explorer` | `main` | `baselines/runners/spatialpca.R` | spatial_domain_detection | A |  |
| `squidpy` | Squidpy | pip | `spatial-explorer` | `main` | — | spatial_statistics | A |  |
| `stagate` | STAGATE_pyG | pip | `spatial-explorer` | `main` | `baselines/runners/stagate_runner.py` | spatial_domain_detection | B | ✓ |
| `stalign` | STalign | github | `spatial-explorer` | `main` | — | spatial_alignment | B |  |
| `stardist` | StarDist | pip | `spatial-explorer` | `main` | — | cell_segmentation | B |  |
| `stdeconvolve` | STdeconvolve | source | `spatial-explorer` | `main` | — | deconvolution | A |  |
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
| `scenicplus` | SCENIC+ | isolated_uv_venv | `scenicplus_env` | `scenicplus` | — | regulatory_analysis | A |  |
