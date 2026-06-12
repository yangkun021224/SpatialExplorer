# Core7 Tool Authenticity Audit

This audit is stricter than Agent route coverage. It separates true bounded real-data execution from retained prediction validation, proxy/fallback, support/resource rows, and missing external resources.

## Summary

- function_count: `7`
- tool_row_count: `85`
- agent_connected_count: `74`
- bounded_real_data_algorithm_execution_count: `61`
- bounded_real_data_algorithm_execution_with_caveat_count: `3`
- retained_prediction_validation_only_count: `4`
- bounded_route_schema_evidence_count: `1`
- bounded_bridge_or_proxy_metric_evidence_count: `1`
- coordinate_mapping_evidence_only_count: `1`
- proxy_or_fallback_not_counted_count: `3`
- support_or_resource_not_independent_tool_count: `5`
- blocked_missing_external_resource_count: `2`
- semantic_mismatch_not_counted_count: `1`
- needs_user_resource_count: `2`
- high_original_algorithm_rerun_count: `4`

## Function Summary

| function | tools | Agent | bounded real execution | retained prediction only | needs user resource | proxy | support/semantic not counted |
|---|---:|---:|---:|---:|---:|---:|---:|
| quality_control | 6 | 6 | 6 | 0 | 0 | 0 | 0 |
| spatial_domain_detection | 21 | 19 | 19 | 0 | 1 | 0 | 1 |
| spatial_variable_genes | 10 | 8 | 8 | 0 | 0 | 0 | 2 |
| cell_type_annotation | 14 | 12 | 8 | 0 | 1 | 1 | 0 |
| deconvolution | 19 | 16 | 12 | 4 | 0 | 1 | 2 |
| pathway_enrichment | 7 | 6 | 6 | 0 | 0 | 0 | 1 |
| cell_communication | 8 | 7 | 5 | 0 | 0 | 1 | 0 |

## Tool Rows

