# CCI Target Comparison

- schema: `cell_communication_target_comparison.v1`
- status: `claim_ready_below_paper_targets`
- dataset scope: `DLPFC_S36B`
- claim-ready tools compared: `2`
- tools beating dataset target: `0`
- tools below paper target: `2`

## Dataset-Level Rows

| tool | score mode | target | Avg F1 | gap | target met | source |
|---|---|---:|---:|---:|---|---|
| SpaCCI | paper_aligned_native | 0.492000 | 0.400000 | -0.092000 | False | `data/derived/cell_communication_trials/cci_dlpfc_s36b_spacci_full4_summary_20260605.v1.json` |
| CellPhoneDB_v3 | unified_alias_aware | 0.494000 | 0.352941 | -0.141059 | False | `data/derived/cell_communication_trials/cci_dlpfc_s36b_cellphonedb_full4_summary_20260605.v1.json` |

## Slice Rows

| tool | slice | target | F1 | gap | target met |
|---|---|---:|---:|---:|---|
| SpaCCI | 151507 | 0.490000 | 0.400000 | -0.090000 | False |
| SpaCCI | 151508 | 0.490000 | 0.400000 | -0.090000 | False |
| SpaCCI | 151509 | 0.490000 | 0.400000 | -0.090000 | False |
| SpaCCI | 151510 | 0.500000 | 0.400000 | -0.100000 | False |
| CellPhoneDB_v3 | 151507 | 0.480000 | 0.352941 | -0.127059 | False |
| CellPhoneDB_v3 | 151508 | 0.470000 | 0.352941 | -0.117059 | False |
| CellPhoneDB_v3 | 151509 | 0.540000 | 0.352941 | -0.187059 | False |
| CellPhoneDB_v3 | 151510 | 0.490000 | 0.352941 | -0.137059 | False |

## Warnings

- This summary only compares retained claim-gated DLPFC_S36B SpaCCI/CellPhoneDB artifacts against paper target rows.
- Do not generalize these values to CellNEST, COMMOT, CellChat, SpatialDM, LR coexpression, or Core8 bridge smoke.
- CellPhoneDB_v3 uses an explicit alias-aware score row because native pathway labels differ from KEGG truth descriptions; no fuzzy matching is used.
