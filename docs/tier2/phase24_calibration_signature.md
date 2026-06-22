# Phase 24 · Calibration signature — capability #3 evidence (SDD blind signals)

> Reproduce: `PYTHONPATH=src python3 scripts/phase24_calibration_signature.py`
> → writes `docs/tier2/phase24_calibration_signature.json`.
> Data: `docs/tier2/objective_study.json` — one tool (GraphST), **12 DLPFC slices × 8 seeds = 96
> (slice, seed) points**, each with the GT metric (`ari`) + 5 blind signals
> (`pas, emb_sil, expr_sil, marker, balance`).

## What this measures
For each blind quality signal, how well it predicts the ground-truth ARI. This is the evidence that
the optimization agent's **chosen** signal is *calibrated* and the **rejected** ones are *confounded*.
Two Spearman correlations per signal:

- **pooled ρ** — over all 96 points. **Confounded by slice difficulty** (an easy slice has high ARI
  *and* high silhouette), so a high pooled ρ can be a Simpson's-paradox trap.
- **within-slice ρ** — mean of per-slice ρ (8 seeds each). Controls for slice difficulty; this is the
  granularity at which a blind decision is actually made, so it is the **honest** measure.

## Result

| signal | pooled ρ | within-slice ρ | sign ok | confound gap |
|---|--:|--:|:--:|--:|
| **pas** | −0.051 | **−0.179** | ✅ | −0.127 |
| emb_sil | **0.769** | 0.130 | ✅ | **0.638** |
| marker | −0.031 | −0.167 | ❌ | −0.136 |
| expr_sil | 0.016 | −0.108 | ❌ | −0.092 |
| balance | 0.516 | −0.052 | ❌ | 0.464 |

*sign ok = within-slice ρ has the expected sign (PAS lower=better → negative; others higher=better →
positive). confound gap = |pooled ρ| − |within ρ|; large positive = pooled is misleading.*

## Reading it
1. **PAS is the best-calibrated signal within-slice** — correct sign and the largest magnitude
   (−0.179). This validates the agent's PAS choice (consistent with SDMBench: PAS↓ tracks quality).
   Its confound gap is *negative* (pooled −0.05 understates the within-slice signal), i.e. PAS is the
   opposite of a confound trap.
2. **emb_sil and balance are confound traps** — pooled ρ 0.769 / 0.516 look like excellent blind
   signals, but collapse to 0.130 / −0.052 within-slice (gaps 0.638 / 0.464). They track slice
   *difficulty*, not solution *quality*. A naive (pooled) calibration would wrongly prefer emb_sil
   over PAS; our **within-dataset** calibration correctly keeps PAS. Same rigor that rejected
   `js_align` cross-dataset (Goodhart): a signal is only trusted if it predicts GT at the decision
   granularity, not in a confounded pool.
3. **Modest within-slice magnitudes quantify a real ceiling.** Across seeds of one tool, ARI variation
   is largely irreducible noise no blind signal can fully track (best |ρ| ≈ 0.18). This is *why* the
   accept-revert gate conservatively reverts to default when no signal clears margin (the SDD 12/12
   revert behaviour) — the agent does not pretend to a precision the signals don't support.

## Honesty boundary (do not over-read)
This study varies **(slice, seed) for ONE tool**, so it measures **seed-level** calibration. The agent's
production lever is **tool selection** (graphst vs banksy vs stagate …), whose calibration is validated
separately: cross-tool **PAS-min ≈ oracle** (`selection_shadow_ranking` / the SDD report). Seed-level
ceiling ≠ tool-selection ability — the agent blind-picks the best *tool* well; it does not claim to
blind-pick the best *seed*.

## NM relevance
This is the capability-#3 "money" evidence: a **calibration methodology** (within-dataset signal–GT
correlation) that (a) selects the right signal (PAS), (b) *rejects* plausible-but-confounded signals
(emb_sil/balance pooled, js_align cross-dataset), and (c) honestly bounds itself (reverts under the
seed-level ceiling). Calibrated honesty over universal-beat — the project's stated positioning.
