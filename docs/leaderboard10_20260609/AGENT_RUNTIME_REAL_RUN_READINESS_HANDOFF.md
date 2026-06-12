# Agent Runtime Real-Run Readiness Handoff

This is a no-execution handoff generated from retained Agent runtime JSON artifacts.
Do not run the formal active 9 leaderboard validations until the user explicitly confirms.

## Current Gate

- Active scope: 9 planned leaderboards; excluded historical scope: 1.
- Startable active scope after explicit confirmation: 9/9.
- Retained historical blocked/excluded scopes: 1; needs_resource_review=0.
- Command manifest: 36 planned commands.
- Scorer inputs: 36/36 explicit scorer inputs.
- Real-run gate: real_run_allowed=False, formal_full_set_allowed=False.
- Confirmation required: True.
- Consistency audit: passed.
- Artifact dependency audit: passed errors={}.
- Scorer mapping gate: apply_ready apply_allowed=True.
- CCI DLPFC scope audit: scope_aligned.

## Excluded Historical Resource Note

- `deconv_merfish_figure3b`: excluded from Active9 (`excluded_by_user_due_to_unverified_ground_truth`); retained only as historical provenance.
  - simMERFISH_20.RDS with R-side gtSpotTopics spot-level composition truth for MERFISH Figure 3B.
  - Matching MERFISH method prediction tables for paper-exact JSD/RMSE scoring.
  - Candidate source noted by local audit: https://drive.google.com/file/d/1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/view
  - Suggested placement after user download: data/datasets/Deconvolution/STdeconv_benchmark-main/STdeconv_benchmark-main/methods/

## Claim Warnings

- 4 unsupported paper metrics remain warning-only for start readiness; they limit paper-wide claim scope.
- consistency_audit issue_counts={'unsupported_metric': 3}
- artifact_dependency_audit warning_counts={'dependency_newer_than_artifact': 16}
- unsupported paper metrics remain warning-only for start readiness; they still restrict final paper-wide claims.

## Task Matrix

| leaderboard_id | function | status | commands | after confirmation | unsupported metrics |
| --- | --- | ---: | ---: | --- | ---: |
| `sdd_dlpfc_12_slices_crossbenchmark` | `spatial_domain_detection` | `planned` | 4 | True | 0 |
| `sdd_istbench_dlpfc_block_f` | `spatial_domain_detection` | `planned` | 4 | True | 3 |
| `svg_01_10x_visium_mouse_brain` | `spatial_variable_genes` | `planned` | 4 | True | 0 |
| `svg_02_10x_visium_human_heart_mi` | `spatial_variable_genes` | `planned` | 4 | True | 0 |
| `celltype_merfish_hypothalamic` | `cell_type_annotation` | `planned` | 4 | True | 0 |
| `celltype_merfish_retina` | `cell_type_annotation` | `planned` | 4 | True | 0 |
| `deconv_seqfish_figure3a` | `deconvolution` | `planned` | 4 | True | 0 |
| `deconv_merfish_figure3b` | `deconvolution` | `excluded_historical` | 0 | False | 0 |
| `cci_dlpfc_s36b` | `cell_communication` | `planned` | 4 | True | 1 |
| `cci_mosta_s37b_detail` | `cell_communication` | `planned` | 4 | True | 0 |

## Next Action

- If the user wants a confirmed run, the retained gate can start the 9 active planned scopes after explicit confirmation.
- Do not restore the old 10/10 target unless MERFISH Figure 3B is explicitly re-added and paper-exact resources are validated first.
