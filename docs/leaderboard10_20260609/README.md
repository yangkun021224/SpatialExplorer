# Leaderboard10 Directory / Active Leaderboard9 Status 2026-06-11

This directory keeps the historical `leaderboard10_20260609` name, but the
active validation scope is now 9 paper-ranking leaderboards. The originally
selected `deconv_merfish_figure3b` scope is excluded by user decision because
paper-exact spot-level ground truth was not verified.

The active source of truth is:

- `AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md`
- `AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`
- `agent_runtime_leaderboard9_dataset_metric_audit.v1.json`

The retained 10-scope manifest and integrity audit remain historical
provenance. They should not be used to require MERFISH before the next formal
Agent run. Current 5-representative evidence is strict claim-ready `5/5`, but
only `5/16` collected paper target rows are beaten.

This directory contains indexes and summaries only; large data remain under
`data/` and retained outputs remain under `outputs/` or `data/derived/`.

## Selection Rule

For each of the 5 paper-ranking functions, choose up to two leaderboard
dataset/scope groups with the most target rows. Ties are resolved by local data
and retained Agent/scoring evidence availability. Deconvolution currently has
one active scope because MERFISH was excluded after ground-truth verification
failed.

## Files

- `agent_runtime_leaderboard9_dataset_metric_audit.v1.json`: active 9-scope dataset and metric audit.
- `AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`: readable active 9-scope dataset and metric audit.
- `leaderboard10_manifest.v1.json`: historical 10-scope structured manifest with target filters, evidence paths, paper targets, Agent status, and claim boundaries.
- `leaderboard10_status.csv`: compact spreadsheet review table; updated for
  the 2026-06-11 representative CCI rerun status.
