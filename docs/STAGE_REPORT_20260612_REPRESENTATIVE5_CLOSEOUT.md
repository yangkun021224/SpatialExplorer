# Stage Report 2026-06-12 Representative5 Closeout

This report closes the post-shutdown recovery and representative real-run
status cleanup. It is a current-stage summary, not a new full benchmark run.

## Current Scope

- Active paper-aligned validation scope: 9 leaderboards.
- Excluded historical scope: `deconv_merfish_figure3b`, due to unverified
  paper-exact spot-level MERFISH composition truth.
- Full active 9 leaderboard run: not launched.
- Current executed representative evidence: 5 real datasets, one per primary
  benchmark function, each with top-4 candidate outputs and post-run
  arbitration.

## Representative5 Result

Latest gate:

`outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/agent_runtime_postrun_claim_gate.v1.json`

Latest paper-gap report:

`outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/representative_top4_paper_target_gap_report.v1.json`

Latest selection-error audit:

`docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md`

Summary:

```text
representative_claim_ready=5/5
paper_targets_beaten=5/16
top1_metric_best_hit=1/5
topN_metric_best_coverage=5/5
candidate_count=20
ranked_candidates=18
blocked_candidates=2
full_active9_run_started=false
```

| function | leaderboard | selected claim-ready tool | selected metrics | paper targets beaten |
|---|---|---|---|---:|
| SDD | `sdd_dlpfc_12_slices_crossbenchmark` | `graphst` | ARI=0.525692, NMI=0.659742, PAS=0.013976, CHAOS=0.058697 | 3/8 |
| SVG | `svg_01_10x_visium_mouse_brain` | `nnsvg` | Kendall=0.782379, auPRC=0.997953 | 0/2 |
| Cell Type | `celltype_merfish_hypothalamic` | `singler` | accuracy=0.843661, median_accuracy=0.849481 | 0/1 |
| Deconvolution | `deconv_seqfish_figure3a` | `rctd` | JSD=0.082980, RMSE=0.122832 | 1/2 |
| CCI | `cci_mosta_s37b_detail` | `spacci` | precision=0.338983, recall=0.606061, f1=0.434783 | 1/3 |

Interpretation:

- `5/5 claim-ready` means artifact validation, scorer inputs, metric claim
  gates, and post-run arbitration are valid for the selected representative
  candidates.
- It does not mean the Agent beats the best paper baseline on all rows.
- The current scientific performance gap is still large: only `5/16` paper
  target rows are beaten.
- Top-N selection is useful: the metric-best candidate is inside the selected
  top-4 set for all 5 tasks.
- First-choice selection is weak: rank-1 matches the metric-best candidate for
  only 1 of 5 tasks.
- Selection-error audit classification:
  `selection_priority_error=4`, `metric_tradeoff_error=3`,
  `resource_or_runtime_block=1`, and `tool_capability_limit=5`.

## Main Defects To Fix Next

1. Improve first-choice tool ranking. The framework currently needs top-4
   arbitration to recover the best candidate in 4 of 5 representative tasks.
2. Improve metric-aware arbitration and paper-target performance, especially
   SVG Kendall/auPRC, Cell Type
   accuracy, Deconvolution JSD, and CCI F1/Recall.
3. Keep strict claim-ready and paper-best wins separate in every report.
4. Keep MERFISH Figure 3B outside the current active scope unless paper-exact
   spot-level composition truth is explicitly validated and re-added.
5. Do not launch full active9 blindly. Use representative results to tune the
   selector/scorer/adapters first, then run active9 after explicit confirmation.

## Cleanup Result

Current storage after closeout:

```text
docs=70M
outputs=145G
data/derived=11G
data/datasets=162G
```

Cleanup performed:

- Removed superseded post-run gatefix directories that carried stale `4/5`,
  old CHAOS-only, or old SVG truth-refresh interpretations.
- Removed the explicitly deprecated leaky pre-hygiene input package.
- Preserved the current effective gate and all files referenced by it.
- Preserved `data/datasets/`, `data/derived/`, `outputs/overnight_20260609_fresh_full70/`,
  and `outputs/grn_fresh_full8_20260609/`.

Large output caveat:

- `outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/` remains
  large because `candidate_outputs` and `per_task_packages` together account
  for about 113G.
- These directories contain files referenced by the current claim gate and
  should not be manually deleted without a dependency whitelist.
- A future safe compression pass should build a whitelist from
  `agent_runtime_postrun_claim_gate.v1.json`, `representative_topn_status_report.v1.json`,
  and `representative_top4_paper_target_gap_report.v1.json`, then archive or
  remove only unreferenced duplicate candidate material.

## Current Source Of Truth

- `docs/CURRENT_PROJECT_STATUS.md`
- `docs/STAGE_CLOSEOUT_20260611.md`
- `docs/NEXT_API_DETAILED_HANDOFF_CURRENT.md`
- `docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md`
- `docs/leaderboard10_20260609/AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`
- `docs/leaderboard10_20260609/README.md`
