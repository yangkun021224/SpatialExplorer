# Full Tool Smoke Classification

Generated: 2026-06-08

Scope: `scripts/smoke_test_all_tools.py` with all install methods. This is connectivity/import/resource smoke, not real-data metric validation.

## Summary

Total tested: 140

| Status | Count |
|---|---:|
| PASS | 93 |
| SKIP | 46 |
| FAIL | 1 |

## By Install Method

| Method | PASS | SKIP | FAIL |
|---|---:|---:|---:|
| api | 26 | 4 | 1 |
| conda | 0 | 4 | 0 |
| github | 8 | 13 | 0 |
| isolated_uv_venv | 1 | 1 | 0 |
| pip | 52 | 0 | 0 |
| source | 0 | 24 | 0 |
| vendored | 6 | 0 | 0 |

## By Function Category

| Category | PASS | SKIP | FAIL |
|---|---:|---:|---:|
| batch_correction | 4 | 1 | 0 |
| cell_communication | 5 | 2 | 0 |
| cell_segmentation | 3 | 3 | 0 |
| cell_type_annotation | 1 | 1 | 0 |
| cnv_analysis | 1 | 3 | 0 |
| core_framework | 3 | 1 | 0 |
| deconvolution | 3 | 4 | 0 |
| deep_learning | 4 | 0 | 0 |
| enrichment_analysis | 1 | 1 | 0 |
| gene_network | 3 | 2 | 0 |
| imputation | 1 | 0 | 0 |
| knowledge_database | 2 | 0 | 0 |
| literature_search | 2 | 0 | 0 |
| multi_omics | 1 | 0 | 0 |
| quality_control | 2 | 4 | 0 |
| regulatory_analysis | 2 | 0 | 0 |
| rest_api | 26 | 4 | 1 |
| spatial_alignment | 2 | 0 | 0 |
| spatial_domain_detection | 14 | 7 | 0 |
| spatial_interaction | 0 | 1 | 0 |
| spatial_statistics | 1 | 0 | 0 |
| svg_detection | 4 | 1 | 0 |
| trajectory_analysis | 3 | 2 | 0 |
| visualization | 4 | 0 | 0 |
| wsi_analysis | 1 | 9 | 0 |

## FAIL Tools

| Tool | Category | Method | Note |
|---|---|---|---|
| `api_pubchem` | rest_api | api | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |

## SKIP Tools

| Tool | Category | Method | Note |
|---|---|---|---|
| `rliger` | batch_correction | source | unknown method: source |
| `cellchat` | cell_communication | github | no import_statement |
| `nichenetr` | cell_communication | github | no import_statement |
| `baysor` | cell_segmentation | source | unknown method: source |
| `mesmer` | cell_segmentation | source | unknown method: source |
| `proseg` | cell_segmentation | source | unknown method: source |
| `singler` | cell_type_annotation | source | unknown method: source |
| `copykat` | cnv_analysis | github | no import_statement |
| `numbat` | cnv_analysis | github | no import_statement |
| `scevan` | cnv_analysis | github | no import_statement |
| `giotto` | core_framework | github | no import_statement |
| `card` | deconvolution | github | no import_statement |
| `rctd` | deconvolution | github | no import_statement |
| `spacedeconv` | deconvolution | github | no import_statement |
| `stdeconvolve` | deconvolution | source | unknown method: source |
| `clusterprofiler` | enrichment_analysis | source | unknown method: source |
| `scripro` | gene_network | isolated_uv_venv | isolated env not provisioned: scripro_env (deferred) |
| `celloracle` | gene_network | source | unknown method: source |
| `dropletutils` | quality_control | source | unknown method: source |
| `scdblfinder` | quality_control | source | unknown method: source |
| `singlecelltk` | quality_control | source | unknown method: source |
| `soupx` | quality_control | source | unknown method: source |
| `api_cellxgene_census` | rest_api | api | geo-blocked from CN (re-test on unblocked network) |
| `api_reactome` | rest_api | api | geo-blocked from CN (re-test on unblocked network) |
| `api_tabula` | rest_api | api | geo-blocked from CN (re-test on unblocked network) |
| `api_tcia` | rest_api | api | geo-blocked from CN (re-test on unblocked network) |
| `adept` | spatial_domain_detection | conda | unknown method: conda |
| `bass` | spatial_domain_detection | conda | unknown method: conda |
| `spacel` | spatial_domain_detection | conda | unknown method: conda |
| `spatialmgcn` | spatial_domain_detection | conda | unknown method: conda |
| `precast` | spatial_domain_detection | github | no import_statement |
| `spatialpca` | spatial_domain_detection | github | no import_statement |
| `bayesspace` | spatial_domain_detection | source | unknown method: source |
| `mistyr` | spatial_interaction | source | unknown method: source |
| `spark` | svg_detection | github | no import_statement |
| `monocle3` | trajectory_analysis | github | no import_statement |
| `slingshot` | trajectory_analysis | source | unknown method: source |
| `fm_conch_v1_5` | wsi_analysis | source | unknown method: source |
| `fm_h_optimus_0` | wsi_analysis | source | unknown method: source |
| `fm_hibou_l` | wsi_analysis | source | unknown method: source |
| `fm_lazyslide` | wsi_analysis | source | unknown method: source |
| `fm_loki` | wsi_analysis | source | unknown method: source |
| `fm_plip` | wsi_analysis | source | unknown method: source |
| `fm_titan` | wsi_analysis | source | unknown method: source |
| `fm_uni2h` | wsi_analysis | source | unknown method: source |
| `fm_virchow2` | wsi_analysis | source | unknown method: source |

