# SpatialExplorer — Current Project Status

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


Updated: **2026-06-30** (run19 benchmark + v2 cell_type lift + evolution campaign + SDD calibration wiring — all DONE; next = the paper).

> **Single resume doc: `docs/tier2/HANDOFF.md`** (positioning, metric verdict, three-capability evidence, runtime,
> forward plan). This page is a one-paragraph snapshot only.

## Where the project is

SpatialExplorer is an autonomous, extensible LLM-agent framework for spatial-transcriptomics analysis: for each
step it selects and runs a tool, adapts the configuration to the data (accepting only validated improvements),
and reports a calibrated confidence — all without ground truth. It ships with 8 built-in analysis functions and
accepts new functions/tools by registration; the eight are a starting set, not a limit.

Ground truth is used only offline, once, to calibrate and freeze the confidence/acceptance signals; runs on new
data use no ground truth.

## Status — the science for this phase is COMPLETE

- **run19 official 19-dataset benchmark ✅** (frozen `freeze-run19-20260625`): the agent ran all 19 datasets across
  9 analysis tasks; per-task numbers + all 153 predictive-visualization images are in `docs/tier2/run19_final_results.md`.
- **v2 cell_type update ✅** (only the 3 changed-adapter datasets re-run; the other benchmarks' code is untouched, so
  run19 stands): improved cell-type results; details in `docs/tier2/v2_recheck_results.md`.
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
