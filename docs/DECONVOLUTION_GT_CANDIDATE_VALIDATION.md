# Deconvolution GT Candidate Validation

- schema: `deconvolution_gt_candidate_validation.v1`
- scope: `exact_Out_cell_ratio_1x_candidate_gate`
- status: `blocked_missing_truth_csv`
- truth CSV: `None`
- prediction dir: `data/datasets/Deconvolution/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/seqFISH_10000_result`

## Current Supplemental seqFISH+ Rescoring

- available: `True`
- audit_doc: `docs/DECONVOLUTION_GT_AUDIT.md`
- metrics_json: `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json`
- note: `This validator gates an exact Out_cell_ratio_1x.csv candidate. Supplemental spatialDWLS seqFISH+ rescoring is tracked separately.`

## Truth Summary

- exists: `False`
- readable: `False`

## Prediction Overlap

- prediction CSV count: `16`

## Scoring Gate

- exact Out_cell_ratio_1x seqFISH JSD/RMSE ready: `False`
- MERFISH JSD/RMSE ready: `False`

## Warnings

- No candidate Out_cell_ratio_1x.csv truth CSV was provided or found.
