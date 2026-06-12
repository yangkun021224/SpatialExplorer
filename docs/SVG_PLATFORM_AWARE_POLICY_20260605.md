# SVG Platform-Aware Policy

Date: 2026-06-05

## Scope

This policy converts bounded SVG adapter evidence into a conservative tool-selection order for the Agent. It is not a full SVG paper leaderboard claim.

## Policy

| scenario | primary | order |
|---|---|---|
| any / broad_discovery_or_auprc / standard_or_large | sparkx | sparkx, moran_i, nnsvg, spanve, spatialde |
| stereo_seq / kendall_or_rank_stability / standard_or_large | moran_i | moran_i, sparkx, nnsvg, spanve, spatialde |
| any / bridge_smoke_or_fast_screen / small_or_smoke | moran_i | moran_i, sparkx, spanve, nnsvg, spatialde |

## Full-Scope 100-Gene Evidence

| tool | completed | mean auPRC | mean Kendall | source |
|---|---:|---:|---:|---|
| moran_i | 50/50 | 0.965427 | 0.667010 | `outputs/overnight_core8_20260604_2224/svg_full50_sparkx_moran_100/svg_trial_result.v1.json` |
| nnsvg | 49/49 | 0.970725 | 0.552567 | `outputs/overnight_core8_20260604_2224/svg_full49_nnsvg_100/svg_trial_result.v1.json` |
| spanve | 50/50 | 0.979344 | 0.557770 | `outputs/overnight_core8_20260604_2224/svg_full50_spanve_100/svg_trial_result.v1.json` |
| sparkx | 50/50 | 0.994975 | 0.711597 | `outputs/overnight_core8_20260604_2224/svg_full50_sparkx_moran_100/svg_trial_result.v1.json` |

## Stereo-Seq Controls

### max_genes=100

| tool | completed | mean auPRC | mean Kendall |
|---|---:|---:|---:|
| moran_i | 4/4 | 0.969274 | 0.641420 |
| nnsvg | 4/4 | 0.980646 | 0.402515 |
| spanve | 4/4 | 0.976296 | 0.416119 |
| sparkx | 4/4 | 0.982131 | 0.475794 |

### max_genes=300

| tool | completed | mean auPRC | mean Kendall |
|---|---:|---:|---:|
| moran_i | 5/5 | 0.984120 | 0.632509 |
| nnsvg | 5/5 | 0.987211 | 0.551972 |
| spanve | 5/5 | 0.983458 | 0.538927 |
| sparkx | 5/5 | 0.991498 | 0.589949 |

## SpatialDE Limitation

- Completed: 2/5
- Mean completed auPRC: 0.982276
- Mean completed Kendall: 0.427455
- Note: SpatialDE completed 2/5 selected Visium datasets at max_genes=100; the batch was manually stopped after >6 minutes high-CPU execution on the third dataset. Treat this as bounded partial adapter evidence and a scalability limitation signal.

## Guardrails

- Require spatial coordinates before running any SVG adapter.
- Keep SPARK-X and MoranI results metric-specific; do not collapse auPRC and Kendall into one global claim.
- Do not report SpatialDE as scalable full-scope evidence until a bounded batch completes without high-CPU aborts.
- Treat all max_genes=100/300 outputs as bounded adapter evidence, not paper-default performance.

## Output

- `data/derived/svg_platform_policy_20260605/svg_platform_policy.v1.json`
