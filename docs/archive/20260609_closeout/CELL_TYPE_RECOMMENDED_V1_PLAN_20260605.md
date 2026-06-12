# Cell Type recommended_v1 Next Plan

Date: 2026-06-05

This plan translates the current Cell Type Annotation recommended_v1 evidence
into concrete next validation steps. It is a planning artifact only. No new
Cell Type Annotation performance claim is made here.

## Current Evidence

Primary all15 summary:

- `outputs/overnight_core8_20260604_2224/cell_type_recommended_v1_all15_summary.v1.json`
- `outputs/overnight_core8_20260604_2224/cell_type_recommended_v1_all15_summary.md`
- `outputs/overnight_core8_20260604_2224/cell_type_recommended_v1_all15_metrics.csv`

Current status:

```text
evidence_label=bounded_benchmark_with_truth_labels_not_full_paper_leaderboard
trials=15
tools=6
completed=90/90
failed_or_timeout=0
```

## Tool Policy From All15

| rank | tool | completed | mean Accuracy | median Accuracy | mean Macro F1 | mean Weighted F1 | policy role |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 | SingleR | 15 | 0.820521 | 0.834886 | 0.466470 | 0.833303 | default accuracy leader |
| 2 | scANVI | 15 | 0.795133 | 0.811000 | 0.586802 | 0.805486 | macro-F1 / balance leader |
| 3 | RCTD | 15 | 0.701333 | 0.720000 | 0.485796 | 0.719020 | small spatial-budget cross-check |
| 4 | CellTypist | 15 | 0.640605 | 0.661137 | 0.438591 | 0.658528 | lightweight reference-transfer fallback |
| 5 | STAMapper | 15 | 0.610667 | 0.590000 | 0.214046 | 0.505776 | needs preprocessing/source investigation |
| 6 | Tangram | 15 | 0.559000 | 0.537000 | 0.366247 | 0.624610 | deconvolution-adjacent secondary route |

Practical policy:

- Use SingleR when the objective is broad accuracy and a suitable reference is
  available.
- Use scANVI when minority-class balance / Macro F1 matters and runtime budget
  allows.
- Use RCTD as a small-spatial-budget sanity check, especially where Macro F1 is
  important.
- Do not scale STAMapper blindly; inspect preprocessing/source assumptions
  first.
- Keep CellTypist and Tangram as useful fallbacks, not current leaders.

## Paper Target Boundary

Target table:

- `data/datasets/targets/cell_type_annotation/cell_type_annotation_target_to_beat.csv`
- `data/datasets/targets/cell_type_annotation/cell_type_annotation_target_to_beat.json`

Current target rows:

| target | dataset | metric | paper/baseline method | target value | status |
|---|---|---|---|---:|---|
| hypothalamic | `MERFISH_hypothalamic_1.h5ad` | Accuracy | STAMapper | 0.863 | bounded baseline target |
| retina | `DV1.h5ad` | median Accuracy | STAMapper | approx 0.90 | bounded baseline target |

These are target-to-beat rows only. They must not be mixed with bridge-smoke or
bounded all15 results as full paper leaderboard claims.

## Recommended Next Batches

### Priority 1: Target-Anchored recommended_v1 Confirmation

Purpose:

- Re-run only the two target-table datasets under a controlled recommended_v1
  budget and compare to the target rows with explicit bounded labels.

Candidate scope:

```text
trials = MERFISH_hypothalamic_1.h5ad, MERFISH_retina_DV1
tools = SingleR, scANVI, RCTD, STAMapper
metrics = Accuracy, Macro F1, Weighted F1
```

Success criteria:

- All selected tool x trial runs complete.
- Output records whether each result is `bounded_target_comparison`, not full
  leaderboard.
- Report both Accuracy and Macro F1; do not optimize only one metric.

### Priority 2: Agent Routing Policy Consumption

Purpose:

- Ensure Planner/Agent output can consume the Cell Type policy instead of only
  listing raw all15 results.

Required behavior:

- Broad accuracy route: SingleR first.
- Macro-F1/balanced classes route: scANVI first.
- Small spatial-budget route: RCTD as secondary check.
- STAMapper should be attempted only when its preprocessing contract is
  satisfied or explicitly requested.

### Priority 3: scANVI Runtime/GPU Policy

Purpose:

- scANVI is the Macro-F1 leader, but previous GPU checks showed CPU was better
  for small bounded runs.

Policy:

- Keep CPU default for current small bounded recommended_v1 runs.
- Use GPU only for larger reference/spatial budgets after a route-specific
  runtime check.

### Priority 4: STAMapper Failure-Mode/Preprocessing Audit

Purpose:

- STAMapper is the paper baseline method in the target table but is not a
  current all15 leader.

Required action before scaling:

- Inspect whether the current STAMapper adapter preprocessing, feature
  alignment, labels, and training settings match paper expectations.
- Do not increase epochs blindly until preprocessing/source assumptions are
  verified.

## Guardrails

- Do not report all15 bounded metrics as a full Cell Type Annotation paper
  leaderboard.
- Do not collapse Accuracy and Macro F1 into a single winner.
- Do not compare small-spatial-budget RCTD rows directly against full-spatial
  SingleR rows without labeling the budget difference.
- Keep new outputs isolated and timestamped.
- Preserve existing `data/datasets`, `data/derived`, and retained `outputs`.

## Machine-Readable Plan

- `data/derived/cell_type_annotation_trials/cell_type_recommended_v1_plan.v1.json`
