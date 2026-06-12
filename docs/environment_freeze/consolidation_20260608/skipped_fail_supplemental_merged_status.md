# Supplemental Probe For Original SKIP/FAIL Tools

Generated: 2026-06-08

This report retests the 46 original `SKIP` tools plus the 1 original `FAIL` from the full all-method smoke. A `PASS` here means a fresh supplemental environment/connectivity probe succeeded after adding source/conda/R/API-specific probe routes.

## Summary

| Final class | Count |
|---|---:|
| PASS_SUPPLEMENTAL_SMOKE | 37 |
| FAIL_NATIVE_R_DEPENDENCY_ABI | 4 |
| AGENT_REALDATA_PASSED_BUT_CURRENT_ENV_IMPORT_FAILS | 3 |
| FAIL_NETWORK_OR_REMOTE_API_TIMEOUT | 1 |
| FAIL_R_PACKAGE_NOT_INSTALLED | 1 |
| FAIL_MISSING_EXTERNAL_RESOURCE_OR_INSTALL | 1 |

## By Category

| Category | PASS supplemental | Agent real-data passed but current env import fails | Remaining fail |
|---|---:|---:|---:|
| batch_correction | 0 | 0 | 1 |
| cell_communication | 1 | 0 | 1 |
| cell_segmentation | 3 | 0 | 0 |
| cell_type_annotation | 1 | 0 | 0 |
| cnv_analysis | 2 | 0 | 1 |
| core_framework | 1 | 0 | 0 |
| deconvolution | 3 | 0 | 1 |
| enrichment_analysis | 1 | 0 | 0 |
| gene_network | 2 | 0 | 0 |
| quality_control | 1 | 3 | 0 |
| rest_api | 4 | 0 | 1 |
| spatial_domain_detection | 7 | 0 | 0 |
| spatial_interaction | 1 | 0 | 0 |
| svg_detection | 1 | 0 | 0 |
| trajectory_analysis | 1 | 0 | 1 |
| wsi_analysis | 8 | 0 | 1 |

## Remaining Non-PASS Items

| Tool | Category | Class | Current reason | Agent evidence |
|---|---|---|---|---|
| `dropletutils` | quality_control | AGENT_REALDATA_PASSED_BUT_CURRENT_ENV_IMPORT_FAILS | 5: package ‘BiocGenerics’ was built under R version 4.6.0 / 6: package ‘S4Vectors’ was built under R version 4.6.0 / 7: package ‘IRanges’ was built under R version 4.6.0 / 8: package ‘Seqinfo’ was built under R version 4 | outputs/core7_realdata_rerun_full_20260608_1200/quality_control/dropletutils/agent_function_result_contract.v1.json |
| `scdblfinder` | quality_control | AGENT_REALDATA_PASSED_BUT_CURRENT_ENV_IMPORT_FAILS | 5: package ‘BiocGenerics’ was built under R version 4.6.0 / 6: package ‘S4Vectors’ was built under R version 4.6.0 / 7: package ‘IRanges’ was built under R version 4.6.0 / 8: package ‘Seqinfo’ was built under R version 4 | outputs/core7_realdata_rerun_full_20260608_1200/quality_control/scdblfinder/agent_function_result_contract.v1.json |
| `singlecelltk` | quality_control | AGENT_REALDATA_PASSED_BUT_CURRENT_ENV_IMPORT_FAILS | 4: package ‘BiocGenerics’ was built under R version 4.6.0 / 5: package ‘S4Vectors’ was built under R version 4.6.0 / 6: package ‘IRanges’ was built under R version 4.6.0 / 7: package ‘Seqinfo’ was built under R version 4 | outputs/core7_realdata_rerun_full_20260608_1200/quality_control/singlecelltk/agent_function_result_contract.v1.json |
| `fm_lazyslide` | wsi_analysis | FAIL_MISSING_EXTERNAL_RESOURCE_OR_INSTALL | missing: tools/LazySlide |  |
| `rliger` | batch_correction | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘rliger’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/libs/Rcpp.so': / /home/indulge/R/library/Rcpp/libs/Rcpp.so: und |  |
| `nichenetr` | cell_communication | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘nichenetr’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/libs/Rcpp.so': / /home/indulge/R/library/Rcpp/libs/Rcpp.so:  |  |
| `numbat` | cnv_analysis | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘numbat’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/libs/Rcpp.so': / /home/indulge/R/library/Rcpp/libs/Rcpp.so: und |  |
| `monocle3` | trajectory_analysis | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package ‘Biobase’ could not be loaded / In addition: Warning messages: / 1: package ‘Biobase’ was built under R version 4.6.0 / 2: package ‘BiocGenerics’ was built under R version 4.6.0 / Execution halted |  |
| `api_tcia` | rest_api | FAIL_NETWORK_OR_REMOTE_API_TIMEOUT | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |  |
| `spacedeconv` | deconvolution | FAIL_R_PACKAGE_NOT_INSTALLED | R package spacedeconv not installed in candidate R libraries |  |

