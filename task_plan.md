# SpatialExplorer — Task Plan (forward-looking · updated 2026-06-30: run19 + v2 + evolution + calibration all DONE, next = paper)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> Current status, metric verdicts, three-capability evidence → see `docs/tier2/HANDOFF.md` (the single relay entry point).
> This file keeps only the **north star + hard constraints + completed-phase summary + forward plan (R3–R5)**. Historical detail is in the git history.

## 0. North star
The product = an autonomous LLM agent that runs 8 functions end-to-end on unfamiliar data / no GT / no leaderboard. Metrics are a "certificate" of capability.
Targeting **Nature Methods**: the selling point = three blind capabilities (tool selection / tailored tuning + self-acceptance / calibration), with the honest claim "match SOTA, beat it where information permits, and safely revert to default where not".

## 1. Hard constraints (must not be violated)
- ≤2 parallel GPUs (prevent reboot), nohup (prevent disconnection), commit each phase.
- Never: hand-edit outputs / peek at GT for decisions / swap datasets to game scores / break blind selection / GT threshold tuning (leakage red line).
- The product runs to completion autonomously: fix "the code that causes the shortcoming" → rerun; no patches, no hand-filling results.
- GT only calibrates blind signals offline, once, across the entire benchmark set → freeze → 100% blind runs on unfamiliar data.
- Download >2min → stop, give the user a URL manifest (download protocol).

## 2. Completed (Phase 24, 2026-06-22)
- **P1 audit / P2 fidelity resolver / P2.5 optimization agent / P3 clean full run / calibration evidence** — all ✅.
- Metrics: 8/9 match/beat/approach; CCI-MOSTA after the species bug fix 0.21→0.392 (+87%).
- Three capabilities quantified: #1 oracle-recovery 95.9% + beat 3/6; #2 self-acceptance 3/3 correct + SDD 12/12 zero downside; #3 calibration caught two traps (pooling confound / cross-dataset Goodhart).
- See `docs/tier2/HANDOFF.md` §1–3 + the 9 evidence documents.

## 2b. Completed (run4+VLM+run19 wrap-up, 2026-06-26)
- **run4 (8 datasets) reproduction + major VLM predictive-visualization overhaul ✅**; **freeze tag `freeze-run19-20260625` (fe5d25c)**.
- **run19 official 19-dataset benchmark ✅ (19/19 rc=0, no failures; self-healing supervisor ran to completion, MOSTA had one gateway hang → cleared and reran cleanly)**: 9 benchmarks **5 beat/match · 3 defensible lags · 1 deferred**; DLPFC-12 blind mean ARI 0.5814>0.557 (blind selection equals oracle on 11/12 slices); SVG 17/18 beat HVG; cell_type retina 0.874/hypo 0.8578; deconv JSD 0.1476; CCI-MOSTA 0.4638.
- **All 153 VLM images verified**: cards 18/19 accurate, watermark 19/19, GRN abstract 19/19 (the only defect: the degenerate-SDD "6-domain" fallback on seqfish). See `docs/tier2/run19_final_results.md`.

## 2c. Completed (2026-06-30) — v2 + evolution + calibration wiring + cleanup
- **v2 cell_type lift ✅**: re-ran only the 3 changed-adapter datasets → retina 0.8787 / hypo 0.8822 (both now BEAT STAMapper 0.863); other 7 benchmarks' code untouched → run19 stands. `docs/tier2/v2_recheck_results.md`.
- **Evolution campaign ✅** (leakage-free, verifier-audited, 78 datasets/3 suites + held-out MERFISH): selector is already platform-adaptive + provably pool-optimal; real evolution = grow toolbox + wire calibration. `docs/tier2/evolution/SUMMARY.md`.
- **Calibration WIRED for SDD ✅** (R4 §4-item-2 below, done): blind PAS → per-function confidence cap (E3→E5 gap closed, `16e04f6`); leave-one-out shows confidence now tracks ARI. Confidence-label-only → no benchmark change, no re-run.
- **R4 real no-GT deployment ✅**: 6 tissues, leakage-free plausibility. `docs/tier2/r4_deployment_case_study.md`.
- Outputs pruned ~15G (old/intermediate reproducible results); `outputs/` = final_19_benchmark + r4_deployment + evolution_campaign only.

## 3. Forward plan
### R5 — manuscript + model schematic (★ CURRENT next step)
- The model architecture/schematic diagram + manuscript (three capabilities = methodological innovation) + reproducible-package finalization. Do NOT re-run baselines (run19 numbers stand). Fallback venues: Nat Commun / Genome Biology.
- Paper scaffold: `docs/tier2/paper_outline.md`; "limits & evolution" section: `docs/tier2/evolution/SUMMARY.md`.

## 4. Optional / deferred (not required for the paper)
- Grow the SDD toolbox (add NicheCompass/ADEPT/BayesSpace specialists) to close the last ~0.03–0.06 ARI to oracle (evolution E1/E2). Marginal + integration risk; documented as the concrete future "evolution" lever.
- Extend the calibration wiring beyond SDD (cell_type coverage+entropy / deconv prop_entropy) — SDD done; others deferred (separate signals, separate validation).

## 5. Error log (lessons learned)
- The old "7 beats" = a wrong baseline row + protocol deviation (SVG best-of-two) + same-tool category confusion → all retracted.
- Hand-patching notebooks / writing scripts to fill in prediction figures = helping the product cheat → corrected, switched to "fix code + rerun".
- Pooled correlation is a trap (emb_sil pooled 0.77 → within-slice 0.13) → calibration must be done at decision granularity (within-dataset).
