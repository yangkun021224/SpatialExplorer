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
quality at AUROC ≈0.68–0.72; E5 shows the agent does not yet use it. → **Wire the blind PAS/CHAOS into the per-function
confidence** so the labels track accuracy, not just execution. This is a concrete, leakage-free improvement to
the "calibrated honesty" pillar — the signal exists, it just needs to be connected. Honest gap, honest fix.
