# COMMOT LR Coexpression Metric Evidence

Updated: 2026-06-06

## Scope

This is bounded LR-coexpression proxy pathway-recovery evidence for the Agent route. It is not full COMMOT optimal transport and not Benchmarking-CCI claim-ready evidence.

## Summary

- tool: `commot_lr_coexpression`
- source tool: `commot_import_plus_lr_coexpression_smoke`
- evidence level: `bounded_proxy_pathway_recovery`
- benchmark claim-ready: `false`
- paper aligned: `false`
- not benchmark method output: `true`
- top-k LR rows: `8`
- F1: `0.758621`
- precision: `1.000000`
- recall: `0.611111`
- TP/FP/FN/TN: `11/0/7/0`
- matched truth pathways: `18/18`

## Files

- CCI CSV: `outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression/csv/cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.csv`
- truth JSON: `data/derived/cell_communication_trials/table_s1_pathway_truth.v1.json`
- proxy_pathway_predictions_csv: `data/derived/cell_communication_trials/commot_lr_coexpression_metric_20260606/proxy_pathway_predictions.v1.csv`
- proxy_pathway_predictions_json: `data/derived/cell_communication_trials/commot_lr_coexpression_metric_20260606/proxy_pathway_predictions.v1.json`
- proxy_pathway_f1_json: `data/derived/cell_communication_trials/commot_lr_coexpression_metric_20260606/proxy_pathway_f1.v1.json`

## Warnings

- COMMOT import/Agent route is verified, but this metric uses transparent LR coexpression plus keyword-derived pathway predictions.
- Use this as bounded metric evidence for the commot_lr_coexpression bridge only; do not report it as paper-aligned CCI leaderboard performance.