- `AGENT_RUNTIME_REAL_RUN_READINESS_HANDOFF.md`: current machine-derived start-readiness handoff. This is the authoritative short status for whether the retained Agent runtime can start a real run after user confirmation.
- `selection_audit.csv`: candidate-group audit explaining the original 10-scope selection and why nearby candidates were excluded.
- `agent_runtime_selection_report.v1.json`: no-execution Agent top-N selector output with candidate tools, selector scores, rationale, selector mode, and selection-report rebuild guard for each selected scope.
- `agent_runtime_selection_capability_audit.v1.json`: no-execution audit of whether the selected candidates have enough registry/data-feature metadata to safely switch from static-prior ranking to data-feature ranking.
- `agent_runtime_selection_shadow_ranking.v1.json`: no-execution compare-only shadow ranking that reorders the current selected candidates with data-feature/runtime-overlay capability cards, without updating the retained selector output.
- `agent_runtime_selection_handoff_gate.v1.json`: no-execution gate that decides whether the shadow ranking can be promoted into the retained selector automatically.
- `agent_runtime_selection_handoff_review.v1.json`: no-execution review artifact explaining changed selector orders and the current promotion recommendation.
- `agent_runtime_selection_hybrid_preview.v1.json`: no-execution rank-fusion preview using static rank weight `0.6` and data-feature rank weight `0.4`; it does not update the retained selector.
- `agent_runtime_selection_hybrid_policy_contract.v1.json`: no-execution activation contract for deciding when a hybrid selector may replace the retained static selector.
- `agent_runtime_selection_hybrid_policy_spec.v1.json`: no-execution draft policy spec covering rank-fusion weights, tie-breaks, GPU-runtime review, disagreement review, and explicit selection-report rebuild rules; it does not activate the hybrid selector.
- `agent_runtime_dry_run_plan.v1.json`: no-execution function task contracts, required artifacts, metric targets, and claim boundaries.
- `agent_runtime_readiness_report.v1.json`: no-execution local resource/readiness checks plus output validators.
- `agent_runtime_execution_manifest.v1.json`: no-execution future command argv manifest; it contains planned commands only, records `tool_id` plus `runtime_tool_id`, uses `runtime_tool_id` for `--tool`, and marks `executes_tools=false`.
- `scripts/run_agent_runtime_executor.py`: controlled executor for the command manifest. It defaults to dry-run, requires explicit `--confirm` plus a passing preflight gate before subprocess execution, verifies that the preflight gate records user confirmation, `artifact_dependency_audit_status=passed`, empty `artifact_dependency_error_counts`, and top-level runnable/full-run allowance consistently with task gates, rejects unsafe command manifests, writes post-run subprocess/validation/arbitration/claim-gate audit JSONs, and can dispatch function scorers when explicit scorer inputs are present.
- `agent_runtime_scoring_arbitration_gate.v1.json`: no-execution scorer, validator, top-N arbitration, and paper-claim gate for future leaderboard comparisons; scoring candidates preserve `runtime_tool_id` and declare `expected_artifact_validation_json`.
- `agent_runtime_scorer_input_audit.v1.json`: no-execution audit of explicit scorer input mappings for planned commands. Current retained status is `passed`, with all 36 planned commands carrying dispatch-ready scorer inputs.
- `agent_runtime_sdd_truth_export.v1.json`: no-execution SDD truth export report. It exports `spot_id,ground_truth` truth CSVs from the retained DLPFC h5ad `original_domain` obs column, using the same global spot-id contract as the multi-slice runner aggregation.
- `agent_runtime_scorer_input_resolution_audit.v1.json`: no-execution truth-resource resolution audit for scorer inputs. Current retained status is `passed`, with 36/36 planned commands explicit in the execution manifest.
- `agent_runtime_scorer_input_manifest_mapping_preview.v1.json`: no-execution preview of exact `scorer_inputs` insertions for planned commands. Current retained status is `passed`; all 36 planned commands are already mapped.
- `agent_runtime_cci_scope_resolution_audit.v1.json`: no-execution CCI DLPFC S36B scope audit. Current retained status is `scope_aligned`; planned DLPFC S36B commands now preserve the required multi-slice scope.
- `agent_runtime_scorer_input_mapping_gate.v1.json`: no-execution gate for deciding whether scorer-input mappings may be applied to the retained execution manifest. Current retained status is `apply_ready`, `apply_allowed=true`; no pending mapping-review blockers remain.
- Future completed candidate output folders can be normalized with `build_scored_candidate_record(...)`; it reads existing `agent_function_result_contract.v1.json`, `metrics.json`, and `artifact_validation.v1.json` without executing tools or scoring.
- Future completed metric JSONs should be post-processed with the pure `arbitrate_scored_candidates(...)` helper; that helper does not run tools or compute metrics, it only selects among already validated/scored candidates with `artifact_validation_status=passed` or nested `artifact_validation.status=passed`.
- The scoring gate records both paper-row target priority (`metric_priority_order`) and metric-name priority (`metric_name_priority_order`) plus `metric_name_by_target_id`, so future scorers can output ordinary metric keys such as `ARI` or `JSD` without losing the paper target-row audit trail.
- `agent_runtime_scorer_preflight.v1.json`: no-execution metric-output-key support check for the selected paper target metrics; it also fails if the same metric has conflicting higher/lower directions within one task.
- `agent_runtime_consistency_audit.v1.json`: no-execution cross-artifact audit linking selection, dry-run, readiness, execution, scoring-gate, scorer-preflight, and optional hybrid-policy-spec layers before any real run; it fails if planned execution/scoring records are missing `runtime_tool_id`, if declared planned candidate counts disagree with actual command/scoring-candidate counts, if `(rank, tool_id, runtime_tool_id)` candidate signatures differ across selection, dry-run, execution, and scoring layers, or if the selection rebuild guard disagrees with the hybrid policy spec.
- `agent_runtime_real_run_preflight_gate.v1.json`: no-execution real-run gate from the historical 10-task planning layer. For the active 9-scope run, explicit user confirmation is still required; the gate also validates input artifact schemas and blocks any execution/update flags before considering task-level start eligibility.
- `agent_runtime_artifact_dependency_audit.v1.json`: no-execution retained artifact dependency/schema/source-path audit for the preflight input layer; missing files, schema mismatches, execution/update flags, and unresolved declared source paths fail the audit, while stale timestamps are retained as warnings. It intentionally excludes downstream preflight/input-gap artifacts to avoid circular dependency checks.
- `agent_runtime_partial_run_readiness.v1.json`: no-execution preview of which tasks would run or be skipped under the current retained preflight state. It records no runnable tasks while user confirmation is absent and does not execute tools.
- `agent_runtime_partial_run_command_audit.v1.json`: no-execution command-structure audit for future confirmed partial runs. The retained file records no audited commands while user confirmation is absent; in-memory confirmed checks are used only for readiness analysis.
- `agent_runtime_input_gap_report.v1.json`: no-execution summary of remaining runner-input or runner-adapter framework gaps.
- `agent_runtime_cci_input_preparation_report.v1.json`: no-execution CCI CSV schema probe for future CSV-to-AnnData preparation.
- `agent_runtime_sdd_multislice_input_contract.v1.json`: no-execution SDD multi-slice input contract for the two selected SDD paper scopes.
- `agent_runtime_sdd_multislice_runner_plan.v1.json`: no-execution SDD multi-slice adapter command plan that expands selected SDD scopes without using a single representative h5ad; each command records `tool_id` plus `runtime_tool_id` and uses `runtime_tool_id` for `--tool`.
- Superseded framework closeout and bounded pilot MD files were removed during
  the 2026-06-11 cleanup. The older execution-summary and repair-log MD files
  were also removed because they carried pre-rerun CCI status. Use
  `docs/STAGE_CLOSEOUT_20260611.md` instead.
