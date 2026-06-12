# STAGATE SDD Metric Evidence

Updated: 2026-06-06

## Scope

This is bounded metric evidence computed from a retained Agent/Core8 STAGATE domain output. It is not a paper-aligned STAGATE leaderboard run.

## Summary

- function: `spatial_domain_detection`
- tool: `stagate`
- source tool: `stagate_domains`
- evidence level: `bounded_retained_agent_output_metric_table`
- benchmark claim-ready: `false`
- paper aligned: `false`
- domain column: `stagate_domains`
- truth column: `region`
- n_obs/n_vars: `2000/368`
- n_domains/n_truth_classes: `7/8`
- ARI: `0.033800`
- NMI: `0.071000`
- PAS: `0.350000`
- PAS k/evaluated: `10/2000`

## Files

- Agent evidence: `outputs/core8_real_chained_wt4_20260605_173404_rerun`
- retained H5AD: `outputs/core8_real_chained_wt4_20260605_173404_rerun/data/adata_cache.h5ad`

## Warnings

- Counts as STAGATE metric evidence only because a retained stagate_domains artifact and explicit ARI/NMI/PAS table are present.
- Do not infer BASS or selected_tools evidence from this artifact.
