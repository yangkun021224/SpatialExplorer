# Five-Function Agent Completion Criteria

Date: 2026-06-06

This is the current execution standard for the next stage. It overrides any
older interpretation that the goal is only "main tools" or full leaderboard
completion.

## Scope

Evaluate only these five functions:

1. spatial domain detection
2. spatial variable genes
3. cell type annotation
4. deconvolution
5. cell communication

Do not prioritize GRN, Pathway, or QC for this stage.

## Corrected Tool-Coverage Policy

The SDD tool target is the full 21-tool `spatial_domain_detection` registry
scope from `src/spatial_explorer/tool_registry/tools.json`, not the older
5-tool subset used by the first five-function matrix.

Agent integration is prioritized over leaderboard reproduction. Each feasible
tool should produce an Agent/bridge/contract artifact, or the blocker must be
written with the exact missing dependency, runner, dataset, or incompatibility.

Metrics remain secondary proof. For the 5 primary benchmark functions, keep
1-2 metric comparison tables per function. QC, Pathway, and GRN do not require
metric tables in the current stage unless the user explicitly changes scope.

## Environment Policy

Do not clone or duplicate old historical environment stacks. Reuse the current
140-tool registry environment routes first, create small isolated envs only for
missing tools that cannot run cleanly in the existing envs, and keep optional
build caches external rather than bundled into the environment payload.

## Stage Acceptance Rule

Latest user clarification:

- The primary success criterion is Agent/bridge/contract integration for every
  feasible tool under the five functions.
- A tool that cannot be connected now must keep a concrete written reason:
  missing resource, missing scientific premise, framework/support-only row, or
  environment blocker.
- Metrics are supporting proof that each function can run independently through
  Agent-facing routes. They are not a request to reproduce every leaderboard.
- Each of the five functions needs at least one real or paper-derived dataset
  metric comparison table, and no function should expand beyond two comparison
  tables in this stage.
- Deconvolution only needs one metric dataset for current-stage acceptance. The
  supplemental seqFISH+ JSD/RMSE table satisfies that Deconvolution metric
  requirement; MERFISH recovery and exact paper-file recovery are future quality
  improvements, not current blockers.

## Primary Goal

The priority is **Agent integration for all feasible tools under the five
functions**.

- Do not limit the work to only the "main" tool per function.
- Every locally available and scientifically feasible tool should either be
  connected to an Agent route or have a written reason why it cannot be
  connected now.
- Import/package availability is not enough. A tool counts as Agent-connected
  only after it has an Agent/bridge/contract route with a retained output
  artifact.
- If a tool has a standalone benchmark artifact but is not yet reachable from
  Agent routing, the remaining task is to connect that route to the Agent.

## Metric Requirement

Each of the five functions must have at least one real-data or paper-derived
metric comparison table. Do not try to run every metric for every tool.

For each function, prepare **one or two comparison metric tables at most**. If
one table already proves function-level Agent capability, stop there and focus
on Agent route coverage.

Recommended evidence shape:

| function | acceptable metric table count | selected evidence shape |
|---|---:|---|
| spatial domain detection | 1-2 | ARI/NMI/PAS representative table |
| spatial variable genes | 1-2 | auPRC and Kendall table |
| cell type annotation | 1-2 | Accuracy and Macro F1 table |
| deconvolution | 1 currently enough, 2 max | supplemental seqFISH+ JSD/RMSE table; output-shape/row-sum remains route-contract evidence |
| cell communication | 1-2 | Pathway F1/Precision/Recall table for claim-ready or bounded runs |

Full leaderboard reproduction is explicitly not required for this stage.

## Current Interpretation By Function

- SDD: the corrected 21-tool SDD registry scope has no generic missing-runner
  route gap in this stage. The strict count is 19/21 native Agent-connected
  tools with metric evidence. BayesTME is non-connected because the installed
  BayesTME 1.0.0 API is deconvolution/spatial transcriptional programs, not
  native domain clustering. Nicheformer has a real Agent route attempt, but it
  is blocked by the missing pretrained `nicheformer.ckpt`; the older
  `Nicheformer-fallback(PCA+KMeans,k=7)` retained artifact is proxy-only and
  must not count as a native Nicheformer route.
  SpaGCN, stLearn, and SpatialPCA now have retained bounded contracts in
  `outputs/sdd_agent_contract_batch_20260606/`; keep them labeled as bounded
  route/output-contract evidence. BASS is not counted from `selected_tools`; it
  counts only because retained bounded `bass_domains` evidence exists. STAGATE
  has bounded retained-output metric evidence in
  `data/derived/sdd_trials/stagate_sdd_metric_evidence.v1.json`. None of these
  bounded SDD contracts should be presented as full paper-level leaderboard
  reproduction.
- SVG: SPARK-X, MoranI, Spanve, nnSVG, SPARK, SpatialDE, SOMDE, scGCO, and other
  feasible local SVG tools need Agent-routing status. Current retained
  Agent/Core8 or single-function Agent direct-template route evidence exists
  for MoranI, SPARK-X, Spanve, nnSVG, SPARK, SpatialDE, SOMDE, and scGCO.
  Current bounded metric evidence also covers these 8 real SVG tool rows via
  `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json`;
  the merged evidence is still bounded adapter evidence, not a full
  14-method/50-dataset leaderboard. Remaining SVG rows are support/resource
  rows unless a new standalone tool contract is defined.