- `README.md`: human-readable summary.

## Agent Runtime Planning Status

- Runtime planning artifacts still contain the historical 10-scope planning
  layer. The active validation scope is the 9-scope audit listed above.
- `agent_runtime_selection_report.v1.json`: historical 10-task planning layer with 9 active planned tasks and one excluded MERFISH provenance task; `selector_mode=retained_static_prior`, `executes_tools=false`, `would_update_selection=false`. Candidate tools carry `selection_basis=static_prior_with_capability_audit` plus `capability_audit` fields. The selection rebuild guard records `hybrid_policy_spec_status=draft_not_active`, `hybrid_policy_spec_allows_rebuild=false`, `hybrid_selection_report_builder_available=false`, and `hybrid_selection_report_rebuild_allowed=false`, so the retained selector output remains static-prior based.
- `agent_runtime_selection_capability_audit.v1.json`: `data_feature_ranking_ready`, `36` candidates, blocker counts `{}`. Non-SDD runtime candidates use a conservative function-specific `runtime_overlay` capability card, so metadata readiness is no longer the blocker.
- `agent_runtime_selection_shadow_ranking.v1.json`: historical 10-task planning layer with `compared=9`, `no_selected_candidates=1`, `order_changed_count=2`, `executes_tools=false`, `would_execute=false`, `would_score=false`, `would_update_selection=false`. The two changed orders are the selected SDD DLPFC scopes, where data-feature ranking reorders `graphst,banksy,stagate,spagcn` to `stagate,banksy,graphst,spagcn` under explicit Visium/layered profile assumptions. This is compare-only evidence; it does not replace the retained candidate order or authorize execution.
- `agent_runtime_selection_handoff_gate.v1.json`: `handoff_status=manual_review_required`, `auto_handoff_allowed=false`, blocker counts `{"shadow_order_changed":2}`, warning counts `{"no_selected_candidates":1}`. The framework now has a machine-readable gate preventing automatic selector replacement until the two SDD order changes are reviewed.
- `agent_runtime_selection_handoff_review.v1.json`: `review_status=manual_review_required`, `recommended_action=keep_static_selector_until_hybrid_policy_reviewed`, `changed_task_count=2`. The review records that the static selector is driven by curated base/dataset/objective priors favoring GraphST, while the shadow order is influenced by ToolSelector Visium pilot priors favoring STAGATE and carries a GPU runtime warning. The retained selector should remain static-prior based until a hybrid policy is designed and reviewed.
- `agent_runtime_selection_hybrid_preview.v1.json`: `preview_status=preview_only_keep_retained_static_selector`, `recommended_action=retain_static_selector_and_design_hybrid_policy`, `hybrid_order_changed_count=0`, `data_feature_top_disagreement_count=2`, `executes_tools=false`, `would_update_selection=false`. The conservative rank-fusion preview keeps the current SDD order while preserving STAGATE as a data-feature signal to review.
- `agent_runtime_selection_hybrid_policy_contract.v1.json`: `contract_status=review_required_before_activation`, `activation_allowed=false`, gate counts `{"blocked":0,"passed":3,"review_required":1}`, review-required counts `{"data_feature_top_disagreement":2}`. Activation requires reviewing the data-feature top disagreements, deciding static-vs-hybrid tie-break policy, recording GPU runtime policy for shadow-promoted tools, and rebuilding the selection report only after an explicit policy update.
- `agent_runtime_selection_hybrid_policy_spec.v1.json`: `spec_status=draft_not_active`, `activation_allowed=false`, rank-fusion weights `{"static_rank":0.6,"data_feature_rank":0.4}`, tie-break order `hybrid_rank -> static_rank -> data_feature_rank -> tool_id`, review-required counts `{"data_feature_top_disagreement":2}`, `executes_tools=false`, `would_update_selection=false`. It covers all contract activation requirements but does not permit rebuilding the selection report until the contract is activation-ready and the policy update is explicit.
- `agent_runtime_readiness_report.v1.json`: historical 10-task planning layer, with one excluded MERFISH task and 9 active tasks ready for future execution planning after explicit user confirmation.
- `agent_runtime_execution_manifest.v1.json`: historical 10-task planning layer and 36 planned future commands for the 9 active tasks; `executes_tools=false`, `would_execute=false`. All 36 commands have `runtime_tool_id`; SDD uses the multi-slice adapter plan, and CCI DLPFC S36B uses the multi-slice adapter plan instead of a single-slice substitute.
- `run_agent_runtime_executor.py` default dry-run check remains non-executing: without `--confirm`, it reports `executed=False` and writes no run output.
- Executor status: post-run arbitration can consume completed candidate folders; SVG, SDD, Cell Type, Deconvolution, and CCI scorer dispatch paths are wired for explicit scorer inputs; and the executor writes `agent_runtime_postrun_claim_gate.v1.json`. Confirmed execution has a dependency-audit guard: even if a preflight file is manually edited to show runnable tasks, the executor blocks unless `artifact_dependency_audit_status=passed` and `artifact_dependency_error_counts={}` are recorded. Formal leaderboard execution still needs explicit user approval.
- Superseded bounded SVG pilot outputs from 2026-06-10 were removed during
  cleanup. Current representative evidence is summarized in
  `AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md` and
  `docs/STAGE_CLOSEOUT_20260611.md`.
