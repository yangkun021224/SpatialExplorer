# Optimization Agent on SDD — DLPFC-12 (S3, offline replay of objective_study.json)

> Frozen objective = **PAS-min**, margin **0.02** (PAS units), veto K∈[2,20].
> Per S1 calibration, SDD seed/signal selection is **ceiling-locked**: no blind signal beats
> PAS-min. So the Agent is expected to **revert to the current pipeline's pick on every slice**
> = zero downside, ceiling respected. GT (ARI) shown only to score the BLIND decision.

| slice | K | pas_min ARI (current) | Agent basis | Agent ARI | oracle ARI | SOTA | beat |
|---|--:|--:|---|--:|--:|--:|:--:|
| 151507 | 7 | 0.4011 | reverted_default | 0.4011 | 0.4924 | 0.508 | — |
| 151508 | 7 | 0.4920 | reverted_default | 0.4920 | 0.5027 | 0.571 | — |
| 151509 | 7 | 0.4906 | reverted_default | 0.4906 | 0.5100 | n/a |  |
| 151510 | 7 | 0.5079 | reverted_default | 0.5079 | 0.5087 | 0.496 | ✅ |
| 151669 | 5 | 0.6833 | reverted_default | 0.6833 | 0.6833 | 0.541 | ✅ |
| 151670 | 5 | 0.5576 | reverted_default | 0.5576 | 0.5609 | n/a |  |
| 151671 | 5 | 0.6405 | reverted_default | 0.6405 | 0.6479 | n/a |  |
| 151672 | 5 | 0.6706 | reverted_default | 0.6706 | 0.6706 | n/a |  |
| 151673 | 7 | 0.6477 | reverted_default | 0.6477 | 0.6479 | 0.638 | ✅ |
| 151674 | 7 | 0.5577 | reverted_default | 0.5577 | 0.6630 | n/a |  |
| 151675 | 7 | 0.6003 | reverted_default | 0.6003 | 0.6242 | n/a |  |
| 151676 | 7 | 0.5732 | reverted_default | 0.5732 | 0.6048 | 0.586 | — |

**Reverted to default: 12/12 slices** · accepted a deviation: 0/12.
**Mean ARI** — Agent **0.5685** vs pas_min 0.5685 vs oracle 0.5930.
**Beat SOTA: 3/6** anchored slices.

## Verdict
- **Zero downside confirmed**: Agent mean ARI == pas_min mean ARI (0.5685); it never regressed.
- On SDD the Agent correctly **reverts to default** (the ceiling is real; PAS-min ≈ oracle).
- This is the *control* case for capability #2/#3: the optimizer is provably **safe** where
  there is no headroom. Its *improvement* value is demonstrated on the fidelity axis (S4).
