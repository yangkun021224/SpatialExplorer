# SpatialExplorer — Current Project Status

Updated: **2026-06-30** (run19 benchmark + v2 cell_type lift + evolution campaign + SDD calibration wiring — all DONE; next = the paper).

> **Single resume doc: `docs/tier2/HANDOFF.md`** (positioning, metric verdict, three-capability evidence, runtime,
> forward plan). This page is a one-paragraph snapshot only.

## Where the project is

The product is a blind LLM agent that runs the 8 core spatial-transcriptomics functions end-to-end on **novel data
with no ground truth**. Benchmarks are a **capability certificate**, not the goal. The innovation is three blind
capabilities: **(1) tool selection, (2) adaptive config + self-acceptance (zero downside), (3) calibration.**

**Honesty boundary (non-negotiable):** GT is used **once, offline, across the whole benchmark set** to
calibrate/freeze the blind acceptance/confidence signals, then never again; novel-data runs are 100% blind.

## Status — the science for this phase is COMPLETE

- **run19 official 19-dataset benchmark ✅** (frozen `freeze-run19-20260625` / fe5d25c): 9 competition benchmarks =
  **5 beat-or-match · 3 defensible lags · 1 deferred**. SDD DLPFC-12 blind mean ARI **0.5814 > paper 0.557**;
  SVG beats HVG 17/18; honest deconv JSD 0.1476 (do NOT chase 0.064); CCI-MOSTA 0.4638. All 153 VLM images verified.
- **v2 cell_type lift ✅** (only the 3 changed-adapter datasets re-run; other 7 benchmarks' code untouched → run19
  stands): **retina 0.8787, hypothalamic 0.8822 — both now BEAT STAMapper 0.863.** (`docs/tier2/v2_recheck_results.md`)
- **Evolution campaign ✅** (leakage-free, verifier-audited): the blind selector is already platform-adaptive +
  provably pool-optimal (generalizes to held-out MERFISH); real evolution = grow the toolbox + wire calibration.
  (`docs/tier2/evolution/SUMMARY.md` — the paper's "limits & evolution" section.)
- **Calibration WIRED for SDD ✅** (E3→E5 gap closed, `16e04f6`): the chosen column's blind PAS now caps a clean
  SDD result high→medium in the low-reliability range; leave-one-out shows confidence now tracks ARI (0.574 vs
  0.424), reversing the E5 uniform-high. Confidence-label-only — no benchmark number changed.
- **R4 real no-GT deployment ✅** (6 tissues). Full suite net-zero (40 pre-existing meta-fails / 1790 passed).

## Next
**The paper: model architecture/schematic diagram + manuscript.** Do NOT re-run baselines (run19 numbers stand).
See `docs/tier2/HANDOFF.md` (latest wrap-up) + `docs/tier2/paper_outline.md`.
