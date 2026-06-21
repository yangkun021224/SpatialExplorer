# SpatialExplorer — Current Project Status

Updated: **2026-06-21** (honest-calibration close-out + cleanup).

## Where the project is

The product is a blind LLM agent that runs the 8 core spatial-transcriptomics
functions end-to-end on **novel data with no ground truth**. The benchmarks are a
**capability certificate**, not the goal.

**Honest metric verdict (frozen 2026-06-21):** 1 nominal beat (cell_type-hypothalamic
0.8843 > 0.863) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag. The
earlier "7 supers" was retracted after a rigorous cross-check vs the original papers +
`data/datasets/targets/`. The real, defensible claim is **"blind selection matches
SOTA, not universally beats it."**

> Single source of truth for the verdict: `docs/tier2/benchmark_9_datasets.md`.
> Per-metric evidence: `findings.md`. **Resume from `docs/tier2/HANDOFF.md`.**

## Current main line (Phase 24)

Three blind capabilities are the product; metrics certify them:
1. **Selection** — pick the right tool blind (validated).
2. ⭐ **Adaptive optimization** — a new "optimizer Agent" that tunes algorithm config
   to dataset features, self-assesses blind, keeps only validated gains, else reverts
   to default (zero downside). **This is the headline innovation being built now.**
3. **Calibration** — know how good a result is without GT.

Honesty boundary (non-negotiable): GT is used **once, offline, across the whole
benchmark set** to validate the blind acceptance signals, then frozen; novel-data runs
are 100% blind. This is standard ML validation, not per-dataset answer-peeking.

## Cleanup performed (2026-06-21)

- `outputs/` cleared (14 GB of aborted partial first-pass runs; regenerable, gitignored).
- Removed 10 superseded/stale docs (the retracted "7 supers / Plan-A / Phase-15"
  narrative); their content is preserved in git history and the load-bearing facts were
  folded into `HANDOFF.md`.
- `docs/tier2/` reduced to 3 authoritative docs (HANDOFF, benchmark_9_datasets,
  benchmark_9_wiring_checklist). Root docs: README, findings, progress, task_plan.
- Working tree clean; env reproducibility package (16 GB) retained untouched.

## Next task rule

Start from `docs/tier2/HANDOFF.md` → Phase 24 (P1 tool-fidelity audit first, read-only).
No new full benchmark run until the optimizer-Agent design is approved and the
blind acceptance signals are calibrated. Never break blind selection, peek at GT, or
swap datasets to inflate metrics.
