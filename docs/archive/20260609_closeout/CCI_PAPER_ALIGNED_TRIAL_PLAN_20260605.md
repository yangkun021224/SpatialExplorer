# CCI Paper-Aligned Follow-Up Plan

Date: 2026-06-05 closeout

This plan starts from the current claim-readiness audit. It does not downgrade
or generalize the current claim-ready evidence.

## Current Audit

Source:

- `docs/CCI_CLAIM_READINESS_AUDIT.md`
- `data/derived/cell_communication_trials/cci_claim_readiness_audit.v1.json`

Current state:

```text
status=ready_for_benchmark_claim
native/bounded F1 artifacts=82
benchmark claim-ready artifacts=8
proxy F1 artifacts=2
```

Claim-ready artifacts are limited to DLPFC/Table S2:

| tool | claim-ready runs | best F1 | scope |
|---|---:|---:|---|
| SpaCCI | 4 | 0.400000 | DLPFC/Table S2 |
| CellPhoneDB | 4 | 0.352941 | DLPFC/Table S2 |

Bounded but not claim-ready:

| truth table | current best bounded tool | F1 | reason |
|---|---|---:|---|
| Table S1 | COMMOT | 0.434783 | score-only / not paper-aligned |
| Table S3 | COMMOT | 0.210526 | score-only / not paper-aligned |
| Table S4 | COMMOT | 0.161290 | score-only / not paper-aligned |

## Next Priorities

1. **Consolidate DLPFC/Table S2 claim-ready evidence**
   - Verify per-slice provenance for SpaCCI and CellPhoneDB.
   - Compare against the paper target table without changing the scorer gate.
   - Decide whether the current F1 values are sufficient evidence or need
     paper-protocol calibration.

2. **Expand CCI claim-ready coverage beyond Table S2**
   - MOSTA/Table S3 + COMMOT is the next practical target.
   - Requires paper-aligned statistical/significance layer, not more score-only
     bounded sweeps.

3. **Revisit Xenium/Table S4**
   - Candidate tools: CellChat, CellPhoneDB, COMMOT.
   - Must verify sample/crop mapping before heavy execution.

4. **Treat IPMN/Table S1 as lower priority**
   - COMMOT bounded F1 is strong but not claim-ready.
   - SpaCCI/CellNEST may be more relevant if paper-aligned resources are ready.

## Claim Gate Requirements

Before any CCI result is reported as Benchmarking-CCI performance:

1. Prediction CSV must be pathway-level.
2. Every scored row must include:
   - `paper_aligned=true`
   - non-empty `paper_aligned_dataset_id`
   - `paper_aligned_method_config_present=true`
   - `not_benchmark_method_output=false`
3. Output must include a defensible statistical/significance layer.
4. `cell_communication_pathway_f1.v1` must report
   `benchmark_claim_ready=true`.

## Guardrails

- Do not use LR-coexpression proxy F1 as benchmark performance.
- Do not call bounded COMMOT S1/S3/S4 claim-ready.
- Do not weaken the scorer gate to make a run pass.
- Keep paper-aligned benchmark rows separate from Core8 bridge-route evidence.
