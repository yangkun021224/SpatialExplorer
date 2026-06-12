# SpatialExplorer

SpatialExplorer is an Agent framework for spatial-transcriptomics workflows.
The current stage focuses on Core8 route coverage, five-function
paper-aligned representative validation, and Agent tool-selection optimization.

For the current project state, read:

1. `docs/NEXT_CONVERSATION_ENTRY_20260612.md`
2. `docs/README.md`
3. `docs/CURRENT_PROJECT_STATUS.md`
4. `docs/STAGE_REPORT_20260612_REPRESENTATIVE5_CLOSEOUT.md`
5. `docs/NEXT_STAGE_AGENT_SELECTION_OPTIMIZATION_PLAN_20260612.md`

Important boundaries:

- `data/`, `outputs/`, `.venv/`, `.venvs/`, and local vendor/cache payloads are
  not part of the portable source tree.
- Environment reproduction is documented under `docs/environment_freeze/`.
- Current paper-aligned validation scope is 9 active leaderboards; historical
  MERFISH Figure 3B is excluded until paper-exact spot-level truth is verified.
- Representative5 is `5/5` claim-ready but only `5/16` collected paper target
  rows are beaten, so the next technical priority is Agent selection/config
  optimization before full active9 execution.
