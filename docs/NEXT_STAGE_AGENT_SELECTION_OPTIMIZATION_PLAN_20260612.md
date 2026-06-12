# Next Stage Agent Selection Optimization Plan 2026-06-12

This is the entry plan for the next phase after Representative5 closeout.
Do not launch the full Active9 run until this plan's readiness gates pass.
The user's latest instruction before the API switch is to plan an
all-feasible-tool sweep across the real paper-aligned datasets, but to prepare
the preflight and execution design first rather than immediately starting an
expensive run.

## Current Baseline

The Representative5 run is technically closed but scientifically weak:

```text
representative_claim_ready=5/5
paper_targets_beaten=5/16
top1_metric_best_hit=1/5
topN_metric_best_coverage=5/5
active9_full_run_started=false
selection_error_audit=completed
```

Interpretation:

- The runtime framework can execute, score, validate, and arbitrate real
  representative outputs.
- The top-4 candidate set is useful because it contains the metric-best
  candidate in all 5 representative tasks.
- The first-choice tool selection is not good enough because top1 hits only
  1/5.
- The Agent is not yet competitive with paper-best baselines: only 5 of 16
  representative paper target rows are beaten.

Current audit artifact:

```text
docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md
docs/representative5_selection_error_audit.v1.json
```

Audit classification:

```text
selection_priority_error=4
metric_tradeoff_error=3
resource_or_runtime_block=1
tool_capability_limit=5
```

This means top4 candidate discovery is not the immediate bottleneck. The next
work should focus on ranking priority, metric-aware arbitration/configuration,
and blocked-tool handling while keeping paper targets out of a priori
selection.

## Optimization Goal

Improve the Agent before running Active9 full validation.

Primary target:

```text
top1_metric_best_hit >= 3/5
paper_targets_beaten >= 8/16
topN_metric_best_coverage remains 5/5
all representative tasks remain claim-ready
```

Stretch target before full Active9:

```text
paper_targets_beaten >= 9/16
no scorer/claim-boundary regressions
no MERFISH re-entry unless paper-exact GT is validated
```

## Workstreams

### 0. All-Feasible Sweep Preflight

Problem:

- The previous Representative5 top4 runs show that the selected candidate set
  can contain the metric-best tool, but top1 selection and per-tool
  configuration remain weak.
- The user now wants to know, for each real dataset, whether any registered and
  compatible tool can beat the paper baseline. This requires running every
  function-matched feasible tool, not only the current top4, but it must be
  planned first to avoid wasting large compute on invalid tool/data pairs.

Actions:

- Build a no-execution preflight table for the 5 representative datasets first,
  then extend it to all 9 active leaderboards after review.
- For each dataset, list only function-matched tools with an existing or
  near-existing runner/adapter/contract. Do not interpret "all tools" as all
  140 registry entries for every dataset.
- For each candidate, record runner script, environment route, required inputs,
  scorer availability, expected retained artifacts, resource blockers, and
  whether a small adapter/config fix is needed before execution.
- Propose safe parallelism before running: at most 2-3 datasets in parallel,
  and within a dataset only as many tools as memory/GPU constraints allow.
- Do not start the real all-feasible sweep until the user reviews the preflight
  plan or explicitly asks to proceed.

### 1. Selector Policy

Problem:

- Static/LLM top1 ranking missed the metric-best candidate in SVG, Cell Type,
  Deconvolution, and CCI.
- Top4 coverage was strong, so the issue is ranking priority, not candidate
  discovery.

Actions:

- Use the completed no-execution selection error audit from the Representative5
  decision quality fields as the baseline: static rank, LLM top1, oracle best,
  regret, blocked reasons, and metric family are already summarized.
- Add feature-aware tie breakers per function, without using ground truth:
  platform, modality, tissue, species, spot/cell count, reference availability,
  output schema support, runtime stability, and scorer compatibility.
- Keep top-N arbitration as the formal result selection mechanism until top1
  ranking improves.

### 2. Function-Specific Configuration

Problem:

- Several selected tools are claim-ready but underperform paper-best settings.

Actions:

- SDD: inspect ARI/PAS misses and GraphST/STAGATE/BANKSY config sensitivity;
  preserve multi-slice CHAOS/PAS scoring.
- SVG: optimize ranking for Kendall and auPRC separately; do not collapse
  `spatial_var` truth handling back into method-carrier mismatch logic.
- Cell Type: diagnose why STAMapper/tangram/RCTD underperform SingleR and why
  SingleR still misses STAMapper paper target.
- Deconvolution: focus on JSD gap; compare RCTD, CARD, SpatialDWLS, and
  cell2location normalization and row-alignment behavior.
- CCI: fix blocked COMMOT/CellPhoneDB candidate schemas and compare SpaCCI vs
  SpatialDM under paper-aligned score gates.

### 3. Claim Gate Discipline

Rules:

- Report `claim-ready` separately from `beats paper best`.
- Keep proxy/bounded/retained-prediction evidence out of formal paper claims.
- Keep Active9 active scope at 9. MERFISH Figure 3B stays excluded unless the
  user explicitly re-adds it after validating paper-exact spot-level GT.

### 4. Rerun Strategy

Sequence:

1. No-execution audits and selector/config changes.
2. Produce the all-feasible sweep preflight for Representative5 and ask for
   review before expensive execution.
3. After approval, run Representative5 across all feasible function-matched
   tools, score every valid output, and compare against current baseline:
   5/16 paper targets, top1 1/5.
4. Use the result to improve selector/config policy. If prompts change, rerun
   Representative5 top4 with fresh API/LLM selection evidence.
5. Iterate until the primary target is reached or root causes show that paper
   best cannot be exceeded without new method-level innovation.
6. Only then ask for confirmation to launch full Active9 or the remaining
   active9 all-feasible runs.

## Do Not Do Yet

- Do not run full Active9 as the next command.
- Do not launch the real all-feasible sweep before its preflight plan is
  generated and reviewed.
- Do not restore the historical 10-scope MERFISH target.
- Do not delete active evidence roots listed in `docs/STAGE_CLOSEOUT_20260611.md`.
- Do not treat `5/5 claim-ready` as a Nature Methods-level result.
