# SpatialExplorer Next Conversation Entry - 2026-06-14

This is the clean entry point after closing the stopped paper-best
reproduction stage.

## Read Order

1. `docs/CURRENT_PROJECT_STATUS.md`
2. `docs/README.md`
3. `docs/leaderboard10_20260609/PAPER_BEST_STAGE_CLOSEOUT_20260614.md`
4. `docs/DATASETS.md`
5. `docs/ENVIRONMENT_AND_REPRODUCING.md`

## Hard Boundary

- Do not resume Representative5 all-feasible, top3 paper-tool expansion, or
  interrupted paper-best jobs by default.
- Do not treat smoke or simulated outputs as publishable real-data metrics.
- Use real benchmark data under `data/datasets/` for any future publishable
  metric run.
- `outputs/` was cleaned and should be treated as scratch storage.
- Core code must not be changed unless the new task explicitly asks for code
  work.

## Retained Stage Facts

```text
registry_tools=150
core8_agent_matrix_rows=94
active9_unique_paper_best_tools=19
active9_registry_coverage=19/19
active9_runner_or_adapter_available=19/19
```

Retained matching paper-best target wins:

- SPARK-X auPRC on `svg_02_10x_visium_human_heart_mi`.
- STAligner NMI on `sdd_istbench_dlpfc_block_f`.
- STAligner GC on `sdd_istbench_dlpfc_block_f`.

Details are in
`docs/leaderboard10_20260609/PAPER_BEST_STAGE_CLOSEOUT_20260614.md`.
