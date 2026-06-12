# Deconvolution GT Audit

- schema: `deconvolution_gt_audit.v1`
- status: `seqfish_metric_ready_merfish_blocked`
- prediction CSV tools: `16`
- required truth file: `Out_cell_ratio_1x.csv`
- truth present: `False`
- metric ready: `True`

## Required Files From Evaluation Script

- `Out_cell_ratio_1x.csv`
- `simMERFISH_20.RDS`

## seqFISH+ Supplemental spatialDWLS GT

- usable for real JSD/RMSE: `True`
- GT source: `data/datasets/Deconvolution/补充数据集/spatialDWLS_dataset-main.zip::spatialDWLS_dataset-main/datasets/simulate_data_seqFISH_plus/groudtruth_cell_percentage.txt`
- location CSV: `data/datasets/Deconvolution/补充数据集/seqFISH+/datasets/seqFISH+/Out_rect_locations.csv`
- derived metrics JSON: `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json`
- derived metrics present: `True`
- scored tools: `16`
- coordinate-aligned tools: `9`
- ordinal fallback tools: `7`
- best coordinate-aligned JSD: `SpatialDWLS` JSD `0.06369199565019276` RMSE `0.11165773355193577`
- best coordinate-aligned RMSE: `SpatialDWLS` JSD `0.06369199565019276` RMSE `0.11165773355193577`
- note: This supplemental GT is not named Out_cell_ratio_1x.csv, but it is a spot-level seqFISH+ cell-proportion table from the downloaded spatialDWLS dataset.
- note: OPC is merged into Olig and astrocyte is renamed to astrocytes to match the six-cell-type retained prediction schema.
- note: Coordinate-aligned rows map prediction Rect_index values through Out_rect_locations.csv with spatialDWLS_spot_id = X || '_' || (Y - 2000).

## Paper Baseline Metrics

- source xlsx: `data/datasets/Deconvolution/41467_2023_37168_MOESM6_ESM.xlsx`
- source xlsx present: `True`
- derived metrics json: `data/derived/deconvolution_trials/deconvolution_paper_metrics.v1.json`
- derived metrics json present: `True`
- usable for paper baseline comparison: `True`
- usable for rescoring new Agent outputs: `True`
- note: The supplementary workbook contains paper-reported JSD/RMSE/Pearson baseline metrics.
- note: Those source-data metrics are not a replacement for spot-level GT composition when rescoring new Agent predictions.
- note: Current local rescoring is available for seqFISH+ retained predictions through the supplemental spatialDWLS GT route; MERFISH rescoring remains blocked without simMERFISH_20.RDS/gtSpotTopics and matching MERFISH prediction tables.

## MERFISH 20 GT

- required truth file: `simMERFISH_20.RDS`
- truth present: `False`
- supplemental Dryad raw status: `raw_single_cell_available_reconstruction_required`
- Dryad raw rows: `1027848`
- Dryad raw 100um Bregma-bin spots: `17338`
- supplement audit JSON: `data/derived/deconvolution_supplement_audit_20260610/deconvolution_supplement_resource_audit.v1.json`
- available count/location files in local zips:
  - `simMERFISH_20_st_location.csv`: `data/datasets/Deconvolution/data/MERFISH.zip::simMERFISH_20_st_location.csv`
  - `simMERFISH_20_st_count.csv`: `data/datasets/Deconvolution/data/MERFISH.zip::simMERFISH_20_st_count.csv`

## Download Hints

- URL: https://drive.google.com/file/d/1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/view?usp=sharing
  place under: `data/datasets/Deconvolution/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/`

## External Resource Scans

- root: `/mnt/f/resource/datasets/Deconvolution`
  - no required GT truth match found

## Warnings

- The exact paper path/file `Out_cell_ratio_1x.csv` is still absent, but supplemental spatialDWLS seqFISH+ spot-level GT plus `Out_rect_locations.csv` now supports a real seqFISH+ JSD/RMSE table.
- Some seqFISH+ prediction CSVs use consecutive row IDs rather than Rect_index values; those scores are retained as ordinal-location-order fallback evidence, weaker than coordinate-aligned scores.
- `Out_rect_locations_1x.csv` is tracked as optional/auxiliary location context; the current Python scorer does not require it.
- MERFISH JSD/RMSE remains blocked because `simMERFISH_20.RDS` is not local and still needs R-side `gtSpotTopics` validation if recovered.
- Dryad raw single-cell MERFISH source data is local, but Figure 3B still needs a validated reconstruction to paper-exact gtSpotTopics-style spot-level composition before scoring can be claimed.