## PASS Tools

| Tool | Category | Method | Note |
|---|---|---|---|
| `staligner` | batch_correction | github | import/connectivity/resource check passed |
| `bbknn` | batch_correction | pip | import/connectivity/resource check passed |
| `harmonypy` | batch_correction | pip | import/connectivity/resource check passed |
| `scanorama` | batch_correction | pip | import/connectivity/resource check passed |
| `instant` | cell_communication | github | import/connectivity/resource check passed |
| `cellphonedb` | cell_communication | pip | import/connectivity/resource check passed |
| `commot` | cell_communication | pip | import/connectivity/resource check passed |
| `liana` | cell_communication | pip | import/connectivity/resource check passed |
| `spatialdm` | cell_communication | pip | import/connectivity/resource check passed |
| `instanseg` | cell_segmentation | github | import/connectivity/resource check passed |
| `cellpose` | cell_segmentation | pip | import/connectivity/resource check passed |
| `stardist` | cell_segmentation | pip | import/connectivity/resource check passed |
| `celltypist` | cell_type_annotation | pip | import/connectivity/resource check passed |
| `infercnvpy` | cnv_analysis | pip | import/connectivity/resource check passed |
| `anndata` | core_framework | pip | import/connectivity/resource check passed |
| `scanpy` | core_framework | pip | import/connectivity/resource check passed |
| `spatialdata` | core_framework | pip | import/connectivity/resource check passed |
| `cytospace` | deconvolution | github | import/connectivity/resource check passed |
| `cell2location` | deconvolution | pip | import/connectivity/resource check passed |
| `tangram` | deconvolution | pip | import/connectivity/resource check passed |
| `cellcharter` | deep_learning | pip | import/connectivity/resource check passed |
| `ficture` | deep_learning | pip | import/connectivity/resource check passed |
| `scvi_tools` | deep_learning | pip | import/connectivity/resource check passed |
| `cellnest` | deep_learning | vendored | import/connectivity/resource check passed |
| `gseapy` | enrichment_analysis | pip | import/connectivity/resource check passed |
| `dictys` | gene_network | pip | import/connectivity/resource check passed |
| `pyscenic` | gene_network | pip | import/connectivity/resource check passed |
| `deeplinc` | gene_network | vendored | import/connectivity/resource check passed |
| `spage` | imputation | vendored | import/connectivity/resource check passed |
| `mygene` | knowledge_database | pip | import/connectivity/resource check passed |
| `omnipath` | knowledge_database | pip | import/connectivity/resource check passed |
| `biopython` | literature_search | pip | import/connectivity/resource check passed |
| `semanticscholar` | literature_search | pip | import/connectivity/resource check passed |
| `muon` | multi_omics | pip | import/connectivity/resource check passed |
| `cellbender` | quality_control | pip | import/connectivity/resource check passed |
| `scrublet` | quality_control | pip | import/connectivity/resource check passed |
| `scenicplus` | regulatory_analysis | isolated_uv_venv | import/connectivity/resource check passed |
| `decoupler` | regulatory_analysis | pip | import/connectivity/resource check passed |
| `api_10x_datasets` | rest_api | api | import/connectivity/resource check passed |
| `api_allen` | rest_api | api | import/connectivity/resource check passed |
| `api_biorxiv` | rest_api | api | import/connectivity/resource check passed |
| `api_cellmarker_v2` | rest_api | api | import/connectivity/resource check passed |
| `api_ensembl` | rest_api | api | import/connectivity/resource check passed |
| `api_europepmc` | rest_api | api | import/connectivity/resource check passed |
| `api_gtex` | rest_api | api | import/connectivity/resource check passed |
| `api_hca` | rest_api | api | import/connectivity/resource check passed |
| `api_hpa` | rest_api | api | import/connectivity/resource check passed |
| `api_kegg` | rest_api | api | import/connectivity/resource check passed |
| `api_ols` | rest_api | api | import/connectivity/resource check passed |
| `api_omim` | rest_api | api | import/connectivity/resource check passed |
| `api_open_targets` | rest_api | api | import/connectivity/resource check passed |
| `api_openalex` | rest_api | api | import/connectivity/resource check passed |
| `api_panglaodb` | rest_api | api | import/connectivity/resource check passed |
| `api_pdb` | rest_api | api | import/connectivity/resource check passed |
| `api_scatlas` | rest_api | api | import/connectivity/resource check passed |
| `api_scea` | rest_api | api | import/connectivity/resource check passed |
| `api_sctype` | rest_api | api | import/connectivity/resource check passed |
| `api_single_cell_portal` | rest_api | api | import/connectivity/resource check passed |
| `api_spatialdb` | rest_api | api | SSL cert issue, host reachable |
| `api_stellaris` | rest_api | api | SSL cert issue, host reachable |
| `api_string` | rest_api | api | import/connectivity/resource check passed |
| `api_tcga` | rest_api | api | import/connectivity/resource check passed |
| `api_uniprot` | rest_api | api | import/connectivity/resource check passed |
| `api_wikipathways` | rest_api | api | import/connectivity/resource check passed |
| `stalign` | spatial_alignment | github | import/connectivity/resource check passed |
| `paste_bio` | spatial_alignment | pip | import/connectivity/resource check passed |
| `bayestme` | spatial_domain_detection | github | import/connectivity/resource check passed |
| `mender` | spatial_domain_detection | github | import/connectivity/resource check passed |
| `sedr` | spatial_domain_detection | github | import/connectivity/resource check passed |
| `banksy` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `graphst` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `nicheformer` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `novae` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `spaceflow` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `spagcn` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `stagate` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `stlearn` | spatial_domain_detection | pip | import/connectivity/resource check passed |
| `ccst` | spatial_domain_detection | vendored | import/connectivity/resource check passed |
| `const` | spatial_domain_detection | vendored | import/connectivity/resource check passed |
| `deepst` | spatial_domain_detection | vendored | import/connectivity/resource check passed |
| `squidpy` | spatial_statistics | pip | import/connectivity/resource check passed |
| `hotspotsc` | svg_detection | pip | import/connectivity/resource check passed |
| `sepal` | svg_detection | pip | import/connectivity/resource check passed |
| `somde` | svg_detection | pip | import/connectivity/resource check passed |
| `spatialde` | svg_detection | pip | import/connectivity/resource check passed |
| `cellrank` | trajectory_analysis | pip | import/connectivity/resource check passed |
| `scfates` | trajectory_analysis | pip | import/connectivity/resource check passed |
| `scvelo` | trajectory_analysis | pip | import/connectivity/resource check passed |
| `napari` | visualization | pip | import/connectivity/resource check passed |
| `nichepca` | visualization | pip | import/connectivity/resource check passed |
| `sopa` | visualization | pip | import/connectivity/resource check passed |
| `spatialdata_plot` | visualization | pip | import/connectivity/resource check passed |
| `bento` | wsi_analysis | pip | import/connectivity/resource check passed |
