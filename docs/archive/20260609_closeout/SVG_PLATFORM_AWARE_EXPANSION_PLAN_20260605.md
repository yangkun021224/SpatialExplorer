# SVG Platform-Aware Expansion Plan

Date: 2026-06-05

This plan translates the current SVG platform-aware policy into concrete next
validation batches. It is a planning artifact only. No new SVG performance
claim is made here.

## Current Evidence Boundary

Current policy:

- `docs/SVG_PLATFORM_AWARE_POLICY_20260605.md`
- `data/derived/svg_platform_policy_20260605/svg_platform_policy.v1.json`

Current strongest bounded evidence:

| method | completed | mean auPRC | mean Kendall | evidence |
|---|---:|---:|---:|---|
| SPARK-X | 50/50 | 0.994975 | 0.711597 | bounded full50 at `max_genes=100` |
| MoranI | 50/50 | 0.965427 | 0.667010 | bounded full50 at `max_genes=100` |
| Spanve | 50/50 | 0.979344 | 0.557770 | bounded full50 at `max_genes=100` |
| nnSVG | 49/49 | 0.970725 | 0.552567 | bounded full49 at `max_genes=100`; dataset 38 truth missing |
| SpatialDE | 2/5 | 0.982276 | 0.427455 | partial bounded adapter evidence; scalability limitation |

Policy already derived from the evidence:

| scenario | primary | order |
|---|---|---|
| broad discovery / auPRC | SPARK-X | SPARK-X, MoranI, nnSVG, Spanve, SpatialDE |
| stereo-seq Kendall / rank stability | MoranI | MoranI, SPARK-X, nnSVG, Spanve, SpatialDE |
| small bridge-smoke | MoranI | MoranI, SPARK-X, Spanve, nnSVG, SpatialDE |

This remains `bounded_benchmark` or bounded adapter evidence, not a full
14-method SVG paper leaderboard.

## Recommended Next Batches

### Priority 1: Stereo-Seq SPARK-X vs MoranI Higher-Gene Control

Purpose:

- Test whether the current stereo-seq Kendall policy is stable when gene budget
  increases beyond `max_genes=300`.
- Keep the comparison narrow: SPARK-X vs MoranI only.

Candidate scope:

```text
datasets = 5 stereo-seq controls
methods = sparkx, moran_i
max_genes = 500 first; 1000 only if runtime is stable
```

Success criteria:

- 10/10 runs complete at `max_genes=500`.
- No single run exceeds the agreed timeout/resource budget.
- If MoranI remains better by mean Kendall, keep stereo-seq policy unchanged.
- If SPARK-X overtakes MoranI by mean Kendall while retaining auPRC advantage,
  update the policy with a gene-budget-specific route.

Claim boundary:

- This is a bounded platform-control run, not a full SVG leaderboard.

### Priority 2: Full50 SPARK-X/MoranI `max_genes=300` Confirmation

Purpose:

- Current full50 SPARK-X/MoranI evidence is `max_genes=100`.
- Paper aggregate SPARK-X mean Kendall is much higher than bounded 100-gene
  Kendall; a controlled 300-gene run can test whether bounded gene budget is
  suppressing Kendall.

Candidate scope:

```text
datasets = 50 SVG simulated benchmark datasets
methods = sparkx, moran_i
max_genes = 300
```

Start condition:

- Only start after Priority 1 confirms runtime is stable.

Stop condition:

- Abort or downscale if repeated high-CPU/timeout behavior appears.

Claim boundary:

- Still bounded benchmark evidence unless it exactly matches paper scope and
  all target-table scoring assumptions are verified.

### Priority 3: nnSVG Dataset 38 Truth-Gap Audit

Purpose:

- nnSVG currently has 49/49 completed because dataset 38 truth is missing.
- Before claiming nnSVG full50 bounded coverage, confirm whether the dataset 38
  truth CSV is actually unavailable or only mislocated/misnamed.

Required action:

- Search only within SVG target/derived resource areas.
- Do not delete or rewrite existing SVG outputs.
- If truth is found, run only dataset 38 nnSVG scoring and merge into an
  explicit full50 update.

Claim boundary:

- Finding one missing truth file improves coverage, not paper-method scope.

### Priority 4: SpatialDE Runtime Guardrail Before Any Expansion

Purpose:

- SpatialDE has useful small-input evidence but failed broader bounded scaling.
- Do not expand SpatialDE full50 until runtime controls are proven.

Required action before expansion:

- Add or verify per-run timeout/resource controls.
- Use a 3-dataset small Visium/slide-seq pilot with strict timeouts.
- Record failed/timeout runs as limitation evidence instead of forcing
  completion.

Claim boundary:

- SpatialDE remains partial adapter evidence until a bounded batch completes
  without timeout/high-CPU aborts.

## Guardrails

- Do not collapse auPRC and Kendall into one global SVG winner.
- Do not run full50 SpatialDE without prior runtime guardrail validation.
- Do not call bounded `max_genes=100/300/500` results a full paper leaderboard.
- Keep output roots isolated and timestamped.
- Preserve existing `data/datasets`, `data/derived`, and retained `outputs`.

## Machine-Readable Plan

- `data/derived/svg_platform_policy_20260605/svg_platform_aware_expansion_plan.v1.json`
