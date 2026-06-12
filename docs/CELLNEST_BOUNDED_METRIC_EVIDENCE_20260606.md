# CellNEST Bounded Route/Schema Metric Evidence

Updated: 2026-06-06

## Scope

CellNEST bounded route/schema metric evidence from retained artifacts only; not benchmark/leaderboard claim-ready.

## Summary

- tool: `cellnest`
- evidence level: `bounded_route_schema_metric_table`
- metrics claim: `route_schema_evidence_only`
- benchmark claim-ready: `false`
- leaderboard claim-ready: `false`
- paper aligned: `false`
- not full CellNEST ensemble: `true`

## Route Metrics

| metric | value |
|---|---:|
| mode | `cellnest_bounded_attention` |
| n_cells | `24` |
| n_genes | `48` |
| n_raw_edges | `81` |
| n_candidate_interactions | `40` |
| num_epoch | `1` |
| top_interactions_in_json | `20` |
| n_matching_lr_pairs_in_input | `8302` |
| hidden | `8` |
| heads | `1` |
| k | `4` |
| threshold_gene_exp | `80.000000` |
| skip_normalize | `true` |
| subset_shape | `[24, 48]` |

## Schema Metrics

| metric | value |
|---|---:|
| n_result_rows | `40` |
| n_unique_interactions | `19` |
| n_unique_cell_pairs | `28` |
| has_required_cell_communication_schema | `true` |
| missing_required_columns | `[]` |
| has_score | `true` |
| has_attention_score | `true` |
| has_pvalue | `false` |
| has_qvalue | `false` |
| method_output_levels | `['cellnest_bounded_attention']` |

## Score Summary

| metric | value |
|---|---:|
| score_count | `40` |
| score_min | `0.115710` |
| score_max | `0.542401` |
| score_mean | `0.275310` |

## Files

- agent_function_contract_json: `outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/agent_function_result_contract.v1.json`
- cell_communication_result_json: `outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/csv/cell_communication_adapter_bridge/cellnest/cci_result.v1.json`
- cellnest_result_csv: `outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/csv/cell_communication_adapter_bridge/cellnest/cellnest_result.v1.csv`

## Warnings

- CellNEST evidence is bounded route/schema evidence from retained artifacts only.
- This is not benchmark/leaderboard claim-ready and must not be reported as paper-aligned CCI performance.
- No generic p-value/q-value evidence is present in the retained CellNEST output.
- The retained run uses bounded preprocess plus one CellNEST run, not the full recommended multi-run CellNEST ensemble.
- single-function Agent direct template evidence; not a full Core8 chained contract
- CCI single-function route evidence is not a CCI leaderboard or paper-aligned claim
- bounded CellNEST preprocess plus one-run attention bridge; route/schema evidence only
- CellNEST attention scores are exposed as score but no generic pvalue/qvalue is generated
- this does not run the full recommended multi-run CellNEST ensemble or CCI leaderboard workflow
