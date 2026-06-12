# Active9 Status Report

- schema: `agent_runtime_active9_status_report.v1`
- manifest scope: `aligned`
- active leaderboards: `9`
- excluded leaderboards: `1`
- representative claim-ready: `5/5`
- representative paper targets beaten: `5/16`
- claim boundary: strict claim-ready validates artifacts, scorer inputs, and post-run gates; it is not the same as beating the best paper baseline.
- tracked unsupported paper metrics: `4`
- real-run allowed now: `false`
- confirmation required: `true`

## Active Scope

| leaderboard | function | start | commands | runnable after confirmation | unsupported metrics |
|---|---|---:|---:|---|---:|
| `sdd_dlpfc_12_slices_crossbenchmark` | `spatial_domain_detection` | `planned` | 4 | true | 0 |
| `sdd_istbench_dlpfc_block_f` | `spatial_domain_detection` | `planned` | 4 | true | 3 |
| `svg_01_10x_visium_mouse_brain` | `spatial_variable_genes` | `planned` | 4 | true | 0 |
| `svg_02_10x_visium_human_heart_mi` | `spatial_variable_genes` | `planned` | 4 | true | 0 |
| `celltype_merfish_hypothalamic` | `cell_type_annotation` | `planned` | 4 | true | 0 |
| `celltype_merfish_retina` | `cell_type_annotation` | `planned` | 4 | true | 0 |
| `deconv_seqfish_figure3a` | `deconvolution` | `planned` | 4 | true | 0 |
| `cci_dlpfc_s36b` | `cell_communication` | `planned` | 4 | true | 1 |
| `cci_mosta_s37b_detail` | `cell_communication` | `planned` | 4 | true | 0 |

## Excluded Scope

- `deconv_merfish_figure3b`: `excluded_by_user_due_to_unverified_ground_truth`

## Representative Real Runs

| leaderboard | claim-ready | selected tool | paper targets beaten | selected metrics |
|---|---|---|---:|---|
| `sdd_dlpfc_12_slices_crossbenchmark` | true | `graphst` | 3/8 | ARI=0.525692, NMI=0.659742, PAS=0.013976, CHAOS=0.058697 |
| `svg_01_10x_visium_mouse_brain` | true | `nnsvg` | 0/2 | Kendall=0.782379, auPRC=0.997953 |
| `celltype_merfish_hypothalamic` | true | `singler` | 0/1 | accuracy=0.843661, median_accuracy=0.849481 |
| `deconv_seqfish_figure3a` | true | `rctd` | 1/2 | JSD=0.082980, RMSE=0.122832 |
| `cci_mosta_s37b_detail` | true | `spacci` | 1/3 | precision=0.338983, recall=0.606061, f1=0.434783 |
