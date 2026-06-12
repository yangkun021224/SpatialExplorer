# CCI DLPFC S36B SpaCCI Full Four-Slice Summary

Date: 2026-06-05

Status: `claim_ready_below_spacci_targets`

## Scope

- dataset scope: `DLPFC_S36B`
- slices: `151507`, `151508`, `151509`, `151510`
- method: SpaCCI global pvalue, CellPhoneDB database, percentage 0, pvalue 0.05
- truth: `data/derived/cell_communication_trials/table_s2_pathway_truth.v1.json` (`107` pathways, `28` positives)
- machine-readable summary: `data/derived/cell_communication_trials/cci_dlpfc_s36b_spacci_full4_summary_20260605.v1.json`

## Result

- average F1: `0.400000`
- paper SpaCCI DLPFC_S36B Avg_F1 target: `0.492000`
- average gap: `-0.092000`
- slice targets met: `0/4`

| slice | target F1 | F1 | precision | recall | TP | FP | FN | predicted+ | significant LR | target met |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 151507 | 0.490000 | 0.400000 | 1.000000 | 0.250000 | 7 | 0 | 21 | 7 | 3317 | no |
| 151508 | 0.490000 | 0.400000 | 1.000000 | 0.250000 | 7 | 0 | 21 | 7 | 3210 | no |
| 151509 | 0.490000 | 0.400000 | 1.000000 | 0.250000 | 7 | 0 | 21 | 7 | 2889 | no |
| 151510 | 0.500000 | 0.400000 | 1.000000 | 0.250000 | 7 | 0 | 21 | 7 | 3348 | no |

## Adapter Back-Check

| slice | cells | genes | cell types | raw rows | significant rows | generic pvalue | gates |
|---|---:|---:|---:|---:|---:|---|---|
| 151507 | 4181 | 33514 | 8 | 5518 | 3317 | true | claim+execution |
| 151508 | 4273 | 33514 | 8 | 4878 | 3210 | true | claim+execution |
| 151509 | 4730 | 33514 | 8 | 5408 | 2889 | true | claim+execution |
| 151510 | 4596 | 33514 | 8 | 5597 | 3348 | true | claim+execution |

## Recovered Pathways

The same seven truth-positive pathways are recovered in every SpaCCI slice.

| pathway_id | description |
|---|---|
| `hsa04310` | Wnt signaling pathway |
| `hsa04360` | Axon guidance |
| `hsa04510` | Focal adhesion |
| `hsa04512` | ECM-receptor interaction |
| `hsa04514` | Cell adhesion molecules |
| `hsa04724` | Glutamatergic synapse |
| `hsa04727` | GABAergic synapse |

## Important Caveats

- All four slices are full input, claim-gated SpaCCI runs, not bounded preflights.
- Average F1 `0.400000` is below the paper SpaCCI DLPFC_S36B Avg_F1 target `0.492000`.
- The method consistently predicts seven positive pathways with precision 1.0 and recall 0.25 under the current pathway matcher.
- Do not change `percentage`, database, analysis scale, or cell-type input and call it the same benchmark configuration; those would be separate sensitivity variants.

## Short-Term Plan

1. Treat SpaCCI DLPFC_S36B as claim-ready but below-target reproduction evidence.
2. Audit the 21 recurring false-negative truth-positive pathways before adding any new alias rules.
3. Compare SpaCCI and CellPhoneDB recovered pathway sets to identify whether the current ceiling is method output vocabulary or scoring/mapping coverage.
4. Only after false-negative audit, consider a documented sensitivity run such as SpaCCI `percentage=1/5/10`; do not mix it with the current paper-aligned `percentage=0` result.
