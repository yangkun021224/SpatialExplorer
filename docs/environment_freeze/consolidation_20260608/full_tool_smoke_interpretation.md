# Full Tool Smoke Interpretation

Generated: 2026-06-08

This file interprets the all-method smoke result. SKIP does not automatically mean the tool is unusable; many SKIPs are unsupported smoke methods or registry entries without simple import statements.

## FAIL_network_or_environment

| Tool | Category | Method | Status | Interpretation |
|---|---|---|---|---|
| `api_pubchem` | rest_api | api | FAIL | network/API failure, not local environment package failure unless reproducible on unblocked network |

## PASS_connectivity_import_resource

| Tool | Category | Method | Status | Interpretation |
|---|---|---|---|---|
| `api_10x_datasets` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_allen` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_biorxiv` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_cellmarker_v2` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_ensembl` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_europepmc` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_gtex` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_hca` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_hpa` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_kegg` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_ols` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_omim` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_open_targets` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_openalex` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_panglaodb` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_pdb` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_scatlas` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_scea` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_sctype` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_single_cell_portal` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_spatialdb` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_stellaris` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_string` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_tcga` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_uniprot` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `api_wikipathways` | rest_api | api | PASS | connectivity/import/resource smoke passed |
| `staligner` | batch_correction | github | PASS | connectivity/import/resource smoke passed |
| `instant` | cell_communication | github | PASS | connectivity/import/resource smoke passed |
| `instanseg` | cell_segmentation | github | PASS | connectivity/import/resource smoke passed |
| `cytospace` | deconvolution | github | PASS | connectivity/import/resource smoke passed |
| `stalign` | spatial_alignment | github | PASS | connectivity/import/resource smoke passed |
| `bayestme` | spatial_domain_detection | github | PASS | connectivity/import/resource smoke passed |
| `mender` | spatial_domain_detection | github | PASS | connectivity/import/resource smoke passed |
| `sedr` | spatial_domain_detection | github | PASS | connectivity/import/resource smoke passed |
| `scenicplus` | regulatory_analysis | isolated_uv_venv | PASS | connectivity/import/resource smoke passed; supplemental=ready_by_full_smoke_and_heavy_grn_probe: isolated_uv_venv smoke PASS; heavy_grn_probe status ready |
| `bbknn` | batch_correction | pip | PASS | connectivity/import/resource smoke passed |
| `harmonypy` | batch_correction | pip | PASS | connectivity/import/resource smoke passed |
| `scanorama` | batch_correction | pip | PASS | connectivity/import/resource smoke passed |
| `cellphonedb` | cell_communication | pip | PASS | connectivity/import/resource smoke passed |
| `commot` | cell_communication | pip | PASS | connectivity/import/resource smoke passed |
| `liana` | cell_communication | pip | PASS | connectivity/import/resource smoke passed |
| `spatialdm` | cell_communication | pip | PASS | connectivity/import/resource smoke passed |
| `cellpose` | cell_segmentation | pip | PASS | connectivity/import/resource smoke passed |
| `stardist` | cell_segmentation | pip | PASS | connectivity/import/resource smoke passed |
| `celltypist` | cell_type_annotation | pip | PASS | connectivity/import/resource smoke passed |
| `infercnvpy` | cnv_analysis | pip | PASS | connectivity/import/resource smoke passed |
| `anndata` | core_framework | pip | PASS | connectivity/import/resource smoke passed |
| `scanpy` | core_framework | pip | PASS | connectivity/import/resource smoke passed |
| `spatialdata` | core_framework | pip | PASS | connectivity/import/resource smoke passed |
| `cell2location` | deconvolution | pip | PASS | connectivity/import/resource smoke passed |
| `tangram` | deconvolution | pip | PASS | connectivity/import/resource smoke passed |
| `cellcharter` | deep_learning | pip | PASS | connectivity/import/resource smoke passed |
| `ficture` | deep_learning | pip | PASS | connectivity/import/resource smoke passed |
| `scvi_tools` | deep_learning | pip | PASS | connectivity/import/resource smoke passed |
| `gseapy` | enrichment_analysis | pip | PASS | connectivity/import/resource smoke passed |
| `dictys` | gene_network | pip | PASS | connectivity/import/resource smoke passed |
| `pyscenic` | gene_network | pip | PASS | connectivity/import/resource smoke passed |
| `mygene` | knowledge_database | pip | PASS | connectivity/import/resource smoke passed |
| `omnipath` | knowledge_database | pip | PASS | connectivity/import/resource smoke passed |
| `biopython` | literature_search | pip | PASS | connectivity/import/resource smoke passed |
| `semanticscholar` | literature_search | pip | PASS | connectivity/import/resource smoke passed |
| `muon` | multi_omics | pip | PASS | connectivity/import/resource smoke passed |
| `cellbender` | quality_control | pip | PASS | connectivity/import/resource smoke passed; supplemental=ready_in_main_env: Main spatial-explorer env imports cellbender; invalid cellbender-qc side env was quarantined |
| `scrublet` | quality_control | pip | PASS | connectivity/import/resource smoke passed |
| `decoupler` | regulatory_analysis | pip | PASS | connectivity/import/resource smoke passed |
| `paste_bio` | spatial_alignment | pip | PASS | connectivity/import/resource smoke passed |
| `banksy` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `graphst` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `nicheformer` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `novae` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `spaceflow` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `spagcn` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `stagate` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `stlearn` | spatial_domain_detection | pip | PASS | connectivity/import/resource smoke passed |
| `squidpy` | spatial_statistics | pip | PASS | connectivity/import/resource smoke passed |
| `hotspotsc` | svg_detection | pip | PASS | connectivity/import/resource smoke passed |
| `sepal` | svg_detection | pip | PASS | connectivity/import/resource smoke passed |
| `somde` | svg_detection | pip | PASS | connectivity/import/resource smoke passed |
| `spatialde` | svg_detection | pip | PASS | connectivity/import/resource smoke passed |
| `cellrank` | trajectory_analysis | pip | PASS | connectivity/import/resource smoke passed |
| `scfates` | trajectory_analysis | pip | PASS | connectivity/import/resource smoke passed |
| `scvelo` | trajectory_analysis | pip | PASS | connectivity/import/resource smoke passed |
| `napari` | visualization | pip | PASS | connectivity/import/resource smoke passed |
| `nichepca` | visualization | pip | PASS | connectivity/import/resource smoke passed |
| `sopa` | visualization | pip | PASS | connectivity/import/resource smoke passed |
| `spatialdata_plot` | visualization | pip | PASS | connectivity/import/resource smoke passed |
| `bento` | wsi_analysis | pip | PASS | connectivity/import/resource smoke passed |
| `cellnest` | deep_learning | vendored | PASS | connectivity/import/resource smoke passed |
| `deeplinc` | gene_network | vendored | PASS | connectivity/import/resource smoke passed |
| `spage` | imputation | vendored | PASS | connectivity/import/resource smoke passed |
| `ccst` | spatial_domain_detection | vendored | PASS | connectivity/import/resource smoke passed |
| `const` | spatial_domain_detection | vendored | PASS | connectivity/import/resource smoke passed |
| `deepst` | spatial_domain_detection | vendored | PASS | connectivity/import/resource smoke passed |