- `agent_runtime_scoring_arbitration_gate.v1.json`: historical 10-task planning layer with 36 future scoring candidates for the 9 active tasks; `executes_tools=false`, `would_execute=false`, `would_score=false`. All 36 scoring candidates have `runtime_tool_id` and `expected_artifact_validation_json`.
- `agent_runtime_scorer_preflight.v1.json`: historical 10-task planning layer; the active warning path is the 2 SDD scopes whose paper metrics are not fully produced by the current CSV-only scorer: PAS/CHAOS and the iSTBench batch metrics. `unsupported_metric_count=9`, `executes_tools=false`, `would_execute=false`, `would_score=false`.
- `agent_runtime_scorer_input_audit.v1.json`: `audit_status=passed`, `36` planned commands, status counts `explicit_scorer_inputs=36`, required missing keys `{}`, missing by function `{}`, `executes_tools=false`, `would_score=false`. All planned commands now have explicit scorer input mappings.
- `agent_runtime_sdd_truth_export.v1.json`: `report_status=passed`, `2` SDD truth CSV exports, row counts `47329` and `47329`, duplicate global spot IDs `0`, `executes_tools=false`, `would_score=false`. The exported CSVs are under `docs/leaderboard10_20260609/truth/sdd/`.
- `agent_runtime_scorer_input_resolution_audit.v1.json`: `resolution_status=passed`, `36` planned commands, status counts `explicit_in_manifest=36`, `requires_truth_export=0`, `missing_candidate_resource=0`, `executes_tools=false`, `would_execute=false`, `would_score=false`.
- `agent_runtime_scorer_input_manifest_mapping_preview.v1.json`: `preview_status=passed`, `36` planned commands, status counts `already_mapped=36`, `blocked_mapping_count=0`, `scope_warning_count=0`, `executes_tools=false`, `would_execute=false`, `would_score=false`, `would_apply_manifest_changes=false`.
- `agent_runtime_cci_scope_resolution_audit.v1.json`: `audit_status=scope_aligned`, required slices `151507,151508,151509,151510`, and all four planned CCI DLPFC commands preserve the selected DLPFC S36B multi-slice scope.
- `agent_runtime_scorer_input_mapping_gate.v1.json`: `gate_status=apply_ready`, `apply_allowed=true`, `review_required_mapping_count=0`, `blocked_mapping_count=0`, `executes_tools=false`, `would_execute=false`, `would_score=false`, `would_apply_manifest_changes=false`.
- `agent_runtime_consistency_audit.v1.json`: `passed` for the historical 10-task planning layer, with 9 active planned tasks and one excluded MERFISH provenance task; `issue_counts={"unsupported_metric":2}`, `executes_tools=false`, `would_execute=false`, `would_score=false`. Unsupported metrics remain warnings for consistency, not permission to claim paper-wide SDD results.
- `agent_runtime_real_run_preflight_gate.v1.json`: historical 10-task gate, `real_run_allowed=false`. For the active 9-scope run, the remaining blocker is explicit user confirmation; MERFISH is excluded rather than carried as a current task blocker.
- `agent_runtime_partial_run_readiness.v1.json`: retained preview status is `blocked_without_user_confirmation`, `runnable_task_count=0`, `runnable_command_count=0`, `skipped_task_count=10`, `executes_tools=false`, `would_execute=false`. For the active scope, the expected future confirmed run shape is `9` runnable scopes and `36` commands; `deconv_merfish_figure3b` is excluded rather than a current blocker.
- `agent_runtime_partial_run_command_audit.v1.json`: retained audit status is `blocked_no_runnable_commands`, `runnable_task_count=0`, `audited_command_count=0`, `skipped_task_count=10`, `error_counts={}`, `warning_counts={}`, `executes_tools=false`, `would_execute=false`. For the active scope, the expected future confirmed command audit shape is `9` runnable scopes, `36` audited commands, and `error_counts={}`.
- `agent_runtime_artifact_dependency_audit.v1.json`: `passed`, retained preflight-input artifacts have `error_counts={}`, `warning_counts={"dependency_newer_than_artifact":7}`, `executes_tools=false`, `would_execute=false`, `would_score=false`, `would_update_selection=false`. The warnings are stale timestamp relationships, not blockers.
- `agent_runtime_input_gap_report.v1.json`: `0` tasks, `0` unresolved required inputs; this only means runner-input/adapter planning gaps are cleared, not that real leaderboard execution is allowed.
- `agent_runtime_sdd_multislice_input_contract.v1.json`: `2` selected SDD tasks resolved to `3` DLPFC sample groups and `12` original slice h5ad paths; `runner_adapter_status=adapter_planned`, `executes_tools=false`, `would_execute=false`.
- `agent_runtime_sdd_multislice_runner_plan.v1.json`: `2` selected SDD tasks and `8` multi-slice adapter commands; all 8 commands have `runtime_tool_id`; DLPFC 12-slice uses `12` original-slice subjobs per tool, and iSTBench block F uses `3` sample-group combined-h5ad subjobs per tool. The adapter script is implemented and unit-tested with fake subruns; aggregation now writes globally unique `spot_id` plus `raw_spot_id`, but no real SDD leaderboard execution has been run.
- `agent_runtime_cci_input_preparation_report.v1.json`: `2` CSVs probed, `2` convertible by schema; prepared h5ad inputs are recorded in `agent_runtime_cci_prepared_h5ad_manifest.v1.json`.
- `agent_runtime_cci_prepared_h5ad_manifest.v1.json`: `2` prepared h5ad inputs for future CCI Agent runs; `runs_cci_tools=false`.
- These planning artifacts do not mean the full active 9 fresh paper-aligned
  leaderboard batch has been executed. They define the selector, input,
  readiness, validator, command-plan, scorer, arbitration, and claim-gate
  boundaries. The current executed evidence is the 5-representative closeout
  set recorded in `AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md`.

