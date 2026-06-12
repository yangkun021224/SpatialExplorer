# CCI Claim Readiness Audit

- schema: `cell_communication_claim_readiness_audit.v1`
- status: `ready_for_benchmark_claim`
- outputs root: `outputs/overnight_core8_20260604_2224`
- native/bounded F1 artifacts: `82`
- native claim-ready artifacts: `8`
- proxy F1 artifacts: `2`

## Truth Tables

| truth table | sheet | pathways | positives | file |
|---|---|---:|---:|---|
| table_s1 | Table S1 | 18 | 18 | `data/derived/cell_communication_trials/table_s1_pathway_truth.v1.json` |
| table_s2 | Table S2 | 107 | 28 | `data/derived/cell_communication_trials/table_s2_pathway_truth.v1.json` |
| table_s3 | Table S3 | 132 | 33 | `data/derived/cell_communication_trials/table_s3_pathway_truth.v1.json` |
| table_s4 | Table S4 | 133 | 57 | `data/derived/cell_communication_trials/table_s4_pathway_truth.v1.json` |

## Claim Gate

- paper_aligned=true for every scored prediction row
- paper_aligned_dataset_id present for every scored prediction row
- paper_aligned_method_config_present=true for every scored prediction row
- prediction rows are not marked not_benchmark_method_output
- native LR-to-pathway conversion uses paper-scale statistical/significance output, not only score ranking

## Paper Target Summary

- target file: `data/datasets/targets/cell_communication/cell_communication_target_to_beat.json`
- target row count: `218`
- comparison statuses: `paper_leaderboard_target_scoring_pending, secondary_metric_target`

## Best Native/Bounded F1 By Truth Table

| truth table | tool | run | F1 | precision | recall | claim-ready | failure reasons |
|---|---|---|---:|---:|---:|---|---|
| table_s1 | commot | `outputs/overnight_core8_20260604_2224/cci_commot_table_s1_ipmn_hg1_wide_cells500_lr150_auto_20260605` | 0.434783 | 1.000000 | 0.277778 | False | marked_not_benchmark_method_output, missing_generic_pvalue_or_qvalue_filter, missing_paper_aligned_method_config, missing_paper_aligned_true |
| table_s2 | spacci | `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605` | 0.400000 | 1.000000 | 0.250000 | True |  |
| table_s3 | commot | `outputs/overnight_core8_20260604_2224/cci_commot_table_s3_wide_cells300_lr80_mouse_20260605` | 0.210526 | 0.800000 | 0.121212 | False | marked_not_benchmark_method_output, missing_generic_pvalue_or_qvalue_filter, missing_paper_aligned_method_config, missing_paper_aligned_true |
| table_s4 | commot | `outputs/overnight_core8_20260604_2224/cci_commot_table_s4_wide_cells300_lr80_20260605` | 0.161290 | 1.000000 | 0.087719 | False | marked_not_benchmark_method_output, missing_generic_pvalue_or_qvalue_filter, missing_paper_aligned_method_config, missing_paper_aligned_true |

## Tool Summary

| tool | runs | best F1 | claim-ready runs | truth tables |
|---|---:|---:|---:|---|
| commot | 56 | 0.434783 | 0 | table_s1, table_s2, table_s3, table_s4 |
| spacci | 5 | 0.400000 | 4 | table_s2 |
| cellphonedb | 9 | 0.352941 | 4 | table_s1, table_s2, table_s3, table_s4 |
| cellchat | 8 | 0.200000 | 0 | table_s1, table_s2, table_s3, table_s4 |
| spatialdm | 4 | 0.055556 | 0 | table_s1, table_s2, table_s3, table_s4 |

## Claim Gate Failure Counts

- `marked_not_benchmark_method_output`: `74`
- `missing_explicit_claim_gate`: `63`
- `missing_generic_pvalue_or_qvalue_filter`: `72`
- `missing_paper_aligned_method_config`: `8`
- `missing_paper_aligned_true`: `74`

## Proxy F1 Rows

Proxy rows validate scorer plumbing only and are not benchmark method outputs.

| truth table | run | F1 | precision | recall |
|---|---|---:|---:|---:|
| table_s1 | `data/derived/cell_communication_trials/proxy_pathway_predictions_20260604_core8_smoke` | 0.758621 | 1.000000 | 0.611111 |
| table_s4 | `data/derived/cell_communication_trials/proxy_pathway_predictions_20260604_core8_smoke` | 0.356164 | 0.812500 | 0.228070 |

## Next Required Actions

- Treat only the listed claim-ready runs as Benchmarking-CCI evidence; do not generalize them beyond their audited dataset/truth-table/tool scope.
- Compare claim-ready DLPFC/Table S2 SpaCCI and CellPhoneDB artifacts against the paper target table without weakening the scorer gate.
- For Table S1/S3/S4 or additional tools, generate new paper-aligned pathway-level predictions with statistical/permutation/significance filtering and dataset/config provenance before making benchmark claims.
- Keep COMMOT/SpatialDM/CellChat/LR-coexpression bridge outputs labeled as bounded or route evidence until each run reports benchmark_claim_ready=true.

## Warnings

- Core8/CCI bridge-smoke evidence must not be reported as Benchmarking-CCI performance.
- Pathway F1 values are computed only for retained scorer artifacts; claim readiness depends on the explicit claim gate.
