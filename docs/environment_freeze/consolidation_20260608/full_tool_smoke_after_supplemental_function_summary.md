# Full Tool Smoke After Supplemental Probes

Generated: 2026-06-08

Full parallel smoke: PASS=129, FAIL=11, SKIP=0.
Best evidence after targeted serial rechecks: PASS=130, FAIL=10, SKIP=0.

`api_tabula` passed the targeted curl fallback recheck but timed out in the final full-parallel smoke, so it is counted separately as targeted serial PASS rather than silently changing the full-parallel result.

## By Function/Category

| Category | Best PASS | Targeted serial PASS | FAIL | Total |
|---|---:|---:|---:|---:|
| batch_correction | 4 | 0 | 1 | 5 |
| cell_communication | 6 | 0 | 1 | 7 |
| cell_segmentation | 6 | 0 | 0 | 6 |
| cell_type_annotation | 2 | 0 | 0 | 2 |
| cnv_analysis | 3 | 0 | 1 | 4 |
| core_framework | 4 | 0 | 0 | 4 |
| deconvolution | 6 | 0 | 1 | 7 |
| deep_learning | 4 | 0 | 0 | 4 |
| enrichment_analysis | 2 | 0 | 0 | 2 |
| gene_network | 5 | 0 | 0 | 5 |
| imputation | 1 | 0 | 0 | 1 |
| knowledge_database | 2 | 0 | 0 | 2 |
| literature_search | 2 | 0 | 0 | 2 |
| multi_omics | 1 | 0 | 0 | 1 |
| quality_control | 3 | 0 | 3 | 6 |
| regulatory_analysis | 2 | 0 | 0 | 2 |
| rest_api | 29 | 1 | 1 | 31 |
| spatial_alignment | 2 | 0 | 0 | 2 |
| spatial_domain_detection | 21 | 0 | 0 | 21 |
| spatial_interaction | 1 | 0 | 0 | 1 |
| spatial_statistics | 1 | 0 | 0 | 1 |
| svg_detection | 5 | 0 | 0 | 5 |
| trajectory_analysis | 4 | 0 | 1 | 5 |
| visualization | 4 | 0 | 0 | 4 |
| wsi_analysis | 9 | 0 | 1 | 10 |

## Remaining Failures

| Tool | Category | Issue class | Reason |
|---|---|---|---|
| `dropletutils` | quality_control | CURRENT_ENV_IMPORT_FAILS_AGENT_REALDATA_EXISTS | 5: package ‘BiocGenerics’ was built under R version 4.6.0 / 6: package ‘S4Vectors’ was built under R version 4.6.0 / 7: package ‘IRanges’ was built under R version 4.6.0 / 8: package ‘Seqinfo’ was built under R version 4.6.0 / 9: package ‘B |
| `scdblfinder` | quality_control | CURRENT_ENV_IMPORT_FAILS_AGENT_REALDATA_EXISTS | 5: package ‘BiocGenerics’ was built under R version 4.6.0 / 6: package ‘S4Vectors’ was built under R version 4.6.0 / 7: package ‘IRanges’ was built under R version 4.6.0 / 8: package ‘Seqinfo’ was built under R version 4.6.0 / 9: package ‘B |
| `singlecelltk` | quality_control | CURRENT_ENV_IMPORT_FAILS_AGENT_REALDATA_EXISTS | 4: package ‘BiocGenerics’ was built under R version 4.6.0 / 5: package ‘S4Vectors’ was built under R version 4.6.0 / 6: package ‘IRanges’ was built under R version 4.6.0 / 7: package ‘Seqinfo’ was built under R version 4.6.0 / 8: package ‘B |
| `fm_lazyslide` | wsi_analysis | MISSING_EXTERNAL_RESOURCE_OR_INSTALL | missing: tools/LazySlide |
| `rliger` | batch_correction | NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘rliger’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/libs/Rcpp.so': / /home/indulge/R/library/Rcpp/libs/Rcpp.so: undefined symbol: R_get |
| `nichenetr` | cell_communication | NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘nichenetr’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/libs/Rcpp.so': / /home/indulge/R/library/Rcpp/libs/Rcpp.so: undefined symbol: R_ |
| `numbat` | cnv_analysis | NATIVE_R_DEPENDENCY_ABI | Error: package or namespace load failed for ‘numbat’ in dyn.load(file, DLLpath = DLLpath, ...): / unable to load shared object '/home/indulge/R/library/Rcpp/libs/Rcpp.so': / /home/indulge/R/library/Rcpp/libs/Rcpp.so: undefined symbol: R_get |
| `monocle3` | trajectory_analysis | NATIVE_R_DEPENDENCY_ABI | Error: package ‘Biobase’ could not be loaded / In addition: Warning messages: / 1: package ‘Biobase’ was built under R version 4.6.0 / 2: package ‘BiocGenerics’ was built under R version 4.6.0 / Execution halted |
| `api_tcia` | rest_api | REMOTE_API_TIMEOUT | err:URLError:<urlopen error _ssl.c:999: The handshake operation timed out> |
| `spacedeconv` | deconvolution | R_PACKAGE_NOT_INSTALLED | R package spacedeconv not installed in candidate R libraries |

## Files

- Full parallel JSON: `/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/04_smoke_test_evidence/full_all_methods_smoke_status_after_supplemental_timeout180.json`
- TSV: `docs/environment_freeze/consolidation_20260608/full_tool_smoke_after_supplemental_function_summary.tsv`
- JSON: `docs/environment_freeze/consolidation_20260608/full_tool_smoke_after_supplemental_function_summary.json`