## Status Counts

- `already_run_partial_metrics`: `2`
- `already_run_bounded_top100`: `2`
- `already_run_bounded_multi_trial`: `2`
- `already_scored_retained_predictions_supplemental_gt`: `1`
- `already_run_claim_ready_subset`: `1`
- `representative_rerun_claim_ready_below_targets`: `1`
- `excluded_by_user_due_to_unverified_ground_truth`: `1`

## Selected Leaderboards

| # | leaderboard | function | target rows | metrics | Agent status | short result |
|---:|---|---|---:|---|---|---|
| 1 | `sdd_dlpfc_12_slices_crossbenchmark` | `spatial_domain_detection` | 8 | ARI:2, NMI:2, PAS:2, CHAOS:2 | `already_run_partial_metrics` | ARI 0.6465 vs 0.5572 met=True; NMI 0.7445 vs 0.6425 met=True; PAS 0.01951 vs 0.01 met=False |
| 2 | `sdd_istbench_dlpfc_block_f` | `spatial_domain_detection` | 7 | ARI:1, NMI:1, PAS:1, CHAOS:1, bASW:1, iLISI:1, GC:1 | `already_run_partial_metrics` | ARI 0.6361 vs 0.5184 met=True; NMI 0.6065 vs 0.6054 met=True; PAS 0.03036 vs 0.01123 met=False |
| 3 | `svg_01_10x_visium_mouse_brain` | `spatial_variable_genes` | 28 | Kendall:14, auPRC:14 | `already_run_bounded_top100` | Kendall moran_i 0.8755 vs 0.9575 met=False; auPRC sparkx 0.9965 vs 0.9992 met=False |
| 4 | `svg_02_10x_visium_human_heart_mi` | `spatial_variable_genes` | 28 | Kendall:14, auPRC:14 | `already_run_bounded_top100` | Kendall spanve 0.7996 vs 0.9564 met=False; auPRC sparkx 0.9977 vs 0.9963 met=True |
| 5 | `celltype_merfish_hypothalamic` | `cell_type_annotation` | 1 | Accuracy:1 | `already_run_bounded_multi_trial` | trials 7; mean best accuracy 0.8471; met 1/7 |
| 6 | `celltype_merfish_retina` | `cell_type_annotation` | 1 | median_Accuracy:1 | `already_run_bounded_multi_trial` | trials 8; mean best accuracy 0.84; met 1/8 |
| 7 | `deconv_seqfish_figure3a` | `deconvolution` | 36 | JSD:18, RMSE:18 | `already_scored_retained_predictions_supplemental_gt` | JSD SpatialDWLS 0.06369 vs 0.01 met=False; RMSE SpatialDWLS 0.1117 vs 0.17 met=True |
| excluded | `deconv_merfish_figure3b` | `deconvolution` | 36 | JSD:18, RMSE:18 | `excluded_by_user_due_to_unverified_ground_truth` | Excluded from active scope; retained only as historical audit context. |
| 8 | `cci_dlpfc_s36b` | `cell_communication` | 43 | Avg_F1:9, F1:34 | `already_run_claim_ready_subset` | SpaCCI 0.4 vs 0.492 met=False; CellPhoneDB_v3 0.3529 vs 0.494 met=False |
| 9 | `cci_mosta_s37b_detail` | `cell_communication` | 39 | F1:13, Precision:13, Recall:13 | `representative_rerun_claim_ready_below_targets` | Latest representative top-N re-arbitration selects claim-ready SpaCCI: F1 0.434783, Precision 0.338983, Recall 0.606061. Selected SpaCCI misses all three collected targets; top-4 metric-best SpatialDM beats Precision only. |

## Immediate Interpretation

- Active 9-scope audit passed: SDD x2, SVG x2, Cell Type x2, Deconvolution seqFISH, CCI DLPFC, and CCI MOSTA all have audited dataset/metric targets.
- Full active 9 batch has not been launched. CCI MOSTA has a representative
  claim-ready top-N re-arbitration, but only the top-4 metric-best Precision
  comparison beats a collected paper target. MERFISH is excluded from the active
  scope rather than treated as a blocker.
- Several already-run rows are bounded or partial and are not full paper reproductions; see each `claim_boundary` in the JSON manifest.
