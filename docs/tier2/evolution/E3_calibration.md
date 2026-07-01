# E3 — Can the agent know (BLIND) when its tool result is unreliable? (calibrated honesty)

A blind agent that can't always pick the best tool (E1/E2) should at least KNOW when it is likely unreliable —
so it can lower confidence / abstain. We tested whether the BLIND spatial-domain quality signals (PAS, CHAOS —
no GT) predict a poor result (low ARI), on iSTBench's 207 (method × dataset) records.

**Protocol (fixed, reproducible — `scripts/evolution/E3_calibration_auroc.py`):** label "bad" = ARI in the
BOTTOM TERCILE (≤0.3715, n=69/207); logistic regression on the standardized blind signal(s); 5-fold stratified
CV, seed 0; report mean ROC-AUC ± std.

| signal | relation to ARI | predicts a low-ARI ("bad") result |
|---|---|---|
| PAS (blind) | Spearman −0.358 (p≈1e-7) | 5-fold AUROC **0.683 ± 0.088** |
| PAS + CHAOS (blind) | — | 5-fold AUROC **0.723 ± 0.084** |

**Result:** the blind signal predicts result quality at AUROC ≈0.68 (PAS), rising to ≈0.72 when CHAOS is added —
clearly above chance 0.5. So the agent has a real, data-driven basis to **calibrate its confidence and abstain**
when the blind signal is poor — even though it cannot reliably pick the single best tool (E1). This supports the
project's "calibrated honesty" pillar: the confidence labels (high/medium/low) can be grounded in a signal that
genuinely tracks reliability.

Honest scope: AUROC ≈0.68–0.72 is *useful, not perfect* (note the ±0.09 CV spread) — the agent's confidence is
informative but not a guarantee; reported as such.

## E5 — the agent's CURRENT confidence does NOT yet use this signal (a calibration gap)
We checked whether the agent's own reported confidence tracks SDD accuracy across run19 (18 datasets with ARI):
- **SDD confidence is uniformly "high" (19/19)** — it reflects whether the tool *ran*, not whether the result
  is accurate. The overall confidence (medium/low) doesn't track ARI either (e.g. ipmn medium @ ARI 0.043;
  starmap low @ ARI 0.573 — anti-correlated).
- So the current confidence labels are **execution/process health, not per-function accuracy.**

**Synthesis (the actionable evolution of calibration):** E3 shows a BLIND signal (PAS/CHAOS) predicts result
quality at AUROC ≈0.68–0.72; E5 shows the agent did not yet use it. → **Wire the blind PAS into the per-function
confidence** so the labels track accuracy, not just execution.

## E5-FIX — DONE (wired + validated, SDD): confidence is now accuracy-aware
The gap is now closed for SDD (design: `docs/tier2/sdd_confidence_calibration_design.md`). The orchestrator
emits the CHOSEN domain column's blind PAS into the step (`SDD_BLIND_PAS=…`, GT-free), and
`core8_report.score_function_confidence` caps a cleanly-executed SDD result **high→medium** when that PAS is
above an offline-calibrated threshold (τ=0.0226; GT used ONLY offline to pick τ, never in the live decision;
cap-only, never raises, absent-PAS → unchanged). Reproducible:
`scripts/evolution/calibrate_sdd_pas_confidence.py` + `validate_sdd_confidence_calibration.py`;
tests `tests/test_sdd_confidence_calibration.py` (6, all pass).

**Validation (leakage-free, GT only scores):** the wired label now TRACKS ARI, reversing the E5 uniform-high
finding — **leave-one-out**: kept-"high" results average ARI **0.574** vs capped-"medium" **0.424** (gap **0.15**);
in-sample gap 0.258. The effect is real but modest (calibration n=18); the signal's independent generalization
is E3's AUROC 0.68 (n=207). **Honest limit:** the cap catches spatial-*incoherence* failures (hypothalamic:
PAS 0.25 → medium, ARI 0.09) but not GT-*semantics* mismatches (retina: PAS 0.02 → stays high, yet cell-type
ARI 0.34) — PAS measures coherence, not label semantics. cell_type/deconv calibration is deferred (separate signals).
