# CCI DLPFC 151507 CellPhoneDB Full Result

Date: 2026-06-05

Status: `claim_ready_below_target_after_alias_rescore`

## Run

- dataset: `151507`
- truth: `Table S2`
- output: `outputs/overnight_core8_20260604_2224/cci_dlpfc151507_cellphonedb_paper_aligned_full_20260605`
- method: CellPhoneDB statistical analysis, 1000 iterations, seed 42, pvalue 0.05

## Back-Check

- full input used: `max_cells=0`, `max_lr_pairs=0`
- adapter cells: `4181`
- adapter genes: `33514`
- candidate LR rows: `19854`
- significant LR rows: `226`
- generic `pvalue` exposed: `true`
- benchmark claim gate: `true`

## Scores

| scoring mode | claim ready | predicted positives | TP | FP | FN | precision | recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| strict native pathway text | True | 0 | 0 | 0 | 28 | 0.000000 | 0.000000 | 0.000000 |
| curated CellPhoneDB-to-KEGG alias rescore | True | 6 | 6 | 0 | 22 | 1.000000 | 0.214286 | 0.352941 |

Target F1 for `cci_dlpfc_s36b_cellphonedb_v3_151507_f1`: `0.48`.

## Alias-Rescore Positives

| pathway | native CellPhoneDB pathway | match rule | supporting LR rows |
|---|---|---|---:|
| hsa04360 Axon guidance | Signaling by Ephrin; Signaling by Semaphorin | alias:signaling by ephrin; alias:signaling by semaphorin | 7 |
| hsa04514 Cell adhesion molecules | Adhesion by L1CAM | alias:adhesion by l1cam | 2 |
| hsa04512 ECM-receptor interaction | Signaling by Fibronectin | alias:signaling by fibronectin | 2 |
| hsa04510 Focal adhesion | Signaling by Fibronectin | alias:signaling by fibronectin | 2 |
| hsa04727 GABAergic synapse | Signaling by GABA | alias:signaling by gaba | 96 |
| hsa04724 Glutamatergic synapse | Signaling by Glutamate | alias:signaling by glutamate | 36 |

## Interpretation

- The original strict scorer produced F1 `0.0` because CellPhoneDB pathway labels are not KEGG pathway descriptions.
- The alias rescore is still below target F1 `0.48` but recovers biologically expected DLPFC pathways: GABAergic synapse, Glutamatergic synapse, Axon guidance, adhesion, and ECM/focal adhesion.
- Alias rules are explicit and tested; no fuzzy matching was used.
