# SpatialExplorer Docs

Updated: **2026-06-21** (honest-calibration close-out + cleanup).

## Read first (current)

1. **`tier2/HANDOFF.md`** — single resume doc: positioning, optimizer-Agent design, runtime.
2. `tier2/benchmark_9_datasets.md` — authoritative 9-metric verdict (1 beat + 3 match + 5 lag).
3. `CURRENT_PROJECT_STATUS.md` — one-page status + cleanup record.
4. `DATASETS.md`, `ENVIRONMENT_AND_REPRODUCING.md` — data + environment reference.
5. `tier2/benchmark_9_wiring_checklist.md` — operational wiring for the benchmark run.

Root-level: `../findings.md` (evidence), `../task_plan.md` Phase 24 (plan), `../progress.md` (timeline),
`../data/datasets/targets/` (same-protocol leaderboard truth source).

## Boundary

- Current positioning is **blind capability (selection + adaptive optimization +
  calibration); metrics certify, they are not the goal.** The retracted "7 supers /
  paper-best / Plan-A / Phase-15" narrative was removed 2026-06-21 (recoverable in git
  history); load-bearing facts were folded into `tier2/HANDOFF.md`.
- `outputs/` is local, gitignored, regenerable — not a source of truth.
- `src/`, `baselines/`, runners, and adapters are unchanged by documentation cleanup.
- Dated folders (`archive/`, `leaderboard10_20260609/`, `environment_freeze/`) are
  historical archive, not active work.
