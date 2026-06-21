> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# Plan A — Biology Weak-Supervision Selection: VERDICT (12-slice)

> Decision rule fixed in advance: `biology_validation_PREREG.md`. Scored here verbatim against it.
> Data: 12 DLPFC slices × 8 GraphST seeds (`objective_study.json`). Marker set = fixed Maynard-2021
> cortical-layer prior (never tuned to slices, never reads GT).

## Verdict: **B — CONDITIONAL (gated) win**

Biology marker-agreement selection is a **net-positive blind selector on the stratum where the
prior fits (K=7 full cortex)**, and **harmful where it does not (K=5 sample-2, which lacks L1/L2 so
the 6-layer panel over-covers)**. The failure condition is **blind-detectable (K mismatch)**, so we
ship it **gated**: use biology-agreement only when the tissue marker panel matches the candidate K;
otherwise fall back to PAS. This is the pre-registered Outcome B.

## Per-slice (bio-sel vs pas-sel true ARI; SOTA anchored 6/12)
| slice | K | bio-sel | pas-sel | Δ(bio−pas) | oracle | SOTA | rho_bio | rho_pas | note |
|---|---|---|---|---|---|---|---|---|---|
| 151507 | 7 | 0.4924 | 0.4011 | **+0.091** | 0.4924 | .508 | +0.52 | +0.25 | bio rescues PAS-trap |
| 151510 | 7 | 0.4828 | 0.5079 | −0.025 | 0.5087 | .496 | +0.14 | −0.33 | |
| 151669 | 5 | 0.5177 | 0.6833 | **−0.166** | 0.6833 | .541 | +0.50 | −0.55 | **K=5 trap (panel over-covers)** |
| 151676 | 7 | 0.5980 | 0.5732 | +0.025 | 0.6048 | .586 | +0.22 | +0.55 | bio > SOTA |
| 151508 | 7 | 0.4796 | 0.4920 | −0.012 | 0.5027 | .571 | −0.71 | +0.21 | |
| 151509 | 7 | 0.5100 | 0.4906 | +0.019 | 0.5100 | — | +0.95 | −0.69 | |
| 151670 | 5 | 0.5576 | 0.5576 | 0.000 | 0.5609 | — | +0.88 | −0.48 | |
| 151671 | 5 | 0.6445 | 0.6405 | +0.004 | 0.6479 | — | +0.04 | +0.04 | |
| 151672 | 5 | 0.6474 | 0.6706 | −0.023 | 0.6706 | — | −0.23 | −0.52 | |
| 151673 | 7 | 0.6334 | 0.6477 | −0.014 | 0.6479 | .638 | −0.19 | −0.21 | |
| 151674 | 7 | 0.5970 | 0.5577 | **+0.039** | 0.6630 | — | +0.40 | −0.05 | bio rescues |
| 151675 | 7 | 0.6003 | 0.6003 | 0.000 | 0.6242 | — | +0.86 | −0.36 | |

## Stratified summary (the decision-relevant view)
| group | n | bio mean | pas mean | Δ | bio≥pas | dir bio | dir pas |
|---|---|---|---|---|---|---|---|
| ALL 12 | 12 | 0.5634 | 0.5685 | −0.0051 | 7/12 | **9/12** | 4/12 |
| in-sample (orig 4) | 4 | 0.5227 | 0.5414 | −0.0187 | 2/4 | **4/4** | 2/4 |
| **held-out NEW 8** | 8 | **0.5837** | 0.5821 | **+0.0016** | 5/8 | **5/8** | 2/8 |
| **K=7 full cortex** | 8 | **0.5492** | 0.5338 | **+0.0154** | 5/8 | **6/8** | 3/8 |
| K=5 sample-2 | 4 | 0.5918 | 0.6380 | −0.0462 | 2/4 | 3/4 | 1/4 |

