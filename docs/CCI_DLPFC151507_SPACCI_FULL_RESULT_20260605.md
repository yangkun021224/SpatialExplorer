# CCI DLPFC 151507 SpaCCI Full Result

Date: 2026-06-05

Status: `spacci_full_151507_claim_ready_result`

## Run

- dataset: `151507` / `DLPFC_S36B`
- output: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605`
- method: SpaCCI global pvalue
- database: `CellPhoneDB`
- species: `Human`
- percentage: `0.0`
- pvalue threshold: `0.05`
- timeout seconds: `3600`
- scale controls: `max_cells=0`, `max_lr_pairs=0`
- cell-type proportions: `composition_columns`

## Outcome

- benchmark claim ready: `True`
- F1: `0.400000`
- precision: `1.000000`
- recall: `0.250000`
- TP/FP/FN/TN: `7/0/21/79`
- predicted positives: `7`
- selected LR rows: `3317`

## Adapter Counts

- cells: `4181`
- genes: `33514`
- cell types: `8`
- raw SpaCCI rows: `5518`
- significant rows: `3317`
- adapter pathways: `133`

## Predicted Positive Pathways

| pathway_id | description | score |
|---|---|---:|
| `hsa04360` | Axon guidance | 0.007977 |
| `hsa04514` | Cell adhesion molecules | 0.015653 |
| `hsa04512` | ECM-receptor interaction | 0.032091 |
| `hsa04510` | Focal adhesion | 0.032091 |
| `hsa04727` | GABAergic synapse | 0.087999 |
| `hsa04724` | Glutamatergic synapse | 0.119184 |
| `hsa04310` | Wnt signaling pathway | 0.005479 |

## Claim Gates

- execution gate: `{'passed': True, 'scope': 'adapter_run', 'reasons': []}`
- metric claim gate: `{'paper_aligned_input': True, 'dataset_id_present': True, 'method_config_present': True, 'not_benchmark_method_output': False, 'passed': True, 'required_for_benchmark_claim': ['prediction CSV includes paper_aligned=true for every scored row', 'prediction CSV includes paper_aligned_dataset_id for every scored row', 'prediction CSV includes paper_aligned_method_config_present=true for every scored row', 'prediction CSV is not marked as proxy or not_benchmark_method_output']}`

## Artifacts

- summary: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605/cci_native_trial_summary.v1.json`
- adapter: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605/adapter/cci_result.v1.json`
- raw SpaCCI pvalue_df: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605/adapter/spacci_raw_pvalue_df.csv`
- standardized LR CSV: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605/adapter/spacci_global_result.v1.csv`
- prediction CSV: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605/native_pathway_predictions.csv`
- metrics JSON: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_spacci_paper_aligned_full_timeout3600_20260605/native_pathway_f1.v1.json`
- method config: `data/derived/cell_communication_trials/cci_dlpfc_151507_spacci_paper_aligned_method_config_20260605.v1.json`
- machine-readable audit: `data/derived/cell_communication_trials/cci_dlpfc151507_spacci_full_timeout3600_audit_20260605.v1.json`

## Notes

The previous 900-second attempt timed out before raw SpaCCI output. This run completed under the 3600-second adapter timeout and wrote `spacci_raw_pvalue_df.csv`.

The summary `database/species` metadata was corrected post-run from the adapter payload (`CellPhoneDB`/`Human`); scoring artifacts were not recomputed or altered by that metadata correction.

Do not extrapolate this single-slice result to the remaining DLPFC slices until those slices are run and audited.
