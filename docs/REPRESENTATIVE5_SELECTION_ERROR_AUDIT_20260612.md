# Representative5 Selection Error Audit

- schema: `agent_runtime_representative_selection_error_audit.v1`
- tasks: `5`
- claim-ready: `5/5`
- top1 metric-best hit: `1/5`
- topN metric-best coverage: `5/5`
- paper targets beaten: `5/16`
- claim boundary: `claim-ready` is not `paper-best win`; it validates artifacts, scorer inputs, and post-run gates.
- leakage policy: Paper target values must remain post-run evaluation data and must not be fed into a priori tool selection or runner parameter search.
- issue categories: `{'metric_tradeoff_error': 3, 'resource_or_runtime_block': 1, 'selection_priority_error': 4, 'tool_capability_limit': 5}`

## Task Audit

| leaderboard | function | claim-ready | top1 | topN | selected claim-ready | metric-best tools | paper best methods | paper targets | categories |
|---|---|---:|---|---|---|---|---|---:|---|
| `sdd_dlpfc_12_slices_crossbenchmark` | `spatial_domain_detection` | true | `graphst` | `graphst`, `banksy`, `stagate`, `spagcn` | `graphst` | `graphst` | `GraphST`, `DeepST`, `BASS`, `CCST` | 3/8 | tool_capability_limit |
| `svg_01_10x_visium_mouse_brain` | `spatial_variable_genes` | true | `sparkx` | `sparkx`, `nnsvg`, `spanve`, `moran_i` | `nnsvg` | `nnsvg`, `moran_i` | `GPcounts`, `SpatialDE2` | 0/2 | selection_priority_error, metric_tradeoff_error, tool_capability_limit |
| `celltype_merfish_hypothalamic` | `cell_type_annotation` | true | `stamapper` | `stamapper`, `tangram`, `rctd`, `singler` | `singler` | `singler` | `STAMapper` | 0/1 | selection_priority_error, tool_capability_limit |
| `deconv_seqfish_figure3a` | `deconvolution` | true | `cell2location` | `cell2location`, `rctd`, `card`, `spatialdwls` | `rctd` | `rctd`, `spatialdwls` | `RCTD`, `SpiceMix` | 1/2 | selection_priority_error, metric_tradeoff_error, tool_capability_limit |
| `cci_mosta_s37b_detail` | `cell_communication` | true | `commot` | `commot`, `spacci`, `spatialdm`, `cellphonedb` | `spacci` | `spacci`, `spatialdm` | `SpaCCI`, `CellPhoneDB_v3`, `SpaTalk` | 1/3 | selection_priority_error, resource_or_runtime_block, metric_tradeoff_error, tool_capability_limit |

## Per-Task Detail

### sdd_dlpfc_12_slices_crossbenchmark
- top1 hit metric-best: `true`
- topN contains metric-best: `true`
- selection regret: `0.0`
- categories: `tool_capability_limit`

### svg_01_10x_visium_mouse_brain
- top1 hit metric-best: `false`
- topN contains metric-best: `true`
- selection regret: `0.233396492414`
- categories: `selection_priority_error, metric_tradeoff_error, tool_capability_limit`

### celltype_merfish_hypothalamic
- top1 hit metric-best: `false`
- topN contains metric-best: `true`
- selection regret: `0.398661162289`
- categories: `selection_priority_error, tool_capability_limit`

### deconv_seqfish_figure3a
- top1 hit metric-best: `false`
- topN contains metric-best: `true`
- selection regret: `0.36183`
- categories: `selection_priority_error, metric_tradeoff_error, tool_capability_limit`

### cci_mosta_s37b_detail
- top1 hit metric-best: `false`
- topN contains metric-best: `true`
- selection regret: `None`
- blocked candidates: `commot`, `cellphonedb`
- categories: `selection_priority_error, resource_or_runtime_block, metric_tradeoff_error, tool_capability_limit`

## Policy Recommendations

- Do not use paper target values during tool selection; keep paper targets only for post-run evaluation.
- Keep `claim-ready` and `paper-best win` as separate report fields and separate gating decisions.
- Train or tune the selector on post-run feedback so top1 ranking accounts for dataset modality, metric direction, and previous representative regrets.
- Use metric-aware arbitration for multi-metric leaderboards: run top-N, then select per primary metric and report tradeoffs per secondary metric.
- Resolve blocked top-ranked tools separately before interpreting selector quality; runtime/resource blockers can make the a priori top1 unobservable.
- For claim-ready but below-paper results, optimize runner parameters or expand candidates before concluding the framework can beat the collected paper baselines.
