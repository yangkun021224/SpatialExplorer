# CCI DLPFC S36B CellPhoneDB Full Four-Slice Summary

Date: 2026-06-05

Status: `claim_ready_below_cellphonedb_v3_targets_alias_aware`

## Scope

- dataset scope: `DLPFC_S36B`
- slices: `151507`, `151508`, `151509`, `151510`
- method: CellPhoneDB statistical analysis, 1000 iterations, threshold 0.1, seed 42, pvalue 0.05
- truth: `data/derived/cell_communication_trials/table_s2_pathway_truth.v1.json` (`107` pathways, `28` positives)
- machine-readable summary: `data/derived/cell_communication_trials/cci_dlpfc_s36b_cellphonedb_full4_summary_20260605.v1.json`

## Result

- unified alias-aware average F1: `0.352941`
- paper CellPhoneDB_v3 DLPFC_S36B Avg_F1 target: `0.494000`
- average gap: `-0.141059`
- slice targets met: `0/4`

| slice | target F1 | strict F1 | unified alias-aware F1 | precision | recall | TP | FP | FN | predicted+ | significant LR | target met |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 151507 | 0.480000 | 0.000000 | 0.352941 | 1.000000 | 0.214286 | 6 | 0 | 22 | 6 | 226 | no |
| 151508 | 0.470000 | 0.352941 | 0.352941 | 1.000000 | 0.214286 | 6 | 0 | 22 | 6 | 138 | no |
| 151509 | 0.540000 | 0.352941 | 0.352941 | 1.000000 | 0.214286 | 6 | 0 | 22 | 6 | 232 | no |
| 151510 | 0.490000 | 0.352941 | 0.352941 | 1.000000 | 0.214286 | 6 | 0 | 22 | 6 | 235 | no |

## Adapter Back-Check

| slice | cells | genes | cell types | candidates | significant rows | generic pvalue | gates |
|---|---:|---:|---:|---:|---:|---|---|
| 151507 | 4181 | 33514 | 4 | 19854 | 226 | true | claim+execution |
| 151508 | 4273 | 33514 | 4 | 19001 | 138 | true | claim+execution |
| 151509 | 4730 | 33514 | 4 | 21600 | 232 | true | claim+execution |
| 151510 | 4596 | 33514 | 4 | 17724 | 235 | true | claim+execution |

All four slices use the same four CellPhoneDB meta cell types: `Astrocyte`, `Endothelial_cells`, `Excitatory_neurons`, `Oligodendrocyte`.

## Recovered Pathways

The same six truth-positive pathways are recovered in every alias-aware slice.

| pathway | 151507 LR | 151508 LR | 151509 LR | 151510 LR | native labels / rules |
|---|---:|---:|---:|---:|---|
| `hsa04360` Axon guidance | 7 | 3 | 8 | 6 | Signaling by Ephrin;Signaling by Semaphorin / alias:signaling by ephrin;alias:signaling by semaphorin |
| `hsa04510` Focal adhesion | 2 | 1 | 2 | 2 | Signaling by Fibronectin / alias:signaling by fibronectin |
| `hsa04512` ECM-receptor interaction | 2 | 1 | 2 | 2 | Signaling by Fibronectin / alias:signaling by fibronectin |
| `hsa04514` Cell adhesion molecules | 2 | 1 | 2 | 2 | Adhesion by L1CAM / alias:adhesion by l1cam |
| `hsa04724` Glutamatergic synapse | 36 | 24 | 36 | 39 | Signaling by Glutamate / alias:signaling by glutamate |
| `hsa04727` GABAergic synapse | 96 | 60 | 81 | 83 | Signaling by GABA / alias:signaling by gaba |

## Important Caveats

- `151507` original summary remains strict native text scoring: F1 `0.000000`, predicted positives `0`. Its alias-aware rescore is F1 `0.352941`.
- The alias-aware rules are explicit CellPhoneDB label to KEGG truth-name mappings, recorded per prediction CSV row in `pathway_match_rules`; no fuzzy matching is used.
- These are full input, claim-gated runs, not bounded preflight runs. The bounded `max_cells=20`, `max_lr_pairs=20` preflight remains non-claim-ready and is excluded here.
- `cci_native_trial_summary.v1.json` does not embed adapter metadata; adapter fields in this report are read through each summary `adapter_json` pointer.

## Short-Term Plan

1. Treat CellPhoneDB_v3 DLPFC_S36B as claim-ready but below-target baseline reproduction evidence, not a surpassed target.
2. Run the same claim-gated path for a stronger DLPFC method candidate next, prioritizing SpaCCI because its paper Avg_F1 target is close to CellPhoneDB_v3 and may reveal whether the current pathway matcher or method output is the limiting factor.
3. Audit false negatives among the remaining 22 positive truth pathways before adding any new alias rules; only add rules that are explicit, source-label-preserving, and test-covered.
4. Keep strict-name and alias-aware scoring reported side by side for any method whose native pathway vocabulary differs from KEGG descriptions.
