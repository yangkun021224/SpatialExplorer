# Real DataProfile Dry-run vs Representative Alignment

更新时间：2026-06-02

This audit compares real DataProfiler-derived dry-run SDD rankings against four guarded representative real workflows. It does not execute tools and does not change runtime selection.

## Summary

- Rows: `4`
- Dry-run top1 matches representative best tool: `4/4`

| dataset | platform | real best | dry-run top3 | match | ARI | NMI | PAS | interpretation |
|---|---|---|---|---:|---:|---:|---:|---|
| `sdmbench_09_151673` | Visium | `graphst` | `graphst;banksy;stagate` | True | 0.6465 | 0.7445 | 0.019511 | aligned_top1 |
| `benchmarkst_mvc` | STARmap | `banksy` | `banksy;bass;graphst` | True | 0.5587 | 0.6769 | 0.01657 | aligned_top1 |
| `istbench_starmap` | STARmap | `banksy` | `banksy;bass;graphst` | True | 0.6361 | 0.6065 | 0.030359 | aligned_top1 |
| `benchmarkst_mhypo_0_04` | MERFISH | `banksy` | `banksy;adept;bass` | True | 0.4304 | 0.5644 | 0.046101 | aligned_top1 |

## Interpretation

- `aligned_top1` means the dry-run ranking chooses the same primary SDD tool as the representative real workflow.
- This is a scoring sanity check, not proof that the score generalizes to all datasets.
- Runtime Planner integration should still wait for dataset-derived profiles, LLM review boundaries, and result arbitration tests.

CSV companion: `docs/tool_strategy/real_profile_dryrun_vs_representative_alignment_20260602.csv`
