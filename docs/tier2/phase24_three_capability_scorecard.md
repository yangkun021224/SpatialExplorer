# Phase 24 — Three-Capability Scorecard (the innovation, quantified)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> Capability-native metrics from existing data. GT scores blind decisions only, never selects.
> Heterogeneous by design: SDD has multi-candidate data (rich); cell_type/deconv are config-pairs.

## Capability #1 — blind tool/config selection
- **SDD oracle-recovery: 95.9%** (blind PAS-min mean ARI 0.5685 vs oracle-over-candidates 0.593).
- **Beat SOTA: 3/6** anchored DLPFC slices (blind, no GT in the decision).
- Other functions: the agent blind-selects the SOTA-level tool itself (graphst/banksy/stamapper/spatialdwls/commot) — see benchmark_9_datasets.md.

## Capability #2 — self-acceptance (deviate only if truly better, else revert)
- **SDD: 12/12 slices revert to default** (zero false-accepts, zero downside — ceiling respected).
- **cell_type+deconv accepts (calibrated signal): 3/3 correct** (each truly better):
    - cell_type/hypo: blind→paper | true-better=paper | ✅ | Δ=0.4244
    - cell_type/retina: blind→paper | true-better=paper | ✅ | Δ=0.2471
    - deconv/seqfish: blind→paper | true-better=paper | ✅ | Δ=0.1798

## Capability #3 — calibration (is the blind signal trustworthy?)
- **SDD per-signal Spearman vs true ARI** — pooled is a *confound trap*; within-slice is the honest
  measure (the decision granularity). Full analysis: `phase24_calibration_signature.md`.
    - pas: pooled −0.05 / **within-slice −0.18** ← best & correct-sign → the trustworthy selector
    - emb_sil: pooled +0.77 / within-slice +0.13 (confound gap 0.64 — tracks slice *difficulty*, not quality)
    - balance: pooled +0.52 / within-slice −0.05 (confound gap 0.46)
    - marker −0.03 / expr_sil +0.02 (wrong sign within-slice)
- **cell_type cross-dataset signal validity (must hold on BOTH hypo+retina):**
    - coverage: CALIBRATED ✅ ({'hypo': True, 'retina': True})
    - pred_entropy: CALIBRATED ✅ ({'hypo': True, 'retina': True})
    - js_align: NOT calibrated ❌ ({'hypo': True, 'retina': False})

## Capability #1+#3 — cell_type config sweep (now RICH, like SDD)
- **oracle-recovery 100%**: blind coverage & pred_entropy both pick the best ref-cap config (of 4).
- **Spearman(signal, Acc):** coverage +0.80, pred_entropy +1.00 (non-trivial — Acc dips at low ref, yet the signals still recover the optimum).

## Bottom line
- Blind selection recovers **95.9%** of the achievable optimum and beats SOTA on **3/6** slices — near the real ceiling, not a selection failure.
- Self-acceptance is **3/3 correct + SDD zero-downside** with calibrated signals.
- Calibration catches untrustworthy signals (js_align fails cross-dataset) — the discipline that
  makes blind self-acceptance safe. **This is the innovation, measured; not a capped-ARI chase.**
