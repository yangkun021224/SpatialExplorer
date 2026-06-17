# Core8 Evidence Summary - 2026-06-05 Closeout

Superseded status note, 2026-06-06 13:30 CST: use
`docs/CURRENT_PROJECT_STATUS.md`, `docs/CORE8_FUNCTION_STATUS_MATRIX.md`, and
`docs/DECONVOLUTION_GT_AUDIT.md` for current state. The 2026-06-06 audit found
supplemental spatialDWLS seqFISH+ GT and generated real JSD/RMSE scoring for 16
retained seqFISH_10000 prediction CSVs. MERFISH remains blocked without
`simMERFISH_20.RDS`/`gtSpotTopics` and matching MERFISH prediction tables.

This replaces the earlier long overnight run log. It keeps only current
decision-grade evidence and removes stale intermediate conclusions.

## Scope

Core8 bridge-contract integration and per-function claim-gate auditing.

Not a full Nature Methods performance claim.

## Current Five-Function Standard

The next stage evaluates only SDD, SVG, Cell Type, Deconvolution, and CCI.
GRN, Pathway, and QC are not current priorities.

Primary goal: connect all feasible tools under those five functions to
Agent/bridge/contract routes. Do not stop at the main tool only. Any tool that
cannot be connected must have a concrete written reason.

Metric goal: every function needs some real-data metric evidence, but at most
one or two comparison metric tables per function. Full leaderboard reproduction
is not required.

Detailed standard: `docs/FIVE_FUNCTION_AGENT_COMPLETION_CRITERIA.md`.

## Historical 2026-06-05 Matrix Snapshot

```text
functions=8
minimal_bridge_smoke_passed=8
benchmark_ready_or_bounded=4
```

Current 2026-06-06 generated matrix is recorded in
`docs/CURRENT_PROJECT_STATUS.md` and `docs/CORE8_FUNCTION_STATUS_MATRIX.md`
with `full_benchmark_ready_count=5`.

## Function Evidence

| function | current evidence | boundary |
|---|---|---|
| QC | Scrublet adapter plus downstream stability proxy | no doublet GT |
| SDD | representative benchmark evidence | strongest mature route |
| SVG | SPARK-X/MoranI/Spanve full50, nnSVG full49 | bounded, not 14-method full leaderboard |
| Cell Type | recommended_v1 all15 bounded evidence | SingleR accuracy, scANVI macro-F1 |
| Deconvolution | Tangram/RCTD/SPOTlight plus expanded 16/19 Agent evidence | supplemental seqFISH+ JSD/RMSE available; MERFISH still blocked |
| Pathway | GSEApy/fgsea/clusterProfiler/decoupler/AUCell/GSVA | interpretation/recovery |
| CCI | SpaCCI/CellPhoneDB DLPFC Table S2 claim-ready artifacts | limited to audited paper-aligned artifacts |
| GRN | Arboreto/GENIE3/pySCENIC contracts | interpretation only |

## CCI Current Audit

```text
status=ready_for_benchmark_claim
native_runs=82
claim_ready=8
```

Claim-ready evidence:

- Table S2 / DLPFC only.
- SpaCCI: 4 claim-ready artifacts, best F1 `0.400000`.
- CellPhoneDB: 4 claim-ready artifacts, best F1 `0.352941`.

Non-claim-ready CCI evidence:

- COMMOT remains bounded/score-only for S1/S3/S4.
- SpatialDM and CellChat are route evidence or weak bounded evidence.
- LR-coexpression and derived CCI bridge routes are not leaderboard evidence.

## Deconvolution Current Gate

Current 2026-06-06 status supersedes the original closeout text: supplemental
spatialDWLS seqFISH+ spot-level GT now supports retained seqFISH_10000 JSD/RMSE
rescoring. The exact paper file `Out_cell_ratio_1x.csv` is still absent.

Still missing/unresolved:

- `Out_cell_ratio_1x.csv`
- `Out_rect_locations_1x.csv`
- `simMERFISH_20.RDS` / R-side `gtSpotTopics` validation
- matching MERFISH prediction tables

## Verification

Closeout focused verification:

```text
77 passed, 6 warnings in 52.05s
```

Code generation checks:

```text
scripts/build_core8_function_status_matrix.py -> functions=8 smoke_passed=8 benchmark_ready=4
scripts/audit_cci_claim_readiness.py -> status=ready_for_benchmark_claim native_runs=82 claim_ready=8
```

## Current Entry Points

- `docs/CURRENT_PROJECT_STATUS.md`
- `docs/NEXT_API_DETAILED_HANDOFF_CURRENT.md`
- `docs/CORE8_FUNCTION_STATUS_MATRIX.md`
- `docs/CCI_CLAIM_READINESS_AUDIT.md`
- `docs/DECONVOLUTION_GT_AUDIT.md`
- `docs/DECONVOLUTION_GT_CANDIDATE_VALIDATION.md`