- Cell Type: all feasible CellTypist/scANVI/SingleR/STAMapper/RCTD/Tangram/
  Scanpy/Seurat/scType-like routes need Agent status. Retained reference
  label-transfer Agent evidence now exists for Scanpy
  (`scanpy.tl.ingest`) at
  `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_scanpy_retina_dv1_20260606/agent_function_result_contract.v1.json`
  and for Seurat (`FindTransferAnchors`/`TransferData`) at
  `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_seurat_retina_dv1_20260606/agent_function_result_contract.v1.json`.
  Retained scType marker-database Agent evidence exists at
  `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_sctype_retina_dv1_20260606/agent_function_result_contract.v1.json`;
  scType is not reference-atlas transfer, and its retina DV1 0.0 metrics are
  route/output-contract evidence only.
  Use SingleR for accuracy-oriented policy and scANVI for Macro-F1-oriented
  policy, but still document every feasible tool. Celldex now counts only as a
  Celldex reference-provider + SingleR route/output-contract evidence path, not
  as a standalone annotation algorithm. Retained single-function Cell Type
  contracts that report Accuracy/Macro F1 must keep these metrics labeled as
  bounded route evidence with
  `metrics_claim=bounded_cell_type_route_metric_evidence`,
  `benchmark_claim_ready=false`, and `leaderboard_claim_ready=false` unless a
  separate paper-aligned Cell Type benchmark audit explicitly promotes them.
- Deconvolution: Tangram/RCTD/SPOTlight/CARD/SpatialDWLS/SpatialDecon/DestVI/cell2location/STdeconvolve
  Agent routes are useful even when a specific dataset lacks GT. CARD, SpatialDWLS,
  SpatialDecon, DestVI, cell2location, and STdeconvolve now have retained
  single-function Agent evidence:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_card_bc_tiny_20260606/agent_function_result_contract.v1.json`,
  `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdwls_bc_tiny_20260606/agent_function_result_contract.v1.json`,
  `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdecon_bc_tiny_20260606_fullgenes/agent_function_result_contract.v1.json`,
  `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_destvi_bc_tiny_20260606/agent_function_result_contract.v1.json`,
  `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_cell2location_bc_tiny_20260606/agent_function_result_contract.v1.json`,
  and `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stdeconvolve_bc_tiny_20260606_spotid/agent_function_result_contract.v1.json`.
  SpatialDecon uses a bounded reference-derived profile matrix and constant low
  background, not a GeoMx paper-faithful profile/background bundle.
  STdeconvolve is reference-free LDA topic proportion evidence; `topic_*`
  columns are not named biological cell types without downstream annotation.
  The retained seqFISH_10000 prediction CSVs now have a real supplemental
  spatialDWLS GT JSD/RMSE table:
  `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json`.
  It scores 16 tools, with 9 coordinate-aligned rows and 7 weaker
  ordinal-location-order fallback rows; SpatialDWLS is best among
  coordinate-aligned rows with JSD `0.063692` and RMSE `0.111658`. The exact
  `Out_cell_ratio_1x.csv` file and MERFISH `simMERFISH_20.RDS/gtSpotTopics`
  remain absent, so do not present this as complete paper leaderboard recovery.
  For the current stage, the seqFISH+ JSD/RMSE table is enough Deconvolution
  metric evidence; MERFISH is optional future quality work unless the user
  explicitly changes the scope.
- CCI: do not require full CCI leaderboard. SpaCCI/CellPhoneDB DLPFC/Table S2
  claim-ready artifacts are enough for partial metrics, and SpaCCI now has a
  retained Agent/Core8 route. `docs/CCI_TARGET_COMPARISON.md` shows both
  claim-ready DLPFC_S36B full4 artifacts remain below paper targets: SpaCCI Avg
  F1 `0.400000` vs `0.492000`, CellPhoneDB_v3 alias-aware Avg F1 `0.352941`
  vs `0.494000`. `commot_lr_coexpression` now has bounded proxy
  pathway-recovery metric evidence at
  `data/derived/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json`
  with F1 `0.758621`, precision `1.000000`, and recall `0.611111`; this is
  Agent bridge metric evidence only, not full COMMOT optimal transport or
  claim-ready CCI leaderboard evidence. CellNEST now has bounded route/schema
  metric-table evidence in
  `data/derived/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json`;
  it reports 24 cells, 48 genes, 81 raw graph edges, 40 normalized CCI rows,
  no p-value/q-value columns, and remains
  `benchmark_claim_ready=false`/`leaderboard_claim_ready=false`.
  COMMOT/CellChat/SpatialDM routes remain useful bounded/bridge routes.

## Required Output Of The Next Stage

Produce a concise five-function tool status table with:

- function
- tool
- environment status
- Agent route status
- retained output path
- metric evidence path if available
- reason if not Agent-connected

Then produce at least one and at most two metric comparison tables per function.
Do not expand into all possible metrics or all leaderboard rows unless
explicitly requested.
