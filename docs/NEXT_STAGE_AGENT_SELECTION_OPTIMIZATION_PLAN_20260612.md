# Next Stage Agent Selection Optimization Plan 2026-06-12

This is the entry plan for the next phase after Representative5 closeout.
Do not launch the full Active9 run until this plan's readiness gates pass.

## Current Baseline

The Representative5 run is technically closed but scientifically weak:

```text
representative_claim_ready=5/5
paper_targets_beaten=5/16
top1_metric_best_hit=1/5
topN_metric_best_coverage=5/5
active9_full_run_started=false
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

### 1. Selector Policy

Problem:

- Static/LLM top1 ranking missed the metric-best candidate in SVG, Cell Type,
  Deconvolution, and CCI.
- Top4 coverage was strong, so the issue is ranking priority, not candidate
  discovery.

Actions:

- Build a no-execution selection error audit from the Representative5 decision
  quality fields: static rank, LLM top1, oracle best, regret, blocked reasons,
  and metric family.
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
2. Re-run Representative5 top4 only, with fresh API/LLM selection evidence if
   selection prompts change.
3. Compare against current baseline: 5/16 paper targets, top1 1/5.
4. Iterate until the primary target is reached or root causes show that paper
   best cannot be exceeded without new method-level innovation.
5. Only then ask for confirmation to launch full Active9.

## Do Not Do Yet

- Do not run full Active9 as the next command.
- Do not restore the historical 10-scope MERFISH target.
- Do not delete active evidence roots listed in `docs/STAGE_CLOSEOUT_20260611.md`.
- Do not treat `5/5 claim-ready` as a Nature Methods-level result.
