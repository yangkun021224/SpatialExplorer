# Core7 Real-Data Smoke Rerun Summary

This summarizes the fresh bounded smoke reruns under the generated Core7 rerun output directory. GRN is intentionally excluded because it is tracked separately.

## Summary

- run_count: `9`
- function_count: `6`
- agent_contract_count: `8`
- agent_contract_passed_count: `8`
- pathway_trial_count: `1`
- pathway_trial_completed_count: `1`
- passed_or_completed_count: `9`

## Runs

| function | tool | evidence | status | metrics excerpt | artifact |
|---|---|---|---|---|---|
| quality_control | `scrublet` | `agent_function_contract` | `passed` | `{"median_doublet_score": 0.16923076923076918, "n_predicted_doublets": 50, "n_scored_cells": 80, "predicted_doublet_rate": 0.625}` | `outputs/core7_realdata_rerun_20260608_smoke/quality_control/scrublet/agent_function_result_contract.v1.json` |
| spatial_variable_genes | `moran_i` | `agent_function_contract` | `passed` | `{"n_genes_ranked": 40, "top_genes": [{"gene": "Prkcd", "score": 0.13666824923101722}, {"gene": "Spink8", "score": 0.13644510407789356}, {"gene": "Pmch", "score": 0.11052296998849861}, {"gene": "Mobp", "score": 0.09219027198670834}, {"gene": "Nptxr", "score": 0.07362407778826796}]}` | `outputs/core7_realdata_rerun_20260608_smoke/spatial_variable_genes/moran_i/agent_function_result_contract.v1.json` |
| cell_type_annotation | `scanpy` | `agent_function_contract` | `passed` | `{"accuracy": 0.425, "macro_f1": 0.347703045575386, "metrics_claim": "bounded_cell_type_route_metric_evidence", "mode": "scanpy_ingest_reference_label_transfer", "n_cells_predicted": 80, "n_genes_used": 300, "weighted_f1": 0.41039981295300443}` | `outputs/core7_realdata_rerun_20260608_smoke/cell_type_annotation/scanpy/agent_function_result_contract.v1.json` |
| deconvolution | `nmfreg` | `agent_function_contract` | `passed` | `{"metrics_claim": "blocked_without_verified_ground_truth_composition", "mode": "nmfreg_nmf_nnls_original", "n_cell_types": 49, "n_genes": 44, "n_spots": 12}` | `outputs/core7_realdata_rerun_20260608_smoke/deconvolution/nmfreg/agent_function_result_contract.v1.json` |
| deconvolution | `spatialdwls` | `agent_function_contract` | `passed` | `{"metrics_claim": "blocked_without_verified_ground_truth_composition", "mode": "giotto_dwls_direct", "n_cell_types": 49, "n_genes": 61, "n_spots": 20}` | `outputs/core7_realdata_rerun_20260608_smoke/deconvolution/spatialdwls/agent_function_result_contract.v1.json` |
| deconvolution | `stereoscope` | `agent_function_contract` | `passed` | `{"metrics_claim": "blocked_without_verified_ground_truth_composition", "mode": "stereoscope_original", "n_cell_types": 49, "n_genes": 44, "n_spots": 12}` | `outputs/core7_realdata_rerun_20260608_smoke/deconvolution/stereoscope/agent_function_result_contract.v1.json` |
| deconvolution | `stride` | `agent_function_contract` | `passed` | `{"metrics_claim": "blocked_without_verified_ground_truth_composition", "mode": "stride_topic_model_original", "n_cell_types": 49, "n_genes": 80, "n_spots": 12}` | `outputs/core7_realdata_rerun_20260608_smoke/deconvolution/stride/agent_function_result_contract.v1.json` |
| pathway_enrichment | `gseapy` | `pathway_contract_trial` | `completed` | `{"ora_status": "completed", "ora_terms": 12, "prerank_status": "completed", "prerank_terms": 2}` | `outputs/core7_realdata_rerun_20260608_smoke/pathway_enrichment/gseapy/pathway_dual_result.v1.json` |
| cell_communication | `commot_lr_coexpression` | `agent_function_contract` | `passed` | `{"metrics_claim": "route_schema_evidence_only", "n_candidate_interactions": 8, "n_genes": 19377}` | `outputs/core7_realdata_rerun_20260608_smoke/cell_communication/commot_lr_coexpression/agent_function_result_contract.v1.json` |

## Guardrails

- These are bounded real-data smoke reruns, not full paper-scale leaderboard claims.
- Pathway GSEApy evidence is a pathway contract trial, not an agent_function_result_contract row.
- CCI commot_lr_coexpression remains route/schema/proxy evidence, not full COMMOT optimal-transport benchmarking.
- SpatialDWLS produces normalized spot-by-cell-type proportions, but JSD/RMSE scoring still needs verified spot-level composition ground truth.
