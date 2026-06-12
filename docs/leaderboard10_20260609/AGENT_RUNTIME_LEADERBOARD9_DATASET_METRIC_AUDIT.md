# Leaderboard9 Dataset And Metric Audit

- schema: `agent_runtime_leaderboard9_dataset_metric_audit.v1`
- audit_status: `passed`
- selected leaderboards: `9`
- target rows total: `191`
- function counts: `{'cell_communication': 2, 'cell_type_annotation': 2, 'deconvolution': 1, 'spatial_domain_detection': 2, 'spatial_variable_genes': 2}`
- error counts: `{}`

## Excluded Scope

- `deconv_merfish_figure3b`: `excluded_by_user_due_to_unverified_ground_truth`

## Summary Table

| leaderboard | function | target rows | metrics | paper best | source audit | runner | scorer | status |
|---|---|---:|---|---|---|---|---|---|
| sdd_dlpfc_12_slices_crossbenchmark | spatial_domain_detection | 8 | {"ARI": 2, "CHAOS": 2, "NMI": 2, "PAS": 2} | ARI:GraphST=0.545; ARI:GraphST=0.557217; NMI:DeepST=0.613; NMI:BASS=0.6425; PAS:CCST=0.010825; PAS:CCST=0.01; CHAOS:CCST=0.058575; CHAOS:CCST=0.059167 | source_file_present | all_required_present | all_present | passed |
| sdd_istbench_dlpfc_block_f | spatial_domain_detection | 7 | {"ARI": 1, "CHAOS": 1, "GC": 1, "NMI": 1, "PAS": 1, "bASW": 1, "iLISI": 1} | ARI:BANKSY=0.5184; NMI:STAligner=0.605433; PAS:MENDER=0.011233; CHAOS:Spado=0.0587; bASW:GraphSTwithPASTE=0.963433; iLISI:GraphSTwithPASTE=0.7814; GC:STAligner=0.984333 | source_file_present | all_required_present | all_present | passed |
| svg_01_10x_visium_mouse_brain | spatial_variable_genes | 28 | {"Kendall": 14, "auPRC": 14} | Kendall:GPcounts=0.957543084667129; auPRC:SpatialDE2=0.99923722349399 | xlsx_values_match | all_required_present | all_present | passed |
| svg_02_10x_visium_human_heart_mi | spatial_variable_genes | 28 | {"Kendall": 14, "auPRC": 14} | Kendall:Spanve=0.956380952380952; auPRC:SPARK-X=0.996346197132054 | xlsx_values_match | all_required_present | all_present | passed |
| celltype_merfish_hypothalamic | cell_type_annotation | 1 | {"Accuracy": 1} | Accuracy:STAMapper=0.863 | source_file_present | all_required_present | all_present | passed |
| celltype_merfish_retina | cell_type_annotation | 1 | {"median_Accuracy": 1} | median_Accuracy:STAMapper=0.9 | source_file_present | all_required_present | all_present | passed |
| deconv_seqfish_figure3a | deconvolution | 36 | {"JSD": 18, "RMSE": 18} | JSD:RCTD=0.01; RMSE:SpiceMix=0.17 | derived_json_values_match | all_required_present | all_present | passed |
| cci_dlpfc_s36b | cell_communication | 43 | {"Avg_F1": 9, "F1": 34} | Avg_F1:CellPhoneDB_v3=0.494; F1:CellPhoneDB_v3=0.48; F1:CellPhoneDB_v3=0.47; F1:CellPhoneDB_v3=0.54; F1:CellPhoneDB_v3=0.49 | derived_json_values_match | all_required_present | all_present | passed |
| cci_mosta_s37b_detail | cell_communication | 39 | {"F1": 13, "Precision": 13, "Recall": 13} | F1:SpaCCI=0.523; Precision:CellPhoneDB_v3=0.418; Recall:SpaTalk=0.886 | derived_json_values_match | all_required_present | all_present | passed |

## Data And Truth Shapes

### sdd_dlpfc_12_slices_crossbenchmark
- target filter: `{'dataset_scope': 'DLPFC 12 slices'}`
- source files: `['data/derived/crossbenchmark/target_to_beat_summary.csv']`
- runner inputs:
  - `docs/leaderboard10_20260609/agent_runtime_sdd_multislice_input_contract.v1.json`: json schema=agent_runtime_sdd_multislice_input_contract.v1 summary={'schema_version': 'agent_runtime_sdd_multislice_input_contract.v1'}
- scorer inputs:
  - `docs/leaderboard10_20260609/truth/sdd/sdd_dlpfc_12_slices_crossbenchmark_truth.csv`: csv rows=47329 cols=6
- cautions:
  - definition_check_required
### sdd_istbench_dlpfc_block_f
- target filter: `{'dataset_scope': 'iSTBench DLPFC_sample1/2/3'}`
- source files: `['data/derived/crossbenchmark/target_to_beat_summary.csv']`
- runner inputs:
  - `docs/leaderboard10_20260609/agent_runtime_sdd_multislice_input_contract.v1.json`: json schema=agent_runtime_sdd_multislice_input_contract.v1 summary={'schema_version': 'agent_runtime_sdd_multislice_input_contract.v1'}
- scorer inputs:
  - `docs/leaderboard10_20260609/truth/sdd/sdd_istbench_dlpfc_block_f_truth.csv`: csv rows=47329 cols=6
- cautions:
  - separate_axis
