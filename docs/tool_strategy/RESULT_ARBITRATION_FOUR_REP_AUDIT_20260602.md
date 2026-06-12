# Result Arbitration Four Representative Audit

更新时间：2026-06-02

## Scope

This audit applies `result_arbitration_report.v1` to the four retained contract direct-SDD representative outputs.
It is a post-hoc result selection layer: it does not rerun tools and does not change Planner/Orchestrator behavior.

## Decision Rule

- With GT metrics present: primary ordering is ARI, then NMI, then lower PAS.
- Without GT metrics: selection uses persisted output evidence and lower PAS-like spatial discontinuity.
- Candidate columns not confirmed by `column_persistence_audit` are rejected before metric ranking.

## Results

| Dataset | Primary | ARI | NMI | PAS | Secondary | Rejected | Strategy |
|---|---|---:|---:|---:|---:|---:|---|
| sdmbench_09_151673 | `graphst_domains` | 0.6465 | 0.7445 | 0.019511 | 1 | 0 | ground_truth_metrics |
| benchmarkst_mvc | `banksy_domains` | 0.5587 | 0.6769 | 0.01657 | 0 | 0 | ground_truth_metrics |
| istbench_starmap | `banksy_domains` | 0.6361 | 0.6065 | 0.030359 | 0 | 0 | ground_truth_metrics |
| benchmarkst_mhypo_0_04 | `banksy_domains` | 0.4304 | 0.5644 | 0.046101 | 0 | 0 | ground_truth_metrics |

## Interpretation

- `sdmbench_09_151673` keeps `graphst_domains` as primary and `banksy_domains` as secondary because GraphST has much higher ARI/NMI despite BANKSY having slightly lower PAS.
- The other three retained representative runs each produced one persisted SDD candidate, so the arbiter marks that candidate as primary.
- This closes the immediate gap between running multiple SDD tools and exposing a single canonical primary result for downstream report generation.

## Artifacts

- JSON: `docs/tool_strategy/result_arbitration_four_rep_20260602.json`
- CSV: `docs/tool_strategy/result_arbitration_four_rep_20260602.csv`
