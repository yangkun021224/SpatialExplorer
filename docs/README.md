# SpatialExplorer Docs

更新时间：2026-06-12 next-conversation handoff closeout

This docs tree is organized around the current Core8/Agent route coverage,
real-data smoke evidence, environment reproduction boundary, and the active
9 paper-aligned leaderboard validation scope. The directory
`docs/leaderboard10_20260609/` keeps its historical name, but
`deconv_merfish_figure3b` is no longer part of the active validation scope.

For a new API key or a new conversation, start from
`docs/NEXT_CONVERSATION_ENTRY_20260612.md`. It is the current single-entry
handoff and explains what to read next, what is current evidence, and what must
not be overclaimed.

## Read First

1. `docs/NEXT_CONVERSATION_ENTRY_20260612.md`
2. `docs/STAGE_CLOSEOUT_20260611.md`
3. `docs/STAGE_REPORT_20260612_REPRESENTATIVE5_CLOSEOUT.md`
4. `docs/NEXT_STAGE_AGENT_SELECTION_OPTIMIZATION_PLAN_20260612.md`
5. `docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md`
6. `docs/CURRENT_PROJECT_STATUS.md`
7. `docs/NEXT_API_DETAILED_HANDOFF_CURRENT.md`
8. `docs/GIT_STATUS_CLEANUP_PLAN_20260612.md`
9. `docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md`
10. `docs/leaderboard10_20260609/AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`
11. `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
12. `docs/leaderboard10_20260609/README.md`
13. `docs/environment_freeze/consolidation_20260608/reproduction_boundary.md`
14. `docs/environment_freeze/consolidation_20260608/full_tool_smoke_after_all_rfixes_20260609.md`
15. `docs/FIVE_FUNCTION_AGENT_COMPLETION_CRITERIA.md`
16. `docs/ENVIRONMENT_CLEANUP_20260612.md`

## Current Counts

Current Agent/tool matrix:

```text
functions=8
tool_rows=94
agent_connected=82
proxy_or_fallback_rows=5
metric_evidence=74
needs_agent_route=0
blocked_or_environment_only=8
```

Latest full tool smoke:

```text
tools_tested=140
pass=136
fail=0
skip=4
```

The four skipped rows are network/geoblock checks, not local install failures.
The stale `docs/tool_strategy/TOOL_TAXONOMY_139.md` historical document has
been deleted; current registry-level docs are generated from the 140-tool
`tools.json`.

Active leaderboard validation status:

```text
active_leaderboards=9
dataset_metric_audit=passed
target_rows_total=191
excluded_from_active_scope=deconv_merfish_figure3b
representative_real_runs=5/5 claim-ready evidence, not 5/5 paper-best wins
representative_paper_targets_beaten=5/16
representative_top1_metric_best_hit=1/5
representative_topN_metric_best_coverage=5/5
full_active9_real_run_started=false
next_action=all_feasible_tool_sweep_preflight_plan_before_expensive_runs
```

## Current Scope

The primary benchmark-analysis scope is five functions:

- spatial domain detection
- spatial variable genes
- cell type annotation
- deconvolution
- cell communication

QC, Pathway, and GRN are tracked for route coverage and evidence boundaries,
but they are not part of the current paper-ranking comparison requirement.

## Evidence Boundaries

- `docs/AGENT_TOOL_GAP_MATRIX_20260606.md` and
  `docs/agent_tool_gap_matrix_20260606.v1.json` are the current per-tool route
  source of truth.
- `docs/CORE8_FUNCTION_STATUS_MATRIX.md` and
  `docs/core8_function_status_matrix.v1.json` are retained as older
  bridge/function evidence and are not the current per-tool route authority.
- `docs/leaderboard10_20260609/` is the current paper-ranking comparison
  package despite its historical directory name. The active validation scope is
  the 9-scope audit in `AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`;
  the older 10-scope manifest remains provenance only.
- `docs/CORE7_FRESH_FULL70_SUMMARY_20260609.md` is the current readable
  summary of the latest fresh real-data Agent contracts.
- `docs/CORE7_TOOL_AUTHENTICITY_AUDIT_20260608.md` is the stricter route
  authenticity audit; it separates bounded original execution, retained
  prediction validation, proxy/fallback rows, and missing-resource rows.
- `docs/STAGE_CLOSEOUT_20260611.md` is the cleanup and preservation boundary
  for this stage. Older closeout and pilot notes are superseded history and
  should not be used as current status.
- `docs/GIT_STATUS_CLEANUP_PLAN_20260612.md` is the git-status cleanup
  boundary. The current dirty worktree contains real stage work and should not
  be cleaned by destructive reset or blanket `git clean`.
- `data/` and `outputs/` are not part of the portable environment. They are
  local benchmark data, retained evidence, and experiment outputs.
- Environment reproduction starts from
  `docs/environment_freeze/consolidation_20260608/reproduction_boundary.md` and
  `docs/environment_freeze/core8_minimal_repro_20260608/`.

## Cleanup Policy

Keep current retained evidence and generated summaries. Remove or archive
intermediate failed runs, duplicate fresh reruns, zero-byte logs, and old
handoff files that conflict with the 2026-06-09 status.

Archived closeout material lives under `docs/archive/20260609_closeout/`. Those
files are historical plans or intermediate summaries and should not be used as
the current stage source of truth.

Do not delete:

- `data/datasets/`
- `data/derived/`
- current retained `outputs/`
- `docker/`
- `.venvs/`
- `docs/tool_strategy/`
- `docs/validation_audits/`
- `docs/environment_freeze/`

## Main Current Artifacts

| artifact | purpose |
|---|---|
| `docs/NEXT_CONVERSATION_ENTRY_20260612.md` | current single-entry handoff for a new API/new conversation |
| `docs/agent_tool_gap_matrix_20260606.v1.json` | machine-readable 94-row Agent route matrix |
| `docs/AGENT_TOOL_GAP_MATRIX_20260606.md` | readable Agent route matrix |
| `docs/STAGE_CLOSEOUT_20260611.md` | current stage source of truth and cleanup boundary |
| `docs/STAGE_REPORT_20260612_REPRESENTATIVE5_CLOSEOUT.md` | current representative5 result and next-defect summary |
| `docs/NEXT_STAGE_AGENT_SELECTION_OPTIMIZATION_PLAN_20260612.md` | next-stage selector/config optimization plan before full Active9 |
| `docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md` | no-execution audit explaining top1/topN, metric-best, paper-target, blocker, and claim-boundary gaps |
| `docs/GIT_STATUS_CLEANUP_PLAN_20260612.md` | current git-status cleanup boundary and staging guidance |
| `docs/ENVIRONMENT_CLEANUP_20260612.md` | 2026-06-12 cleanup of stale 139 taxonomy, optional build caches, and old Docker snapshot tags |
| `docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md` | active 9-scope and 5 representative status |
| `docs/CORE7_FRESH_FULL70_SUMMARY_20260609.md` | latest fresh70 real-data Agent run summary |
| `docs/CORE7_TOOL_AUTHENTICITY_AUDIT_20260608.md` | strict authenticity classification for Core7 tool rows |
| `docs/leaderboard10_20260609/agent_runtime_leaderboard9_dataset_metric_audit.v1.json` | active 9-leaderboard dataset/metric audit |
| `docs/leaderboard10_20260609/leaderboard10_manifest.v1.json` | historical 10-leaderboard manifest; MERFISH excluded from current active scope |
| `docs/environment_freeze/consolidation_20260608/full_tool_smoke_after_all_rfixes_20260609.md` | 140-tool install/connectivity smoke |
| `outputs/overnight_20260609_fresh_full70/` | latest fresh real-data Agent contract set |
| `outputs/grn_fresh_full8_20260609/` | latest GRN 8/8 fresh Agent contract set |
| `outputs/overnight_core8_20260604_2224/` | retained CCI/SVG/Cell Type paper-aligned evidence root |
