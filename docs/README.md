# SpatialExplorer Docs

Updated: **2026-06-22** (Phase 24 complete + phase wind-down).

## Read first (current)

1. **`tier2/HANDOFF.md`** — single resume doc: positioning, metric verdict, three-capability evidence, runtime, forward plan.
2. `tier2/benchmark_9_datasets.md` — authoritative 9-metric verdict.
3. `CURRENT_PROJECT_STATUS.md` — one-page snapshot.
4. `DATASETS.md`, `ENVIRONMENT_AND_REPRODUCING.md` — data + environment reference.
5. `tier2/` Phase-24 evidence (P1 audit / P2.5 optimizer / P3 results / scorecard / calibration ×2) + `benchmark_9_wiring_checklist.md`.

Root-level: `../task_plan.md` (forward plan R3–R5), `../data/datasets/targets/` (same-protocol truth source).

## Boundary

- Current positioning is **blind capability (selection + adaptive optimization +
  calibration); metrics certify, they are not the goal.** Verdict: **8/9 match-or-beat-or-close**
  (CCI-MOSTA improved 0.21→0.392 via a species-bug fix). The retracted "7 supers" narrative and the old
  per-phase logs (`findings.md`, `progress.md`) were removed in the 2026-06-22 wind-down (recoverable in
  git history); load-bearing facts are in `tier2/HANDOFF.md`.
- `outputs/` is local, gitignored, regenerable — not a source of truth.
- `src/`, `baselines/`, runners, and adapters are unchanged by documentation cleanup.
- Dated folders (`archive/`, `leaderboard10_20260609/`, `environment_freeze/`) are
  historical archive, not active work.