## Per-Tool Detail

| Tool | Category | Original | Supplemental | Final class | Fresh evidence note | Agent evidence |
|---|---|---|---|---|---|---|
| `rliger` | batch_correction | SKIP | FAIL | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘rliger’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/lib |  |
| `cellchat` | cell_communication | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | CellChat | outputs/core7_realdata_rerun_full_20260608_1200/cell_communication/cellchat/agent_function_result_contract.v1.json |
| `nichenetr` | cell_communication | SKIP | FAIL | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘nichenetr’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/ |  |
| `baysor` | cell_segmentation | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | /home/indulge/.local/bin/baysor |  |
| `mesmer` | cell_segmentation | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | deepcell_env |  |
| `proseg` | cell_segmentation | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | /home/indulge/.cargo/bin/proseg |  |
| `singler` | cell_type_annotation | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | SingleR | outputs/core7_realdata_rerun_full_20260608_1200/cell_type_annotation/singler/agent_function_result_contract.v1.json |
| `copykat` | cnv_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | copykat |  |
| `numbat` | cnv_analysis | SKIP | FAIL | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘numbat’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/lib |  |
| `scevan` | cnv_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | SCEVAN |  |
| `giotto` | core_framework | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | Giotto |  |
| `card` | deconvolution | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | CARD | outputs/core7_realdata_rerun_full_20260608_1200/deconvolution/card/agent_function_result_contract.v1.json |
| `rctd` | deconvolution | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | spacexr | outputs/core7_realdata_rerun_full_20260608_1200/deconvolution/rctd/agent_function_result_contract.v1.json |
| `spacedeconv` | deconvolution | SKIP | FAIL | FAIL_R_PACKAGE_NOT_INSTALLED | R package spacedeconv not installed in candidate R libraries |  |
| `stdeconvolve` | deconvolution | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | STdeconvolve | outputs/core7_realdata_rerun_full_20260608_1200/deconvolution/stdeconvolve/agent_function_result_contract.v1.json |
| `clusterprofiler` | enrichment_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | clusterProfiler | outputs/core7_realdata_rerun_full_20260608_1200/pathway_enrichment/clusterprofiler/pathway_clusterprofiler_gsea_result.v1.json |
| `celloracle` | gene_network | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | celloracle_env | outputs/grn_agent_lightcheck_20260607_celloracle_fresh3/agent_function_result_contract.v1.json |
| `scripro` | gene_network | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | scripro_env | outputs/grn_agent_lightcheck_20260607_scripro_fresh_executable/agent_function_result_contract.v1.json |
| `dropletutils` | quality_control | SKIP | FAIL | AGENT_REALDATA_PASSED_BUT_CURRENT_ENV_IMPORT_FAILS | 5: package ‘BiocGenerics’ was built under R version 4.6.0 / 6: package ‘S4Vectors’ was built under R version 4.6.0 / 7: package ‘IRanges’ was built under R vers | outputs/core7_realdata_rerun_full_20260608_1200/quality_control/dropletutils/agent_function_result_contract.v1.json |
| `scdblfinder` | quality_control | SKIP | FAIL | AGENT_REALDATA_PASSED_BUT_CURRENT_ENV_IMPORT_FAILS | 5: package ‘BiocGenerics’ was built under R version 4.6.0 / 6: package ‘S4Vectors’ was built under R version 4.6.0 / 7: package ‘IRanges’ was built under R vers | outputs/core7_realdata_rerun_full_20260608_1200/quality_control/scdblfinder/agent_function_result_contract.v1.json |
| `singlecelltk` | quality_control | SKIP | FAIL | AGENT_REALDATA_PASSED_BUT_CURRENT_ENV_IMPORT_FAILS | 4: package ‘BiocGenerics’ was built under R version 4.6.0 / 5: package ‘S4Vectors’ was built under R version 4.6.0 / 6: package ‘IRanges’ was built under R vers | outputs/core7_realdata_rerun_full_20260608_1200/quality_control/singlecelltk/agent_function_result_contract.v1.json |
| `soupx` | quality_control | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | SoupX | outputs/core7_realdata_rerun_full_20260608_1200/quality_control/soupx/agent_function_result_contract.v1.json |
| `api_cellxgene_census` | rest_api | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | 200 |  |
| `api_pubchem` | rest_api | FAIL | PASS | PASS_SUPPLEMENTAL_SMOKE | 200 |  |
| `api_reactome` | rest_api | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | 405 |  |
| `api_tabula` | rest_api | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | 200 |  |
| `api_tcia` | rest_api | SKIP | FAIL | FAIL_NETWORK_OR_REMOTE_API_TIMEOUT | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |  |
| `adept` | spatial_domain_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | legacy_pyg | outputs/core7_realdata_rerun_full_20260608_1200/spatial_domain_detection/adept/agent_function_result_contract.v1.json |
| `bass` | spatial_domain_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | BASS | outputs/core7_realdata_rerun_full_20260608_1200/spatial_domain_detection/bass/agent_function_result_contract.v1.json |
| `bayesspace` | spatial_domain_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | BayesSpace | outputs/core7_realdata_rerun_full_20260608_1200/spatial_domain_detection/bayesspace/agent_function_result_contract.v1.json |
| `precast` | spatial_domain_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | PRECAST | outputs/core7_realdata_rerun_full_20260608_1200/spatial_domain_detection/precast/agent_function_result_contract.v1.json |
| `spacel` | spatial_domain_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | legacy_pyg | outputs/core7_realdata_rerun_full_20260608_1200/spatial_domain_detection/spacel/agent_function_result_contract.v1.json |
| `spatialmgcn` | spatial_domain_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | legacy_pyg | outputs/core7_realdata_rerun_full_20260608_1200/spatial_domain_detection/spatialmgcn/agent_function_result_contract.v1.json |
| `spatialpca` | spatial_domain_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | SpatialPCA | outputs/core7_realdata_rerun_full_20260608_1200/spatial_domain_detection/spatialpca/agent_function_result_contract.v1.json |
| `mistyr` | spatial_interaction | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | mistyR |  |
| `spark` | svg_detection | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | SPARK | outputs/core7_realdata_rerun_full_20260608_1200/spatial_variable_genes/spark/agent_function_result_contract.v1.json |
| `monocle3` | trajectory_analysis | SKIP | FAIL | FAIL_NATIVE_R_DEPENDENCY_ABI | Error: package ‘Biobase’ could not be loaded / In addition: Warning messages: / 1: package ‘Biobase’ was built under R version 4.6.0 / 2: package ‘BiocGenerics’ |  |
| `slingshot` | trajectory_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | slingshot |  |
| `fm_conch_v1_5` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/Conchv1_5 |  |
| `fm_h_optimus_0` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/H-optimus-0 |  |
| `fm_hibou_l` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/Hibou-L |  |
| `fm_lazyslide` | wsi_analysis | SKIP | FAIL | FAIL_MISSING_EXTERNAL_RESOURCE_OR_INSTALL | missing: tools/LazySlide |  |
| `fm_loki` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/Loki |  |
| `fm_plip` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/PLIP |  |
| `fm_titan` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/TITAN |  |
| `fm_uni2h` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/UNI2-h |  |
| `fm_virchow2` | wsi_analysis | SKIP | PASS | PASS_SUPPLEMENTAL_SMOKE | tools/Virchow2 |  |