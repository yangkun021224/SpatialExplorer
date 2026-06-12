# Deconvolution GT Download Attempts

Last updated: 2026-06-06

Current status note, 2026-06-06 13:30 CST: this file is a historical download
attempt log for the exact paper files. It is superseded for current status by
`docs/DECONVOLUTION_GT_AUDIT.md`. The exact `Out_cell_ratio_1x.csv` file is
still absent, but supplemental spatialDWLS seqFISH+ spot-level GT now supports
real retained seqFISH_10000 JSD/RMSE scoring. MERFISH remains blocked without
`simMERFISH_20.RDS`/`gtSpotTopics` and matching MERFISH prediction tables.

## Purpose

Attempt to obtain the STdeconv benchmark example package linked by the official
README so that `Out_cell_ratio_1x.csv` can be verified and used for Agent-output
JSD/RMSE rescoring.

## Current Result

Status: `blocked_network_unreachable`

The local Deconvolution resources still do not contain:

- `Out_cell_ratio_1x.csv`
- `Out_rect_locations_1x.csv`
- `simMERFISH_20.RDS`

The retained prediction CSVs are present:

```text
data/datasets/Deconvolution/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/seqFISH_10000_result/
```

Historical audit at that time:

```text
status=blocked_missing_ground_truth predictions=16
```

## Download Attempt

### 2026-06-06 07:52 CST Retry

Re-ran the same official Google Drive recovery path after regenerating the
current Agent/Core8 matrices and rechecking local resources.

Attempted command:

```bash
timeout 900 /home/indulge/envs/spatial-explorer/bin/python -m gdown \
  '1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly' \
  -O data/datasets/Deconvolution/google_drive_example_1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/
```

Failure:

```text
HTTPSConnectionPool(host='drive.google.com', port=443): Max retries exceeded
Caused by NewConnectionError: Failed to establish a new connection:
[Errno 101] Network is unreachable
```

Fresh local search still found no `Out_cell_ratio_1x.csv`,
`Out_rect_locations_1x.csv`, or `simMERFISH_20.RDS` under the project
workspace or `/mnt/f/resource/datasets`.

Post-attempt audit at that time:

```text
status=blocked_missing_ground_truth predictions=16
```

### 2026-06-06 Earlier Retry

Official GitHub README was rechecked. It still points to the same Google Drive
file ID and says the example seqFISH+ package should be downloaded and placed
under `/methods`.

Attempted command:

```bash
timeout 1800 /home/indulge/envs/spatial-explorer/bin/python -m gdown \
  '1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly' \
  -O data/datasets/Deconvolution/google_drive_example_1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/
```

Failure:

```text
HTTPSConnectionPool(host='drive.google.com', port=443): Max retries exceeded
Caused by NewConnectionError: Failed to establish a new connection:
[Errno 101] Network is unreachable
```

The isolated download directory is still empty:

```text
data/datasets/Deconvolution/google_drive_example_1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/
```

Post-attempt historical audit at that time:

```text
status=blocked_missing_ground_truth predictions=16
```

### 2026-06-04 Attempt

Official README URL:

```text
https://drive.google.com/file/d/1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/view?usp=sharing
```

Attempted command:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m gdown \
  '1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly' \
  -O data/datasets/Deconvolution/google_drive_example_1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/
```

Failure:

```text
HTTPSConnectionPool(host='drive.google.com', port=443): Max retries exceeded
Caused by NewConnectionError: Failed to establish a new connection:
[Errno 101] Network is unreachable
```

No partial downloaded file was left in:

```text
data/datasets/Deconvolution/google_drive_example_1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/
```

## Local Search Result

Checked local `data/datasets/Deconvolution` and deconvolution-related
`data/derived` paths. No matching GT files were found.

The existing zips contain expression, location, method, and prediction outputs,
but not the required 1x composition GT:

- `data/datasets/Deconvolution/data/seqFISH+.zip`
- `data/datasets/Deconvolution/data/methods.zip`
- `data/datasets/Deconvolution/data/evaluation & visualization.zip`

## Recovery Steps

When network access to Google Drive is available, retry the official package
download. After obtaining the package:

1. Extract only after inspecting archive contents.
2. Place verified GT resources under:
   `data/datasets/Deconvolution/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/`
3. Re-run:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/audit_deconvolution_gt_resources.py \
  --root . \
  --out-json data/derived/deconvolution_trials/deconvolution_gt_audit.v1.json \
  --out-md docs/DECONVOLUTION_GT_AUDIT.md
```

4. Verify `Out_cell_ratio_1x.csv` row/column semantics before scoring:
   - rows are spots/barcodes aligned to prediction CSVs
   - columns are cell types
   - row sums are valid proportions or counts that can be normalized
   - cell type names overlap the retained prediction columns
5. Only then run:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/score_deconvolution_predictions.py \
  --result-dir data/datasets/Deconvolution/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/seqFISH_10000_result \
  --truth-csv <verified Out_cell_ratio_1x.csv> \
  --out-json data/derived/deconvolution_trials/deconvolution_metrics_batch.v1.json
```

## Verification After This Attempt

```text
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_deconvolution_gt_audit.py \
  tests/test_deconvolution_metrics.py \
  tests/test_build_deconvolution_adapter_evidence.py \
  tests/test_deconvolution_paper_metrics.py -q

12 passed
```
