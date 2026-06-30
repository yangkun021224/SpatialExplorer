# E3 — Can the agent know (BLIND) when its tool result is unreliable? (calibrated honesty)

A blind agent that can't always pick the best tool (E1/E2) should at least KNOW when it is likely unreliable —
so it can lower confidence / abstain. We tested whether the BLIND spatial-domain quality signals (PAS, CHAOS —
no GT) predict a poor result (low ARI), on iSTBench's 207 (method × dataset) records.

| signal | relation to ARI | predicts a low-ARI ("bad") result |
|---|---|---|
| PAS (blind) | Spearman −0.358 | 5-fold AUROC **0.685** |
| PAS + CHAOS (blind) | — | 5-fold AUROC **0.686** |

**Result:** the blind signal predicts result quality at AUROC ≈ 0.69 (clearly above chance 0.5). So the agent
has a real, data-driven basis to **calibrate its confidence and abstain** when the blind signal is poor — even
though it cannot reliably pick the single best tool (E1). This supports the project's "calibrated honesty"
pillar: the confidence labels (high/medium/low) are grounded in a signal that genuinely tracks reliability.

Artifacts: `scripts/evolution/` (analysis inline). Honest scope: AUROC 0.69 is *useful, not perfect* — the
agent's confidence is informative but not a guarantee; reported as such.