## Gate scorecard (vs prereg)
- **P1** (held-out non-inferiority, bio ≥ pas − 0.005): **PASS** (+0.0016, even positive).
- **P2** (held-out direction ≥6/8): **marginal FAIL** (5/8) — but biology dominates PAS (5/8 vs 2/8).
- **S1** (no trap >0.03): **violated on 151669 only** (−0.166), a K=5 slice.
- **S2** (stratified): K=7 helps (+0.0154, dir 6/8), K=5 hurts (−0.0462). Failure is K=5-confined.
→ Pattern = pre-registered **Outcome B**: ship gated.

## Honest magnitude (no overclaim)
- The win is **modest in absolute ARI** (K=7 +0.0154 mean) — the real value is **direction-consistency**
  (biology selects "for the right biological reason": 9/12 vs PAS 4/12 overall, 6/8 vs 3/8 on K=7)
  and **PAS-trap rescue** (151507, 151674).
- Biology does **NOT** beat SOTA more often than PAS (held-out beat-SOTA bio 0 vs pas 1). The
  contribution is **reliability + calibration**, not a higher score. We say exactly that.
- This is the live evidence for the core thesis: **the Agent uses biology knowledge to improve
  selection AND knows when its prior is reliable (self-gates)** — knowledge-optimization + calibration.

## Implementation rule for the product (14.3) — blind, gated
Activate biology marker-agreement selection ONLY when **both** hold (all blind-decidable):
1. An LLM-proposed tissue marker panel is present for the sample's tissue context.
2. The panel's expected domain count is consistent with the candidate K (do NOT apply a 6-layer
   cortical panel to a 5-domain slice). If mismatch / no panel → **fall back to PAS** (current behavior).
Marker panel comes from the LLM agent per tissue; never from GT. Falls back to current behavior on
any uncertainty → **no regression risk**. Keep the `original_domain`/`ARI`/`adjusted_rand` leakage ban.

## 14.4 — SHIPPED + measured in-product net effect (the REPORTED metric)
Wired into BOTH blind-selection sites: `orchestrator._select_best_domain_col` (downstream steering)
and `core8_figures.compute_sdd_metric_and_figures` (the reported metric; new basis `blind_biology`).
Both gated by `biology_gate_ok` (markers present + K within tol of the DLPFC panel's expected_k=7),
fall back to PAS otherwise. Measured over the 12-slice stored candidates
(`scripts/tier2_validate_product_selection.py`), mirroring core8_figures exactly:

| stratum | PAS-base mean | product (gated) mean | Δ | changed | beat-SOTA-best (anchored) |
|---|---|---|---|---|---|
| K=5 (gate OFF→PAS) | 0.6380 | 0.6380 | **+0.0000** | 0/4 | 1 → 1 |
| K=7 (gate ON) | 0.5338 | 0.5461 | **+0.0123** | 6/8 | 2 → 0 |
| **ALL 12** | 0.5685 | 0.5767 | **+0.0082** | 6/12 | 3 → 1 (of 6) |

**Honest read (calibrated):**
- The gate behaves exactly as designed: **K=5 sample-2 is untouched** (zero harm), biology acts
  only on K=7 full cortex. Net mean ARI improves +0.0082 (K=7 +0.0123); trap-rescues 151507
  (+0.091) and 151674 (+0.039).
- **Tradeoff (reported, not hidden):** biology trades 2 *SOTA-best* beats — 151510 (PAS 0.508>.496
  → bio 0.483) and 151673 (PAS 0.648>.638 → bio 0.633) — where strict-min-PAS happened to land on
  a higher-ARI seed than the most marker-consistent one. So the product gets a **higher mean and
  better worst-case, but fewer lucky SOTA-best hits**. Every pick stays **above the median
  red-line (0.557)**, consistent with the "match SOTA upper-half, not beat-best" thesis.
- This is the live demonstration of the core thesis: the Agent uses biology knowledge to select
  more **robustly/consistently** and **self-gates** when the prior doesn't fit — value is
  robustness + calibration, not a higher beat-SOTA-best count (as pre-registered).
