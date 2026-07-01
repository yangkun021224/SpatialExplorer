# Design — wire the blind PAS signal into SDD per-function confidence (E3→E5 fix)

> **STATUS: IMPLEMENTED + VALIDATED (2026-06-30).** All 6 units shipped: orchestrator emits `SDD_BLIND_PAS`;
> `core8_report` caps high→medium (τ=0.0226); calibration + validation scripts committed; 6 tests pass
> (13/13 with the existing suite, no regression). Leave-one-out validation: confidence now tracks ARI
> (kept-high 0.574 vs capped 0.424), reversing E5. See `docs/tier2/evolution/E3_calibration.md` §E5-FIX.

## Problem (from the evolution campaign)
- **E5** found the agent's per-function confidence is **execution-health only**: `score_function_confidence`
  (`core8_report.py`) starts at "high" whenever a step *ran + validated + didn't fall back*, then downgrades on
  execution signals (proxy, consistency, repair, bounded). It **never looks at whether the result is accurate**.
  So a spatial-domain result that ran cleanly is labelled "high confidence" even when its blind quality signal
  says it is probably poor.
- **E3** showed a **blind, GT-free** signal predicts a low-ARI SDD result: PAS (spatial coherence) at
  AUROC ≈0.68 (PAS+CHAOS 0.72), Spearman(PAS, ARI) = −0.358. The signal exists; it just isn't used for confidence.

**Goal:** make the SDD confidence *accuracy-aware* by capping it when the blind PAS is in the range empirically
associated with a poor result — turning "reflects that it ran" into "reflects whether it's reliable". SDD only.

## Red lines (unchanged)
GT is used **only** to calibrate the frozen threshold **offline** and **only** to SCORE the validation; it never
enters the live decision. The signal (PAS) is 100% GT-free and already computed in every run. No GT-tuning.

## Architecture (three isolated units)

### Unit 1 — emit the chosen blind PAS into the SDD step (so confidence can see it)
- The blind column is selected by min-PAS in `orchestrator._select_best_domain_col` (live) and mirrored in
  `core8_figures` (benchmark). The chosen column's PAS (`col_pas[chosen]`) is known at selection time but is not
  currently surfaced to `score_function_confidence`.
- **Change:** at the SDD selection site, write the chosen column's PAS into the step evidence as a parseable
  token — `SDD_BLIND_PAS=<value>` — the same evidence-line pattern the report already parses. GT-free, so it is
  present in **both** benchmark and real no-GT deployment runs.
- Interface: `score_function_confidence` gains a private helper `_sdd_blind_pas(step) -> float | None` that
  parses this token (returns None if absent → behaviour unchanged, fully backward-compatible).

### Unit 2 — the frozen, offline-calibrated threshold
- A frozen module constant (mirrors the `optimization_agent` calibration pattern):
  `SDD_PAS_CONFIDENCE = {"cap_medium_above": τ, "basis": "...", "auroc": ...}`.
- **Calibrated offline** (`scripts/evolution/calibrate_sdd_pas_confidence.py`, committed & reproducible) from the
  agent's OWN (chosen-PAS, ARI) pairs on **true spatial-domain-GT** datasets only — DLPFC×12 + E4 MERFISH s7/s8/s9
  + starmap (recompute chosen-PAS from each run19 `adata_cache.h5ad` via `compute_pas`, pair with the run's ARI).
  Cross-check the direction/AUROC against the iSTBench 207-record pool (E3).
  - IMPORTANT confound (documented): retina/hypothalamic run19 SDD-ARI is low because their GT is **cell-type**,
    not spatial domains — PAS (spatial coherence) does not predict cell-type ARI there. Those datasets are
    EXCLUDED from calibration (only genuine domain-GT datasets calibrate the threshold). This is a deliberate,
    stated scoping choice, not cherry-picking.
- One threshold (cap high→medium) not two — robust with the ~15-dataset calibration set; two-level (→low) is
  noted as future work. τ chosen where PAS best separates target vs sub-target ARI (report the operating point).

### Unit 3 — apply the cap in `score_function_confidence`
- For `skill_category == "spatial_domain_detection"` and only when `level == "high"`: if a parsed chosen-PAS
  exists and exceeds `cap_medium_above`, set `level = "medium"` and append an honest reason:
  `"blind spatial-coherence signal (PAS=…) is in the low-reliability range (offline-calibrated AUROC≈0.68) — capped at medium"`.
- Never RAISES confidence; only caps. Absent PAS → unchanged. Non-SDD → unchanged.

## Validation (leakage-free)
`scripts/evolution/validate_sdd_confidence_calibration.py`: re-score the run19 SDD steps' confidence with the new
logic and show the confidence label now **tracks ARI** (the E5 anti-finding reversed) — e.g. AUROC(confidence-cap
fired → low ARI) and the mean-ARI(high) vs mean-ARI(capped) gap. GT only scores this check.

## Testing
Add `tests/test_sdd_confidence_calibration.py`: (a) PAS above τ caps high→medium; (b) PAS below τ keeps high;
(c) absent PAS → unchanged (backward-compat); (d) non-SDD step ignores PAS; (e) never raises medium→high.

## Out of scope (YAGNI)
cell_type/deconv calibration (separate signals, separate validation); two-level →low cap; wiring PAS+CHAOS
(marginal AUROC gain, keep the signal simple & interpretable). All deferred, explicitly.

## Deliverables
Unit1+Unit3 code (orchestrator + core8_figures emit; core8_report cap) · Unit2 frozen constant + calibration
script · validation script · tests · doc update to `docs/tier2/evolution/E3_calibration.md` (E5 gap → closed).
```
Effort estimate: ~4–5h. Steps: calibrate(1h) → emit PAS(1h) → cap+test(1h) → validate(1h) → docs/commit(0.5h).
```
