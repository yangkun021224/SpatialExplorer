# Stage Closeout 2026-06-11

This is the current source-of-truth closeout for the Agent framework,
representative real-run, and cleanup phase. It supersedes the 2026-06-09 and
2026-06-10 stage-closeout notes.

2026-06-12 strict-gate correction: the current representative claim gate is the
post-run re-arbitrated gate under
`outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/`.
It reuses existing candidate outputs only (`executed_command_count=0`) and now
reports strict claim-ready `5/5`. The change from the older strict `4/5`
snapshot is SVG: the scorer treats `spatial_var` columns as simulated truth
rather than a MoranI carrier method, and computes the paper-style per-gene
Kendall metric. This still does not mean 5/5 paper-best wins.

## Read First

1. `docs/STAGE_CLOSEOUT_20260611.md`
2. `docs/STAGE_REPORT_20260612_REPRESENTATIVE5_CLOSEOUT.md`
3. `docs/NEXT_STAGE_AGENT_SELECTION_OPTIMIZATION_PLAN_20260612.md`
4. `docs/CURRENT_PROJECT_STATUS.md`
5. `docs/NEXT_API_DETAILED_HANDOFF_CURRENT.md`
6. `docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md`
7. `docs/leaderboard10_20260609/AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`
8. `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
9. `docs/CCI_TOP4_RERUN_AUDIT_20260611.md`
10. `docs/environment_freeze/consolidation_20260608/reproduction_boundary.md`
11. `docs/GIT_STATUS_CLEANUP_PLAN_20260612.md`

## Current Scope

The active paper-aligned validation scope is 9 leaderboards, not 10.

- `deconv_merfish_figure3b` remains excluded by user decision because the
  paper-exact spot-level ground truth was not verified.
- The historical `docs/leaderboard10_20260609/` directory name is retained for
  provenance, but the active audit is the 9-scope audit.
- The active 9-scope dataset/metric audit passed with 191 target rows and no
  dataset/metric errors.

The current representative run status uses the strict post-run claim gate:

`outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/agent_runtime_postrun_claim_gate.v1.json`

This file is a no-execution re-arbitrated view. It reads the existing 5
representative top-4 candidate output directories and reapplies the stricter
paper-claim gate without rerunning tools.

## Representative Results

These 5 representative datasets have real top-N Agent evidence. They are useful
for framework diagnosis, but they do not yet prove a Nature Methods-level
paper-wide win.

| function | representative leaderboard | effective selected tool | claim-ready | paper target comparison |
|---|---|---|---:|---|
| spatial domain detection | `sdd_dlpfc_12_slices_crossbenchmark` | `graphst` | true | 3/8 paper target rows are beaten: two NMI targets and one CHAOS target; ARI, PAS, and one CHAOS target miss. |
| spatial variable genes | `svg_01_10x_visium_mouse_brain` | `nnsvg` | true | 0/2 paper target rows are beaten; Kendall and auPRC remain below the collected paper best. |
| cell type annotation | `celltype_merfish_hypothalamic` | `singler` | true | Accuracy `0.843661` is below STAMapper `0.863`. |
| deconvolution | `deconv_seqfish_figure3a` | `rctd` | true | RMSE beats the collected target; JSD misses the paper best. |
| cell communication | `cci_mosta_s37b_detail` | `spacci` | true | Selected SpaCCI misses F1, Precision, and Recall paper targets; top-4 metric-best SpatialDM beats the Precision target only. |

Important boundary:

- `claim-ready=true` means the selected candidate passed explicit
  `benchmark_claim_ready=true` and `metric_claim_gate.passed=true` after
  post-run re-arbitration.
- `claim-ready=true` does not mean the Agent beats the best paper baseline.
- Current 5 representative tasks are strict claim-ready `5/5`, but they beat
  only `5/16` collected paper target rows.
- Top-1 tool selection hits the metric-best candidate in only `1/5` tasks,
  while the top-N set contains the metric-best candidate in `5/5`; the next
  framework work should therefore improve first-choice ranking while keeping
  top-N arbitration.

## Current Active9 Status

`docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md` was
regenerated from the 2026-06-12 strict post-run re-arbitrated claim gate.

```text
active_leaderboards=9
excluded_leaderboards=1
representative_claim_ready=5/5
paper_targets_beaten=5/16
tracked_unsupported_paper_metrics=4
real_run_allowed_now=false
confirmation_required=true
```

The 9 active leaderboards are planned and runnable after explicit confirmation,
but the project should not blindly launch all 9 until the representative
shortfalls are analyzed and the selector/scorer policy is reviewed.

The next implementation phase should start from
`docs/NEXT_STAGE_AGENT_SELECTION_OPTIMIZATION_PLAN_20260612.md`. Its immediate
goal is to improve Agent top1 ranking and function-specific configuration
before any full Active9 execution.

## Retained Evidence Roots

Keep these as current evidence:

- `outputs/agent_runtime_representative_top4_20260611/postrun_effective_20260611_closeout/`
- `outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/`
- `outputs/agent_runtime_representative_top4_20260611/postrun_reprocessed_20260611_alignment_scope/`
- `outputs/agent_runtime_representative_top4_20260611/svg_only_fullscope_20260611/`
- `outputs/agent_runtime_representative_top4_20260611/deconv_only_rectindex_20260611/`
- `outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_fix2_20260611/`
- `outputs/agent_runtime_representative_top4_20260611/cci_only_spacci_parserfix_bounded_20260611/`
- `outputs/agent_runtime_representative_top4_20260611/candidate_outputs/`
- `outputs/cci_spacci_parserfix_scale_sweep_20260611/`
- `outputs/overnight_20260609_fresh_full70/`
- `outputs/grn_fresh_full8_20260609/`

Protected data and environment boundaries:

- Do not delete `data/datasets/`; it is local benchmark/user data, not part of
  the portable environment.
- Do not delete active derived inputs under `data/derived/`, especially
  `agent_runtime_prepared_inputs/`, `cell_type_annotation_trial_assets/`,
  `svg_expansion_assets_20260604_full50_sparkx_moran/`, and `core5_tools/`.
- Environment reproduction remains documented under `docs/environment_freeze/`.

## Removed Or Superseded History

The following are no longer current sources of truth and can be deleted or left
only as archive provenance:

- `docs/STAGE_CLOSEOUT_20260609.md`
- `docs/STAGE_CLOSEOUT_20260610.md`
- `docs/leaderboard10_20260609/agent_runtime_framework_closeout_20260609.md`
- `docs/leaderboard10_20260609/agent_runtime_pilot_svg_moran_i_20260610.md`

The older pilot and framework notes are superseded because they predate the
2026-06-11 effective representative reruns and CCI parser/claim-gate repairs.

Superseded output packages:

- `outputs/agent_runtime_pilot_20260610/`
- `outputs/agent_runtime_pilot_executor_20260610/`
- `outputs/agent_runtime_representative_20260610/`
- `outputs/agent_runtime_representative_top4_20260611/top4_paper_aligned_20260611/`
- `outputs/agent_runtime_representative_top4_20260611/cci_only_paper_aligned_20260611/`

Large transient files are not evidence and should be removed from retained
output packages:

- `outputs/**/data/adata_cache.h5ad`
- `outputs/**/spacci_gene_spot_expression.csv`
- `outputs/**/spacci_cell_type_proportions.csv`
- `outputs/**/spacci_spatial_coordinates.csv`
- `outputs/**/cellphonedb_normalized_counts.h5ad`
- `outputs/**/soupx_adjusted.h5ad`
- `outputs/**/ckpt.tar.gz`

Cleanup result from this closeout:

```text
outputs before cleanup: about 105G
transient output cache removed: 192 files, about 58.953 GiB
outputs after cleanup: 32G
data/datasets: 162G  # untouched local benchmark/user data
data/derived: 11G    # retained active derived inputs and tool/source assets
docs: 70M
```

Post-cleanup checks:

- current retained representative reports are present;
- superseded pilot/initial representative output packages are removed;
- transient cache patterns under `outputs/` are zero;
- `data/datasets/` and active `data/derived/` inputs were not deleted.

## Git Status Boundary

The current git worktree is not expected to be clean until the current-stage
source, tests, scripts, docs, and intentional deletions are reviewed and
committed. The detailed cleanup boundary is:

`docs/GIT_STATUS_CLEANUP_PLAN_20260612.md`

Important points:

- `docker/core5/vendor/` is ignored and treated as external build/cache
  material, not project source.
- The remaining untracked `src/`, `scripts/`, `tests/`, `docs/`, and
  `docker/core5/` files are current-stage work and should not be blanket
  deleted.
- The deleted tracked files are treated as cleanup intent unless a specific
  file is proven to be required by code or current docs.
- Do not use destructive `git reset --hard`, `git checkout -- .`, or
  `git clean -fdx` to force a clean status.

## Next Phase Entry

The next phase should focus on improving framework quality before launching the
full 9-leaderboard batch:

1. Analyze why representative results are not consistently beating paper bests.
2. Review selector policy using the recorded decision-quality fields: static
   rank, oracle best, selection regret, and whether rank-1 matched the metric
   best.
3. Improve scorer coverage only where it changes paper-claim validity, such as
   SDD coordinate/batch metrics.
4. Keep bounded/proxy outputs separated from formal paper-benchmark claims.
5. After fixes, rerun a small representative set first; launch the full 9 only
   when the user confirms.
