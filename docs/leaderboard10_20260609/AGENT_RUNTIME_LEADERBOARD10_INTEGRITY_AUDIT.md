# Leaderboard10 Strict Integrity Audit

Historical 10-scope audit only. The current validation scope is Active9:
`deconv_merfish_figure3b` was excluded by user decision and is not a blocker for
the next active run. Use `AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md` and
`AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md` for current decisions.

- schema: `agent_runtime_leaderboard10_integrity_audit.v1`
- overall_status: `blocked_merfish_missing_truth`
- formal_run_completed: `0/10`
- paper_target_verified: `10/10`
- paper_source_status_counts: `{'source_verified': 2, 'source_verified_with_cautions': 8}`
- planned_leaderboards: `9`
- blocked_leaderboards: `1`

This audit deliberately ignores historical partial/bounded outputs. It only
checks whether the originally selected 10-scope paper targets, local runner
inputs, and scorer truth resources matched that historical formal validation
plan. It should not be used to require MERFISH before the current Active9 run.

| leaderboard | function | paper target | paper source | runner input | truth/scorer | planned commands | formal run | resource status |
|---|---|---|---|---|---|---:|---|---|
| sdd_dlpfc_12_slices_crossbenchmark | spatial_domain_detection | verified | source_verified_with_cautions | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |
| sdd_istbench_dlpfc_block_f | spatial_domain_detection | verified | source_verified_with_cautions | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |
| svg_01_10x_visium_mouse_brain | spatial_variable_genes | verified | source_verified | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |
| svg_02_10x_visium_human_heart_mi | spatial_variable_genes | verified | source_verified | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |
| celltype_merfish_hypothalamic | cell_type_annotation | verified | source_verified_with_cautions | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |
| celltype_merfish_retina | cell_type_annotation | verified | source_verified_with_cautions | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |
| deconv_seqfish_figure3a | deconvolution | verified | source_verified_with_cautions | resolved | supplemental_not_paper_exact | 4 | not_run | resource_mapping_verified |
| deconv_merfish_figure3b | deconvolution | verified | source_verified_with_cautions | blocked_not_planned | missing | 0 | not_run | blocked_missing_truth |
| cci_dlpfc_s36b | cell_communication | verified | source_verified_with_cautions | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |
| cci_mosta_s37b_detail | cell_communication | verified | source_verified_with_cautions | resolved | dispatch_ready | 4 | not_run | resource_mapping_verified |

## Historical 10-Scope Blocker

- `deconv_merfish_figure3b`:
  - missing gtSpotTopics spot-level composition truth
  - missing matching MERFISH method prediction tables for paper-exact JSD/RMSE
  - missing simMERFISH_20.RDS
  - scorer truth input is missing

This is not an Active9 blocker unless MERFISH Figure 3B is explicitly re-added
to the active validation scope.

## Paper Source Cautions

- `sdd_dlpfc_12_slices_crossbenchmark`: `definition_check_required`
- `sdd_istbench_dlpfc_block_f`: `separate_axis`
- `celltype_merfish_hypothalamic`: `bounded_baseline_target`
- `celltype_merfish_retina`: `bounded_baseline_target`
- `deconv_seqfish_figure3a`: `paper_baseline_target_new_output_scoring_requires_gt`
- `deconv_merfish_figure3b`: `paper_baseline_target_new_output_scoring_requires_gt`
- `cci_dlpfc_s36b`: `paper_leaderboard_target_scoring_pending`
- `cci_mosta_s37b_detail`: `paper_leaderboard_target_scoring_pending`, `secondary_metric_target`

## Truth Resource Shapes

- `sdd_dlpfc_12_slices_crossbenchmark`: csv rows=47329 cols=6
- `sdd_istbench_dlpfc_block_f`: csv rows=47329 cols=6
- `svg_01_10x_visium_mouse_brain`: csv rows=1050 cols=12
- `svg_02_10x_visium_human_heart_mi`: csv rows=1050 cols=12
- `celltype_merfish_hypothalamic`: csv rows=64373 cols=2
- `celltype_merfish_retina`: csv rows=10842 cols=2
- `deconv_seqfish_figure3a`: csv rows=71 cols=7
- `deconv_merfish_figure3b`: no mapped truth resource
- `cci_dlpfc_s36b`: json schema=cell_communication_pathway_truth.v1
- `cci_mosta_s37b_detail`: json schema=cell_communication_pathway_truth.v1

## Deconvolution Zip Audit

- audit_root: `/mnt/f/resource/spatialexplorer_standalone/data/derived/deconvolution_zip_audit_20260610`
- unpacked_file_count: `577`
- simMERFISH_20.RDS found: `False`
- gtSpotTopics file found: `False`
- gtSpotTopics reference found in scripts: `True`
- RDS hits: `['data/derived/deconvolution_zip_audit_20260610/unpacked/ST/PDAC_GSM4100721.rds', 'data/derived/deconvolution_zip_audit_20260610/unpacked/stereoseq_mouse/scRNA_seq_ob.RDS', 'data/derived/deconvolution_zip_audit_20260610/unpacked/stereoseq_mouse/stereoseq_ob.RDS']`
- MERFISH count/location CSVs found:
  - `data/derived/deconvolution_zip_audit_20260610/unpacked/MERFISH/simMERFISH_100_st_count.csv`
  - `data/derived/deconvolution_zip_audit_20260610/unpacked/MERFISH/simMERFISH_100_st_location.csv`
  - `data/derived/deconvolution_zip_audit_20260610/unpacked/MERFISH/simMERFISH_20_st_count.csv`
  - `data/derived/deconvolution_zip_audit_20260610/unpacked/MERFISH/simMERFISH_20_st_location.csv`
  - `data/derived/deconvolution_zip_audit_20260610/unpacked/MERFISH/simMERFISH_50_st_count.csv`
  - `data/derived/deconvolution_zip_audit_20260610/unpacked/MERFISH/simMERFISH_50_st_location.csv`

## STdeconv Benchmark Main Zip Audit

- audit_path: `/mnt/f/resource/spatialexplorer_standalone/data/derived/stdeconv_benchmark_main_zip_audit_20260610/stdeconv_benchmark_main_zip_audit.v1.json`
- audit_present: `True`
- zip_path: `/mnt/f/STdeconv_benchmark-main.zip`
- unpacked_file_count: `102`
- conclusion: `code_and_seqfish_example_results_only_merfish_truth_still_missing`
- simMERFISH_20.RDS present: `False`
- gtSpotTopics file present: `False`
- MERFISH result dir present: `False`
- MERFISH prediction CSV present: `False`
- MERFISH metric CSV present: `False`
- seqFISH+ example result CSV count: `16`

## Deconvolution Supplement Resource Audit

- audit_path: `/mnt/f/resource/spatialexplorer_standalone/data/derived/deconvolution_supplement_audit_20260610/deconvolution_supplement_resource_audit.v1.json`
- audit_present: `True`
- MERFISH supplemental status: `raw_single_cell_available_reconstruction_required`
- Dryad raw cell rows: `1027848`
- Dryad raw Cell_class count: `16`
- Dryad Bregma slice count: `12`
- 100um Bregma-bin spots: `17338`
- paper-exact MERFISH scoring ready: `False`
- note: Dryad raw single-cell MERFISH is present, but Figure 3B remains outside
  the current Active9 scope until a validated paper-exact spot-level composition
  truth is reconstructed or recovered and the scope is explicitly re-added.