### svg_01_10x_visium_mouse_brain
- target filter: `{'dataset_id': '01_10x_Visium_mouse_brain'}`
- source files: `['data/datasets/SVG/13059_2025_3731_MOESM2_ESM.xlsx']`
- runner inputs:
  - `data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/simulation_data/01_10x_Visium_mouse_brain.h5ad`: h5ad X=[2688, 1050] obs=2688 var=1050
- scorer inputs:
  - `data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/benchmark_outputs/MoranI/01_10x_Visium_mouse_brain.csv`: csv rows=1050 cols=12
### svg_02_10x_visium_human_heart_mi
- target filter: `{'dataset_id': '02_10x_Visium_Human_Heart_MI'}`
- source files: `['data/datasets/SVG/13059_2025_3731_MOESM2_ESM.xlsx']`
- runner inputs:
  - `data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/simulation_data/02_10x_Visium_Human_Heart_MI.h5ad`: h5ad X=[4518, 1050] obs=4518 var=1050
- scorer inputs:
  - `data/derived/svg_expansion_assets_20260604_full50_sparkx_moran/benchmark_outputs/MoranI/02_10x_Visium_Human_Heart_MI.csv`: csv rows=1050 cols=12
### celltype_merfish_hypothalamic
- target filter: `{'dataset_scope': 'MERFISH_hypothalamic'}`
- source files: `['docs/archive/20260609_closeout/CELL_TYPE_ANNOTATION_CONTRACT_TRIAL.md']`
- runner inputs:
  - `data/derived/cell_type_annotation_trial_assets/MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1.h5ad`: h5ad X=[64373, 160] obs=64373 var=160
  - `data/derived/cell_type_annotation_trial_assets/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad`: h5ad X=[30370, 20320] obs=30370 var=20320
- scorer inputs:
  - `data/derived/cell_type_annotation_trials/truth/MERFISH_hypothalamic_MERFISH_hypothalamic_1_truth.csv`: csv rows=64373 cols=2
- cautions:
  - bounded_baseline_target
### celltype_merfish_retina
- target filter: `{'dataset_scope': 'MERFISH_retina'}`
- source files: `['docs/archive/20260609_closeout/CELL_TYPE_ANNOTATION_CONTRACT_TRIAL.md']`
- runner inputs:
  - `data/derived/cell_type_annotation_trial_assets/MERFISH_retina/spatial/DV1.h5ad`: h5ad X=[10842, 500] obs=10842 var=500
  - `data/derived/cell_type_annotation_trial_assets/MERFISH_retina/scRNA/mouse_LD_P60.h5ad`: h5ad X=[15256, 27998] obs=15256 var=27998
- scorer inputs:
  - `data/derived/cell_type_annotation_trials/truth/MERFISH_retina_DV1_truth.csv`: csv rows=10842 cols=2
- cautions:
  - bounded_baseline_target
### deconv_seqfish_figure3a
- target filter: `{'dataset_scope': 'seqFISH+ 10000 genes', 'source_table_or_figure': 'Figure 3A seqFISH+ 10000 genes'}`
- source files: `['data/derived/deconvolution_trials/deconvolution_paper_metrics.v1.json']`
- runner inputs:
  - `data/datasets/Deconvolution/补充数据集/seqFISH+/datasets/data4DestVI/ST_10000.h5ad`: h5ad X=[71, 10000] obs=71 var=10000
  - `data/datasets/Deconvolution/补充数据集/seqFISH+/datasets/data4DestVI/scRNA.h5ad`: h5ad X=[1691, 19972] obs=1691 var=19972
- scorer inputs:
  - `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv`: csv rows=71 cols=7
- cautions:
  - deconvolution truth CSV first column is used as spot index despite being named celltype
  - paper_baseline_target_new_output_scoring_requires_gt
### cci_dlpfc_s36b
- target filter: `{'dataset_scope': 'DLPFC_S36B'}`
- source files: `['data/derived/cell_communication_trials/cell_communication_baselines.v1.json']`
- runner inputs:
  - `docs/leaderboard10_20260609/agent_runtime_cci_multislice_input_contract.v1.json`: json schema=agent_runtime_cci_multislice_input_contract.v1 summary={'schema_version': 'agent_runtime_cci_multislice_input_contract.v1'}
- scorer inputs:
  - `data/derived/cell_communication_trials/table_s2_pathway_truth.v1.json`: json schema=cell_communication_pathway_truth.v1 summary={'pathway_count': 107, 'positive_count': 28, 'schema_version': 'cell_communication_pathway_truth.v1'}
- cautions:
  - paper_leaderboard_target_scoring_pending
### cci_mosta_s37b_detail
- target filter: `{'dataset_scope': 'MOSTA_S37B_detail'}`
- source files: `['data/derived/cell_communication_trials/cell_communication_baselines.v1.json']`
- runner inputs:
  - `data/derived/agent_runtime_prepared_inputs/cci/E10.5_E2S1.MOSTA_exprsn_df.h5ad`: h5ad X=[8494, 22385] obs=8494 var=22385
  - `data/datasets/Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv`: csv rows=8494 cols=22390
- scorer inputs:
  - `data/derived/cell_communication_trials/table_s3_pathway_truth.v1.json`: json schema=cell_communication_pathway_truth.v1 summary={'pathway_count': 132, 'positive_count': 33, 'schema_version': 'cell_communication_pathway_truth.v1'}
- cautions:
  - paper_leaderboard_target_scoring_pending
  - secondary_metric_target
