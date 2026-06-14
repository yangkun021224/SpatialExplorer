# SpatialExplorer Docs

Updated: 2026-06-14 clean handoff.

This docs directory has been reduced for the next task. Old paper-best
runlogs, all-feasible planning artifacts, generated audit JSON/CSV files,
archived strategy notes, and historical output references were removed so they
do not steer the next stage.

## Read First

1. `docs/NEXT_CONVERSATION_ENTRY_20260612.md`
2. `docs/CURRENT_PROJECT_STATUS.md`
3. `docs/leaderboard10_20260609/PAPER_BEST_STAGE_CLOSEOUT_20260614.md`
4. `docs/DATASETS.md`
5. `docs/ENVIRONMENT_AND_REPRODUCING.md`

## Retained Files

```text
docs/README.md
docs/CURRENT_PROJECT_STATUS.md
docs/NEXT_CONVERSATION_ENTRY_20260612.md
docs/DATASETS.md
docs/ENVIRONMENT_AND_REPRODUCING.md
docs/leaderboard10_20260609/README.md
docs/leaderboard10_20260609/PAPER_BEST_STAGE_CLOSEOUT_20260614.md
```

## Current Boundary

- Previous paper-best reproduction work is closed.
- The only retained result summary is
  `docs/leaderboard10_20260609/PAPER_BEST_STAGE_CLOSEOUT_20260614.md`.
- Do not resume Representative5 all-feasible, top3 paper-tool expansion, or
  interrupted paper-best jobs unless a new task explicitly asks for that scope.
- `outputs/` was cleared during this cleanup. It is local experiment storage,
  not a source of truth.
- `scripts/` and `tests/` were not modified during this cleanup because they
  are executable development and verification assets.
- Core code under `src/`, `baselines/`, registry, runners, and adapters was not
  modified during this cleanup.

## Counts At Closeout

```text
registry_tools=150
core8_agent_matrix_rows=94
active9_unique_paper_best_tools=19
active9_registry_coverage=19/19
active9_runner_or_adapter_available=19/19
```

These are closeout counts, not a new validation run. Re-check current code if a
future task depends on exact registry or runner state.
