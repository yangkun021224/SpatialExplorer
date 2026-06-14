# SpatialExplorer Current Project Status

Updated: 2026-06-14 clean handoff.

## Status

The previous paper-best reproduction thread is stopped and closed. The next
task should start from a fresh user-defined scope.

Only one result document is retained for the stopped stage:

```text
docs/leaderboard10_20260609/PAPER_BEST_STAGE_CLOSEOUT_20260614.md
```

## Retained Paper-Best Wins

Matching paper-best target wins retained at closeout:

| leaderboard | tool | metric | Agent result | paper target |
|---|---|---:|---:|---:|
| `svg_02_10x_visium_human_heart_mi` | SPARK-X | auPRC | `0.9981982010919942` | `0.996346197132054` |
| `sdd_istbench_dlpfc_block_f` | STAligner | NMI | `0.6305333333333333` | `0.605433` |
| `sdd_istbench_dlpfc_block_f` | STAligner | GC | `0.9899409334919961` | `0.984333` |

All other completed, failed, below-target, or interrupted lanes are summarized
only in the closeout document and are not active work.

## Closeout Counts

```text
registry_tools=150
core8_agent_matrix_rows=94
active9_unique_paper_best_tools=19
active9_registry_coverage=19/19
active9_runner_or_adapter_available=19/19
```

The 94-row Core8 Agent/tool matrix is not the same object as the 150-tool
registry. These counts were retained as stage facts; future work should verify
current code before making a new claim.

## Cleanup Performed

- `outputs/` was cleared. Old experiment artifacts are not retained.
- Historical docs, generated audit JSON/CSV files, old strategy folders, and
  old handoff files were removed from `docs/`.
- `scripts/` and `tests/` were inspected for old paper-best/all-feasible
  temporary files; none remained after the previous cleanup, so they were left
  untouched.
- Core code was not modified as part of this cleanup.
- `.gitignore` now ignores `data/raw_external/`.

## Next Task Rule

Start from the new user task, not from old unfinished experiments. Do not run
real benchmarks, modify core code, or restore deleted historical outputs unless
the new task explicitly requires it.