## SKIP_conda_method_not_supported_by_smoke

| Tool | Category | Method | Status | Interpretation |
|---|---|---|---|---|
| `adept` | spatial_domain_detection | conda | SKIP | smoke script does not implement conda-method check; requires runner/env-specific smoke |
| `bass` | spatial_domain_detection | conda | SKIP | smoke script does not implement conda-method check; requires runner/env-specific smoke |
| `spacel` | spatial_domain_detection | conda | SKIP | smoke script does not implement conda-method check; requires runner/env-specific smoke |
| `spatialmgcn` | spatial_domain_detection | conda | SKIP | smoke script does not implement conda-method check; requires runner/env-specific smoke |

## SKIP_geo_blocked_api

| Tool | Category | Method | Status | Interpretation |
|---|---|---|---|---|
| `api_cellxgene_census` | rest_api | api | SKIP | network/geography skip, not local environment failure |
| `api_reactome` | rest_api | api | SKIP | network/geography skip, not local environment failure |
| `api_tabula` | rest_api | api | SKIP | network/geography skip, not local environment failure |
| `api_tcia` | rest_api | api | SKIP | network/geography skip, not local environment failure |

## SKIP_isolated_env_registry_mismatch_or_deferred

| Tool | Category | Method | Status | Interpretation |
|---|---|---|---|---|
| `scripro` | gene_network | isolated_uv_venv | SKIP | registry env-id mismatch or deferred isolated env; check supplemental heavy probe; supplemental=bounded_ready_by_heavy_grn_probe: SCRIPro imports via .venvs/scripro_uv310 with source path; heavy_grn_probe status ready_bounded_rna_lisa_reference_stage |

## SKIP_no_simple_import_statement

| Tool | Category | Method | Status | Interpretation |
|---|---|---|---|---|
| `cellchat` | cell_communication | github | SKIP | registry has no simple import statement; not necessarily broken |
| `nichenetr` | cell_communication | github | SKIP | registry has no simple import statement; not necessarily broken |
| `copykat` | cnv_analysis | github | SKIP | registry has no simple import statement; not necessarily broken |
| `numbat` | cnv_analysis | github | SKIP | registry has no simple import statement; not necessarily broken |
| `scevan` | cnv_analysis | github | SKIP | registry has no simple import statement; not necessarily broken |
| `giotto` | core_framework | github | SKIP | registry has no simple import statement; not necessarily broken |
| `card` | deconvolution | github | SKIP | registry has no simple import statement; not necessarily broken |
| `rctd` | deconvolution | github | SKIP | registry has no simple import statement; not necessarily broken |
| `spacedeconv` | deconvolution | github | SKIP | registry has no simple import statement; not necessarily broken |
| `precast` | spatial_domain_detection | github | SKIP | registry has no simple import statement; not necessarily broken |
| `spatialpca` | spatial_domain_detection | github | SKIP | registry has no simple import statement; not necessarily broken |
| `spark` | svg_detection | github | SKIP | registry has no simple import statement; not necessarily broken |
| `monocle3` | trajectory_analysis | github | SKIP | registry has no simple import statement; not necessarily broken |

## SKIP_source_method_not_supported_by_smoke

| Tool | Category | Method | Status | Interpretation |
|---|---|---|---|---|
| `rliger` | batch_correction | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `baysor` | cell_segmentation | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `mesmer` | cell_segmentation | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `proseg` | cell_segmentation | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `singler` | cell_type_annotation | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `stdeconvolve` | deconvolution | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `clusterprofiler` | enrichment_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `celloracle` | gene_network | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `dropletutils` | quality_control | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `scdblfinder` | quality_control | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `singlecelltk` | quality_control | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `soupx` | quality_control | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `bayesspace` | spatial_domain_detection | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `mistyr` | spatial_interaction | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `slingshot` | trajectory_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_conch_v1_5` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_h_optimus_0` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_hibou_l` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_lazyslide` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_loki` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_plip` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_titan` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_uni2h` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
| `fm_virchow2` | wsi_analysis | source | SKIP | smoke script does not implement source-method check; consult Agent/contract evidence or tool-specific probe |