| function | tool | Agent | authenticity | algorithm | data | metric level | rerun priority | risk flags |
|---|---|---:|---|---|---|---|---|---|
| quality_control | `cellbender` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_raw_or_spatial_count_subset` | `bounded_qc_contract_metric_no_gt_leaderboard` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| quality_control | `dropletutils` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_raw_or_spatial_count_subset` | `bounded_qc_contract_metric_no_gt_leaderboard` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| quality_control | `scdblfinder` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_raw_or_spatial_count_subset` | `bounded_qc_contract_metric_no_gt_leaderboard` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| quality_control | `scrublet` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_raw_or_spatial_count_subset` | `bounded_qc_contract_metric_no_gt_leaderboard` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| quality_control | `singlecelltk` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_raw_or_spatial_count_subset` | `bounded_qc_contract_metric_no_gt_leaderboard` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| quality_control | `soupx` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_raw_or_spatial_count_subset` | `bounded_qc_contract_metric_no_gt_leaderboard` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `adept` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `banksy` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `bass` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `bayesspace` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `bayestme` | no | `semantic_mismatch_not_counted` | `not_applicable_to_claimed_function` | `not_applicable` | `none` | `blocked_semantic_decision` | semantic_mismatch |
| spatial_domain_detection | `ccst` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `const` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `deepst` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `graphst` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `mender` | yes | `bounded_real_data_algorithm_execution_with_caveat` | `bounded_or_partial_native_execution` | `real_benchmarkst_subset` | `bounded_retained_output_metric` | `medium_full_workflow_rerun` | bounded_caveat |
| spatial_domain_detection | `nicheformer` | no | `blocked_missing_external_resource` | `blocked_before_native_output` | `resource_blocked` | `none` | `needs_user_resource_then_rerun` | missing_external_resource |
| spatial_domain_detection | `novae` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `precast` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `sedr` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `spaceflow` | yes | `bounded_real_data_algorithm_execution_with_caveat` | `bounded_or_partial_native_execution` | `real_benchmarkst_subset` | `bounded_retained_output_metric` | `medium_full_workflow_rerun` | bounded_caveat |
| spatial_domain_detection | `spacel` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `spagcn` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `spatialmgcn` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `spatialpca` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `stagate` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_benchmarkst_or_dlpfc_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_domain_detection | `stlearn` | yes | `bounded_real_data_algorithm_execution_with_caveat` | `bounded_or_partial_native_execution` | `real_benchmarkst_subset` | `bounded_retained_output_metric` | `medium_full_workflow_rerun` | bounded_caveat |
| spatial_variable_genes | `moran_i` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `nnsvg` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `scgco` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `somde` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `spanve` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `spark` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `sparkx` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `spatialde` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_expression_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| spatial_variable_genes | `spatialexperiment` | no | `support_or_resource_not_independent_tool` | `not_independent_tool` | `not_applicable` | `none` | `not_a_standalone_rerun_target` | support_or_resource_row |
| spatial_variable_genes | `squidpy` | no | `support_or_resource_not_independent_tool` | `not_independent_tool` | `not_applicable` | `none` | `not_a_standalone_rerun_target` | support_or_resource_row |
| cell_type_annotation | `azimuth` | no | `blocked_missing_external_resource` | `blocked_before_native_output` | `resource_blocked` | `none` | `needs_user_resource_then_rerun` | missing_external_resource |
| cell_type_annotation | `celldex` | yes | `bounded_route_output_metric_low_claim` | `bounded_adapter_execution` | `real_merfish_retina_subset` | `bounded_truth_label_metric_not_leaderboard` | `medium_quality_rerun_or_reference_alignment` | weak_label_space_match, not_leaderboard_claim |
| cell_type_annotation | `celltrek` | yes | `coordinate_mapping_evidence_only` | `bounded_coordinate_mapping_route` | `real_reference_and_spatial_subset` | `coordinate_mapping_no_spot_label_metric` | `medium_full_celltrek_workflow_if_needed` | not_spot_label_accuracy, coordinate_mapping_not_classification |
| cell_type_annotation | `celltype_proxy_marker_summary` | no | `proxy_or_fallback_not_counted` | `no_proxy_or_fallback` | `not_claimed` | `none` | `do_not_count_without_native_route` | proxy_or_fallback |
| cell_type_annotation | `celltypist` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_type_annotation | `rctd` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_type_annotation | `scanpy` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_type_annotation | `scanvi` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_type_annotation | `sctype` | yes | `bounded_route_output_metric_low_claim` | `bounded_adapter_execution` | `real_merfish_retina_subset` | `bounded_truth_label_metric_not_leaderboard` | `medium_quality_rerun_or_reference_alignment` | weak_label_space_match, not_leaderboard_claim |
| cell_type_annotation | `seurat` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_type_annotation | `singler` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_type_annotation | `spatialanno` | yes | `bounded_route_output_metric_low_claim` | `bounded_adapter_execution` | `real_merfish_retina_subset` | `bounded_truth_label_metric_not_leaderboard` | `medium_quality_rerun_or_reference_alignment` | weak_label_space_match, not_leaderboard_claim |
| cell_type_annotation | `stamapper` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_type_annotation | `tangram` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_merfish_retina_or_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `berglund` | yes | `retained_prediction_validation_only` | `no_current_original_algorithm_execution` | `retained_prediction_csv` | `real_gt_rescoring_of_retained_predictions` | `high_original_algorithm_rerun` | retained_prediction_csv, not_original_algorithm_rerun |
| deconvolution | `card` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `cell2location` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `destvi` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `dstg` | yes | `retained_prediction_validation_only` | `no_current_original_algorithm_execution` | `retained_prediction_csv` | `real_gt_rescoring_of_retained_predictions` | `high_original_algorithm_rerun` | retained_prediction_csv, not_original_algorithm_rerun |
| deconvolution | `giotto` | no | `support_or_resource_not_independent_tool` | `not_independent_tool` | `not_applicable` | `none` | `not_a_standalone_rerun_target` | support_or_resource_row |
| deconvolution | `nmfreg` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded_original_adapter` | `real_spatial_reference_subset` | `bounded_original_agent_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `no_reference_fallback` | no | `proxy_or_fallback_not_counted` | `no_proxy_or_fallback` | `not_claimed` | `none` | `do_not_count_without_native_route` | proxy_or_fallback |
| deconvolution | `rctd` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `scvi` | no | `support_or_resource_not_independent_tool` | `not_independent_tool` | `not_applicable` | `none` | `not_a_standalone_rerun_target` | support_or_resource_row |
| deconvolution | `sd2` | yes | `retained_prediction_validation_only` | `no_current_original_algorithm_execution` | `retained_prediction_csv` | `real_gt_rescoring_of_retained_predictions` | `high_original_algorithm_rerun` | retained_prediction_csv, not_original_algorithm_rerun |
| deconvolution | `spatialdecon` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `spatialdwls` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `spicemix` | yes | `retained_prediction_validation_only` | `no_current_original_algorithm_execution` | `retained_prediction_csv` | `real_gt_rescoring_of_retained_predictions` | `high_original_algorithm_rerun` | retained_prediction_csv, not_original_algorithm_rerun |
| deconvolution | `spotlight` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `stdeconvolve` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `stereoscope` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded_original_adapter` | `real_spatial_reference_subset` | `bounded_original_agent_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `stride` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded_original_adapter` | `real_spatial_reference_subset` | `bounded_original_agent_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| deconvolution | `tangram` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_spatial_reference_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| pathway_enrichment | `aucell` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_expression_plus_gene_sets` | `bounded_pathway_recovery_or_contract_metric` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| pathway_enrichment | `clusterprofiler` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_expression_plus_gene_sets` | `bounded_pathway_recovery_or_contract_metric` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| pathway_enrichment | `decoupler` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_expression_plus_gene_sets` | `bounded_pathway_recovery_or_contract_metric` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| pathway_enrichment | `fgsea` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_expression_plus_gene_sets` | `bounded_pathway_recovery_or_contract_metric` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| pathway_enrichment | `gseapy` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_expression_plus_gene_sets` | `bounded_pathway_recovery_or_contract_metric` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| pathway_enrichment | `gsva` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_expression_plus_gene_sets` | `bounded_pathway_recovery_or_contract_metric` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| pathway_enrichment | `msigdbr` | no | `support_or_resource_not_independent_tool` | `not_independent_tool` | `not_applicable` | `none` | `not_a_standalone_rerun_target` | support_or_resource_row |
| cell_communication | `cellchat` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_or_retained_cci_dataset_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_communication | `cellnest` | yes | `bounded_route_schema_evidence` | `bounded_adapter_execution` | `real_or_retained_bounded_subset` | `route_schema_metric_table` | `medium_full_workflow_or_benchmark_rerun` | not_full_leaderboard, route_schema_evidence_only |
| cell_communication | `cellphonedb` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_or_retained_cci_dataset_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_communication | `commot` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_or_retained_cci_dataset_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_communication | `commot_lr_coexpression` | yes | `bounded_bridge_or_proxy_metric_evidence` | `bridge_execution_not_full_native_algorithm` | `real_or_retained_bounded_subset` | `bounded_proxy_pathway_recovery_metric` | `medium_native_algorithm_rerun` | bridge_proxy_metric, not_full_native_algorithm |
| cell_communication | `spacci` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_or_retained_cci_dataset_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |
| cell_communication | `spatial_contact_proxy_fallback` | no | `proxy_or_fallback_not_counted` | `no_proxy_or_fallback` | `not_claimed` | `none` | `do_not_count_without_native_route` | proxy_or_fallback |
| cell_communication | `spatialdm` | yes | `bounded_real_data_algorithm_execution` | `yes_bounded` | `real_or_retained_cci_dataset_subset` | `bounded_metric_or_contract_evidence` | `low_or_medium_expand_scale` | bounded_not_full_leaderboard |

## User Resource Requests

| function | tool | required resources | evidence |
|---|---|---|---|
| spatial_domain_detection | `nicheformer` | baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt<br>Ensembl-aligned input h5ad or reliable gene-symbol-to-Ensembl mapping | outputs/sdd_agent_contract_batch_20260606/nicheformer_mvc_tiny |
| cell_type_annotation | `azimuth` | Azimuth reference bundle containing ref.Rds and idx.annoy, or a local AzimuthData reference |  |
