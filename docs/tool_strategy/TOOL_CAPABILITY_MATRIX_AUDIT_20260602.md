# Tool Capability Matrix Audit

更新时间：2026-06-05 12:12:54

## Summary

- Source registry tools: `139`
- Matrix rows: `139`
- Unique tool IDs: `139`
- Duplicate tool IDs: `0`
- Tools with `data_feature_match`: `17`
- Rows requiring manual review: `29`
- Rows marked `supporting_tool=true`: `44`
- Rows missing output contract: `0`

## Registry Categories

| category | count |
|---|---:|
| batch_correction | 5 |
| cell_communication | 7 |
| cell_segmentation | 6 |
| cell_type_annotation | 2 |
| cnv_analysis | 4 |
| core_framework | 4 |
| deconvolution | 7 |
| deep_learning | 4 |
| enrichment_analysis | 2 |
| gene_network | 4 |
| imputation | 1 |
| knowledge_database | 2 |
| literature_search | 2 |
| multi_omics | 1 |
| quality_control | 6 |
| regulatory_analysis | 2 |
| rest_api | 31 |
| spatial_alignment | 2 |
| spatial_domain_detection | 21 |
| spatial_interaction | 1 |
| spatial_statistics | 1 |
| svg_detection | 5 |
| trajectory_analysis | 5 |
| visualization | 4 |
| wsi_analysis | 10 |

## Functional Groups

| group | count |
|---|---:|
| cell_identity_and_composition | 15 |
| data_foundation | 16 |
| external_knowledge_and_literature | 33 |
| image_and_foundation_models | 14 |
| multi_sample_temporal_genomic | 14 |
| spatial_biology | 18 |
| spatial_structure | 29 |

## Selection Roles

| role | count |
|---|---:|
| infrastructure | 5 |
| primary_executable | 72 |
| primary_or_proxy_executable | 8 |
| primary_or_specialized | 4 |
| primary_or_supporting | 11 |
| supporting | 39 |

## Failure Risk

| risk | count |
|---|---:|
| high | 23 |
| low | 82 |
| medium | 34 |

## Quality Gates

| gate | status | detail |
|---|---|---|
| row_count_matches_registry | PASS | rows=139, tools=139 |
| unique_tool_ids | PASS | duplicates=none |
| output_contract_coverage | PASS | missing=none |
| category_coverage | PASS | categories=25 |

## Interpretation

This matrix is a conservative first-pass capability map. It is safe for planning and review, but it is not yet a runtime hard-filter source. Runtime integration should wait until high-risk and manual-review rows have been reviewed against tool documentation and representative trials.

The registry description now matches the actual 139-tool count. Keep this metadata guarded by schema tests so future registry growth does not leave stale counts in `tools.json`.
