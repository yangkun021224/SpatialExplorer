# SpatialExplorer Current Project Status

更新时间：2026-06-12 next-conversation handoff closeout

## New Conversation Entry

For a new API key or a new dialogue, start from
`docs/NEXT_CONVERSATION_ENTRY_20260612.md`. It is the current single-entry
handoff and should be read before older closeout, status, or leaderboard files.
It records the current clean git boundary, read order, project goal, code
structure, active 9 leaderboard scope, Representative5 result, environment/data
boundaries, and the next-stage Agent selection/configuration optimization plan.

## 2026-06-12 Strict-Gate Snapshot

- Agent/tool matrix remains `functions=8`, `tool_rows=94`,
  `agent_connected=82`, `metric_evidence=74`, `needs_agent_route=0`,
  `proxy_or_fallback_rows=5`, and `blocked_or_environment_only=8`.
- Latest install/connectivity smoke tested 140 tools: 136 PASS, 0 FAIL, 4 SKIP
  due to network/geoblock checks.
- The stale `docs/tool_strategy/TOOL_TAXONOMY_139.md` historical document has
  been removed. Current registry-level planning uses the 140-tool `tools.json`,
  regenerated `baselines/docs/TOOL_ENV_MATRIX.md`, and regenerated
  `docs/tool_strategy/tool_capability_matrix.csv`.
- 2026-06-12 cleanup removed optional external build caches
  `baselines/envs/gh_tarball_cache/` and `baselines/envs/bioc_data_cache/`,
  plus old `baselines-r-tools-full` snapshot tags. Current side environments,
  current Docker `latest` images, `data/`, and retained `outputs/` were
  preserved. Details: `docs/ENVIRONMENT_CLEANUP_20260612.md`.
- Latest fresh real-data Agent evidence is retained under
  `outputs/overnight_20260609_fresh_full70/`; the older duplicate
  failed/partial fresh directory was removed during closeout.
- Latest fresh70 summary entry point:
  `docs/CORE7_FRESH_FULL70_SUMMARY_20260609.md`. The older
  `docs/CORE7_REAL_DATA_FULL_RERUN_SUMMARY_20260608.md` name is retained only
  as a compatibility export and should not be the next-stage reading entry.
- Latest GRN evidence is `outputs/grn_fresh_full8_20260609/`, with all 8 GRN
  tools producing bounded Agent contracts.
- The selected paper-ranking package remains
  `docs/leaderboard10_20260609/` by historical directory name, but the active
  validation scope is now 9 leaderboards. `deconv_merfish_figure3b` is excluded
  by user decision because paper-exact spot-level ground truth was not verified.
  The active dataset/metric audit is
  `docs/leaderboard10_20260609/AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`
  and reports `audit_status=passed`, `target_rows_total=191`, and
  `error_counts={}`.
- Five representative real top-N Agent datasets were re-arbitrated with the
  strict paper-claim gate:
  `outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/agent_runtime_postrun_claim_gate.v1.json`.
  This reuses existing candidate outputs only (`executed_command_count=0`) and
  reports strict paper-claim-ready `5/5`.
- Representative result summary: SDD GraphST is now paper-claim-ready after the
  scorer computes subjob-level CHAOS from retained h5ad spatial coordinates
  and domain CSV outputs; GraphST beats NMI and one CHAOS target but misses ARI,
  PAS, and one CHAOS target. SVG nnSVG is now claim-ready after the scorer
  treats `spatial_var` as simulated truth rather than the MoranI carrier method
  and computes Kendall with the paper-style per-gene mean correlation. SVG still
  misses both collected paper-best targets. Cell Type SingleR misses STAMapper
  accuracy but is claim-ready; Deconvolution RCTD beats RMSE but misses JSD and
  is claim-ready; CCI SpaCCI is claim-ready but misses F1 and Recall, while
  SpatialDM is metric-best for Precision.
- Paper-target gap report remains conservative: the 5 representatives beat
  `5/16` collected paper target rows, with no missing Agent metrics. Strict
  claim-ready means artifacts/scorer/gate are valid; it does not mean the Agent
  exceeds the best paper baseline.
- Representative5 selection-error audit is now generated at
  `docs/REPRESENTATIVE5_SELECTION_ERROR_AUDIT_20260612.md` and
  `docs/representative5_selection_error_audit.v1.json`. It confirms
  `top1_metric_best_hit=1/5`, `topN_metric_best_coverage=5/5`, and classifies
  the current gaps as `selection_priority_error=4`,
  `metric_tradeoff_error=3`, `resource_or_runtime_block=1`, and
  `tool_capability_limit=5`.
- `docs/AGENT_TOOL_GAP_MATRIX_20260606.md` and
  `docs/agent_tool_gap_matrix_20260606.v1.json` are the current per-tool route
  source of truth. `docs/CORE8_FUNCTION_STATUS_MATRIX.md` and
  `docs/core8_function_status_matrix.v1.json` are retained as older
  function-level bridge evidence only.
- `docs/STAGE_CLOSEOUT_20260611.md` records the current cleanup boundary and
  supersedes the 2026-06-09/2026-06-10 closeout notes.

## Stage

SpatialExplorer is in **Core8 Agent/bridge route coverage + bounded
per-function evidence auditing**.

The overnight pass now tracks all 8 Core8 functions, but the main evaluation
target remains the 5-function stage:

1. spatial domain detection
2. spatial variable genes
3. cell type annotation
4. deconvolution
5. cell communication

QC, Pathway, and GRN are tracked for Agent/bridge route coverage and evidence
boundaries, not as current primary benchmark targets.

Current-stage acceptance rule:

- Prioritize Agent/bridge/contract integration for every feasible tool in the
  5 primary functions.
- Any tool that cannot be connected now must have a concrete reason recorded in
  the matrix or status docs.
- Metrics are supporting proof of independent Agent capability, not a full
  leaderboard-reproduction mandate.
- Each primary function needs at least one real or paper-derived dataset metric
  comparison table, with a maximum of two tables per function in this stage.
- Deconvolution is accepted with one active metric dataset for this stage: the
  supplemental seqFISH+ JSD/RMSE table. MERFISH GT recovery and exact
  `Out_cell_ratio_1x.csv` recovery remain optional future quality work unless
  the scope changes; MERFISH is not a current formal-run blocker.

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

## Current Matrix

Current generated matrix:

```text
functions=8
tool_rows=94
agent_connected=82
proxy_or_fallback_rows=5
metric_evidence=74
needs_agent_route=0
blocked_or_environment_only=8
```

Primary files:

- `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
- `docs/agent_tool_gap_matrix_20260606.v1.json`
- `docs/OVERNIGHT_AGENT_TOOL_INTEGRATION_REPORT_20260606.md`
- `docs/FIVE_FUNCTION_AGENT_COMPLETION_CRITERIA.md`

The older 08:30 CST snapshot reported `tool_rows=79` and
`needs_agent_route=0` before the SDD catalog was corrected from the stale
5-tool subset to the full 21-tool registry scope. A later 95-row intermediate
matrix still had SDD route gaps before the SDD contract runner was generalized.
Current planning must use the regenerated matrix above.

## Latest Progress

New route evidence added during the overnight pass:

- SVG: SPARK-X, Spanve, nnSVG, SpatialDE, SPARK, SOMDE, and scGCO now have
  retained Agent/Core8 or single-function Agent direct-template route evidence
  in addition to MoranI. SOMDE required rebuilding `somoclu` locally from
  source because the previous wheel required `GLIBC_2.38` on a `GLIBC_2.35`
  host. scGCO required local compatibility shims for NumPy/Pandas/PySAL API
  drift while still using the scGCO GMM/graph-cut core. Bounded SVG metric
  evidence now also includes SpatialDE, SOMDE, and scGCO two-dataset
  80-gene backfills in
  `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json`;
  this raises SVG metric evidence to 8/10 while keeping
  Squidpy/SpatialExperiment as support/resource rows.
- CCI: SpaCCI is wired into the Agent/Core8 CCI route and normalized in the gap
  matrix as `spacci`. CellNEST now has a retained bounded Agent
  direct-template route through official CellNEST preprocess + `run` with one
  epoch; it writes CellNEST attention rows into the project
  `cell_communication_result.v1` schema. A derived bounded route/schema metric
  table is retained in
  `data/derived/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json`.
  This is route/schema evidence only, not a full CellNEST ensemble or CCI
  leaderboard claim. The
  `commot_lr_coexpression` Agent bridge now has bounded proxy pathway-recovery
  metric evidence in
  `data/derived/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json`:
  Table S1 F1 `0.758621`, precision `1.000000`, recall `0.611111`. This is
  LR coexpression + keyword-derived pathway evidence, not full COMMOT optimal
  transport and not claim-ready Benchmarking-CCI evidence.
- SDD: ADEPT now has a retained bounded Agent direct route through the real
  `legacy_pyg` ADEPT runner and produced `adept_domains`; this is connectivity
  evidence, not a full benchmark claim. BASS now has a retained bounded
  Agent-style SDD contract through the real `r_spatial` BASS runner and
  produced `bass_domains` on an 80-spot BenchmarkST MVC subset. The bounded
  BASS run reports ARI `0.3379`, NMI `0.5348`, and PAS `0.2375`; this counts
  as route/output-contract metric evidence, not a paper-level BASS benchmark.
  STAGATE now has a separate bounded metric table computed from retained
  Agent/Core8 `stagate_domains` output in
  `data/derived/sdd_trials/stagate_sdd_metric_evidence.v1.json`: ARI
  `0.0338`, NMI `0.0710`, and PAS `0.350000` against retained `region`
  labels. This counts as bounded retained-output STAGATE metric evidence, not
  a paper-aligned STAGATE leaderboard run. The SDD contract runner now also
  connects BayesSpace, CCST, conST, DeepST, MENDER, Novae, PRECAST,
  SEDR, SpaceFlow, SPACEL, Spatial-MGCN, SpaGCN, SpatialPCA, and stLearn through
  retained bounded Agent contracts. SDD is now 19/21 Agent-connected with metric
  evidence under the strict no-fallback-counting rule. BayesTME is blocked as a
  semantic mismatch: the installed BayesTME 1.0.0 API is deconvolution/spatial
  transcriptional programs, not native domain clustering. Nicheformer's old
  retained `20260606` result method was `Nicheformer-fallback(PCA+KMeans,k=7)`
  and is tracked only as proxy/fallback evidence. The `20260607` rerun now
  routes through `nicheformer_env` and the real runner but is blocked by the
  missing pretrained checkpoint `nicheformer.ckpt`; it must not count as a
  native Nicheformer Agent route until that checkpoint is supplied and a real
  embedding/KMeans output is retained.
- Cell Type: RCTD, Tangram, Scanpy, Seurat, scType, Celldex, and SpatialAnno now have retained single-function Agent
  direct-template contracts using real MERFISH retina reference/spatial inputs.
  Scanpy uses `scanpy.tl.ingest` reference label transfer, and Seurat uses
  `FindTransferAnchors`/`TransferData` reference label transfer. scType uses
  marker database scoring, not reference-atlas transfer; its retina DV1
  `0.0` Accuracy/Macro F1 is route/output-contract evidence only. Celldex is
  a reference provider used through SingleR, not a standalone annotation
  algorithm; its MouseRNAseqData broad-label retina DV1 run has Accuracy
  `0.0` and Macro F1 `0.0`, so it counts only as route/output-contract
  evidence. SpatialAnno uses marker-derived annotation; its retina DV1 output
  collapsed to one label with Accuracy `0.3875` and Macro F1 `0.0931`, so it also counts only as
  route/output-contract evidence. These prove Agent route connectivity and
  bounded adapter metrics; they are not full8 chained contracts or full
  leaderboard claims. The retained single-function Cell Type contracts now
  explicitly carry `metrics_claim=bounded_cell_type_route_metric_evidence`,
  `benchmark_claim_ready=false`, and `leaderboard_claim_ready=false`.
- Deconvolution: CARD, SpatialDWLS, SpatialDecon, DestVI, cell2location, and
  STdeconvolve now have retained single-function Agent direct-template routes
  on bounded breast cancer spatial/reference inputs. NMFreg, stereoscope, and
  STRIDE now also have fresh bounded original-adapter Agent contracts in
  `outputs/overnight_20260609_fresh_full70/`. SpiceMix, DSTG, Berglund, and SD2
  remain retained-prediction validation routes on seqFISH_10000 prediction
  tables; those four validate and normalize existing prediction tables and do
  not prove current original-algorithm execution. Supplemental spatialDWLS
  seqFISH+ spot-level
  GT now supports a real JSD/RMSE table for the 16 retained seqFISH_10000
  prediction CSVs: 9 tools are coordinate-aligned through `Out_rect_locations.csv`,
  and 7 tools are ordinal-location-order fallback evidence. The current best
  coordinate-aligned row is SpatialDWLS with JSD `0.063692` and RMSE `0.111658`.
  CARD
  required installing `TOAST` -> `MuSiC`; SpatialDWLS uses host-R Giotto DWLS
  matrix-level execution with `quadprog`; SpatialDecon uses the local/source
  SpatialDecon implementation when the R package is not installed, derives the
  profile matrix from bounded reference h5ad labels, and uses a constant low
  background rather than a GeoMx paper-faithful background/profile bundle;
  DestVI uses `scvi-tools==1.4.2` with an explicit `CondSCVI(prior='mog')`
  compatibility setting; cell2location uses `cell2location==0.1.5` with
  CPU-safe bounded regression/location epochs and cleaned abundance column
  names; STdeconvolve uses the R `STdeconvolve` package for reference-free LDA
  topic proportions. These are route and output-contract evidence only, not
  paper-aligned original algorithm execution or a full leaderboard rerun;
  STdeconvolve `topic_*` columns are not named cell types without downstream
  annotation.
- Matrix quality: proxy/fallback rows are not counted as Agent-connected; BASS
  is no longer counted from `selected_tools`. The previous R/Rcpp load failure
  is caused by default user-level R library pollution; isolated `r_spatial`
  loading can import BASS, and BASS now counts only because a real retained
  `bass_domains` artifact is present.
  Squidpy/SpatialExperiment/msigdbr and GRN ctxcore/dask/distributed are now
  classified as support/resource/dependency rows rather than true needs-route
  tools. After correcting SDD to the full 21-tool registry scope and running the
  bounded SDD contract batch, the current generated matrix has no true
  `needs_agent_route` rows.

New retained full8 contracts:

- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_nnsvg_full8_matched_gmt_20260606/core8_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_spatialde_full8_matched_gmt_20260606/core8_result_contract.v1.json`

These are bounded route evidence, not full leaderboard claims.

New retained SDD evidence:

- `outputs/contract_direct_sdd_smoke_adept_benchmarkst_mvc_tiny_20260606/result.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_sdd_bass_bounded_mvc_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260606/spagcn_mvc_tiny/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260606/stlearn_mvc_tiny/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260606/spatialpca_mvc_tiny/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint/agent_function_result_contract.v1.json`
- `data/derived/sdd_trials/stagate_sdd_metric_evidence.v1.json`
- `docs/STAGATE_SDD_METRIC_EVIDENCE_20260606.md`
- `docs/SDD_MISSING_RUNNER_AUDIT_20260606.md`

New retained Cell Type Agent evidence:

- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_rctd_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_tangram_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_scanpy_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_seurat_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_sctype_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_celldex_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_spatialanno_retina_dv1_20260606_retained2/agent_function_result_contract.v1.json`

New retained SVG single-function Agent evidence:

- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_spark_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_somde_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_scgco_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`

New retained SVG bounded metric evidence:

- `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json`
  now merges SPARK-X platform expansion plus SpatialDE/SOMDE/scGCO metric
  backfills as current bounded SVG evidence: 19/19 completed, 13 datasets,
  9 platforms, mean auPRC `0.988701`, mean Kendall `0.595544`. This remains
  bounded adapter evidence, not a full 14-method or 50-dataset SVG leaderboard.

New retained Deconvolution single-function Agent evidence:

- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_card_bc_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdwls_bc_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdecon_bc_tiny_20260606_fullgenes/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_destvi_bc_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_cell2location_bc_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stdeconvolve_bc_tiny_20260606_spotid/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spicemix_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stereoscope_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stride_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_nmfreg_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_dstg_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_berglund_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_sd2_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`

New retained CCI single-function Agent evidence:

- `outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/agent_function_result_contract.v1.json`
  - CellNEST official preprocess + one-epoch `run` on a 24-cell, 48-gene
    bounded IPMN expression subset.
  - Raw CellNEST evidence includes 24 nodes, 81 input graph edges, CUDA
    training, and an attention bundle converted to 40 standard CCI rows.
  - Derived route/schema metric evidence:
    `data/derived/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json`
    and `docs/CELLNEST_BOUNDED_METRIC_EVIDENCE_20260606.md`.
  - Evidence boundary: Agent route/output-contract metric table only; no
    generic p-value/q-value, no full CellNEST multi-run ensemble, and no CCI
    benchmark/leaderboard claim.

## Function Matrix

| function | Agent-connected / tools | evidence boundary | main remaining gap |
|---|---|---|---|
| QC | 6/6: CellBender, DropletUtils, scDblFinder, Scrublet, singleCellTK, SoupX | retained Agent/bridge contracts with bounded route metrics; no doublet/ambient/per-cell QC GT leaderboard claim | All six canonical QC tools now have retained real small-test evidence. CellBender uses raw 10x h5 and writes `cellbender_output.h5`, filtered h5, posterior h5, and metrics CSV at `outputs/overnight_agent_tool_integration_20260605/qc_cellbender_dlpfc_raw_20260606/agent_function_result_contract.v1.json`; DropletUtils/scDblFinder/singleCellTK use isolated-R QC Agent contracts, with the accepted runs at `outputs/overnight_agent_tool_integration_20260605/agent_function_qc_dropletutils_dlpfc151673_tiny_20260607_pass4/agent_function_result_contract.v1.json`, `outputs/overnight_agent_tool_integration_20260605/agent_function_qc_scdblfinder_dlpfc151673_tiny_20260607_pass3/agent_function_result_contract.v1.json`, and `outputs/overnight_agent_tool_integration_20260605/agent_function_qc_singlecelltk_dlpfc151673_tiny_20260607_mito_preserved/agent_function_result_contract.v1.json`; Scrublet now also has a fresh single-function Agent direct contract at `outputs/overnight_agent_tool_integration_20260605/agent_function_qc_scrublet_dlpfc151673_tiny_20260607/agent_function_result_contract.v1.json`; SoupX is retained at `outputs/overnight_agent_tool_integration_20260605/agent_function_qc_soupx_dlpfc151673_tiny_20260606/agent_function_result_contract.v1.json` |
| SDD | 19/21 Agent-connected; BayesTME is blocked as a semantic mismatch and Nicheformer is blocked by missing pretrained checkpoint after excluding the old fallback run | representative ARI/NMI/PAS evidence exists for retained bounded SDD contracts; SpaGCN, stLearn, and SpatialPCA now have bounded Agent contracts; BayesTME deconvolution argmax would be proxy-only; Nicheformer's old `Nicheformer-fallback(PCA+KMeans,k=7)` artifact is proxy-only, and the fresh `20260607` Agent rerun is `blocked_by_resources=true` for missing `nicheformer.ckpt` | no generic missing-runner route gap remains; next SDD work is downloading/placing the Nicheformer checkpoint, rerunning real Nicheformer embedding output, quality/normal-budget benchmarking, and environment cleanup |
| SVG | 8/10: MoranI, SPARK-X, Spanve, nnSVG, SPARK, SpatialDE, SOMDE, scGCO | all 8 real SVG tool rows now have bounded metric evidence; SPARK, SOMDE, and scGCO also have single-function Agent direct-template routes; not full 14-method leaderboard | Squidpy and SpatialExperiment remain support/resource rows, not independent SVG tools |
| Cell Type | 12/14: CellTypist, scANVI, SingleR, STAMapper, RCTD, Tangram, Scanpy, Seurat, scType, Celldex, SpatialAnno, CellTrek | bounded truth-label evidence for label-transfer/marker routes; RCTD/Tangram/Scanpy/Seurat/scType/Celldex/SpatialAnno are single-function Agent direct-template contracts, not full8 chained runs; those contracts now explicitly carry `metrics_claim=bounded_cell_type_route_metric_evidence`, `benchmark_claim_ready=false`, and `leaderboard_claim_ready=false`; scType is marker database scoring, Celldex is a reference-provider route through SingleR rather than a standalone annotation algorithm, and SpatialAnno is marker-derived annotation, so these are route/output-contract evidence rather than full reference-transfer or leaderboard evidence. CellTrek now has a separate retained bounded scRNA-to-ST coordinate-mapping Agent contract at `outputs/overnight_celltrek_agent_20260607_retina_dv1_bounded/agent_function_result_contract.v1.json`; it maps 236 reference scRNA cells onto 80 spatial locations using 120 genes and records `metrics_claim=bounded_celltrek_coordinate_mapping_evidence`, so no ST spot Accuracy/Macro F1 is computed for that route | Azimuth is blocked because no local `ref.Rds`/`idx.annoy` or AzimuthData reference bundle is available for a true `RunAzimuth` route; CellTrek is not a spot-label-transfer route and should not be scored as one |
| Deconvolution | 16/19: Tangram, RCTD, SPOTlight, CARD, SpatialDWLS, SpatialDecon, DestVI, cell2location, STdeconvolve, SpiceMix, stereoscope, STRIDE, NMFreg, DSTG, Berglund, SD2 | adapter contracts and retained prediction evidence; CARD, SpatialDWLS, SpatialDecon, DestVI, cell2location, and STdeconvolve are single-function Agent direct-template routes; NMFreg, stereoscope, and STRIDE have fresh bounded original-adapter contracts in `outputs/overnight_20260609_fresh_full70/`; SpiceMix, DSTG, Berglund, and SD2 remain retained prediction CSV validation routes that normalize existing prediction tables and do not prove current original-algorithm execution; supplemental spatialDWLS seqFISH+ GT now supports a real 16-tool seqFISH_10000 JSD/RMSE table, with 9 coordinate-aligned rows and 7 weaker ordinal fallback rows; SpatialDecon uses a bounded reference-derived profile matrix and constant low background, not a GeoMx paper-faithful bundle; STdeconvolve is reference-free topic evidence, not named cell-type composition | generic Giotto/scvi rows remain framework/support-only; exact `Out_cell_ratio_1x.csv` and MERFISH `simMERFISH_20.RDS/gtSpotTopics` remain absent |
| Pathway | 6/7: GSEApy, fgsea, clusterProfiler, decoupler, AUCell, GSVA | bridge/biological recovery evidence, not direct leaderboard | msigdbr is a resource package, not a standalone route |
| CCI | 7/8: COMMOT, LR coexpression bridge, CellChat, CellPhoneDB, SpaCCI, SpatialDM, CellNEST | SpaCCI/CellPhoneDB claim-ready only for audited DLPFC/Table S2 artifacts; LR coexpression has bounded proxy pathway-recovery F1 `0.758621` on Table S1; CellNEST has bounded attention route/schema metric-table evidence only | spatial-contact proxy is not counted; expand claim-ready CCI reproductions only with paper-aligned statistical settings |
| GRN | 8/8 real source tools have executable Agent routes: `arboreto_grnboost2`, `pyscenic_grnboost2`, `genie3`, `celloracle`, `scing`, `dictys`, `scripro`, `scenicplus` | interpretation/route contract only; no motif/prior-network leaderboard truth. Current fresh full8 contracts are retained under `outputs/grn_fresh_full8_20260609/`, with one `agent_function_result_contract.v1.json`, `grn_result.v1.json`, and `grn_edges.v1.csv` per GRN tool | SCENIC+ has retained bounded TF-target/eRegulon evidence at `outputs/grn_fresh_full8_20260609/scenicplus/csv/grn_adapter_bridge/scenicplus/grn_result.v1.json`. It imports SCENIC+ in the isolated env and verifies local multiome/cisTarget resources, but it does not claim the full enhancer-to-gene/cistrome/DEM/perturbation/leaderboard workflow. Dictys is executable only for the bounded network-reconstruct stage and does not claim the full chromatin footprint/HOMER/binlinking pipeline. SCRIPro is executable only for the bounded RNA/LISA reference stage and does not claim full metacell ISD/chromatin/multiome workflow. `ctxcore`/`dask`/`distributed` are dependency rows, and coexpression fallback is proxy-only |

## Five-Function Metric Scope

Use at most these current metric evidence bundles for stage reporting:

| primary function | selected metric evidence | current-stage metric status |
|---|---|---|
| SDD | representative ARI/NMI/PAS tables, including retained bounded BASS/STAGATE evidence | satisfied; improve only if a normal-budget paper-aligned benchmark is requested |
| SVG | `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json` | satisfied; bounded adapter evidence, not full 14-method/50-dataset leaderboard |
| Cell Type | retained single-function truth-label Accuracy/Macro F1 contracts | satisfied as bounded route metric evidence; do not overclaim leaderboard quality |
| Deconvolution | `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json` and `.csv` | satisfied with one seqFISH+ dataset; MERFISH and exact paper-file recovery are future quality work |
| CCI | `docs/CCI_TARGET_COMPARISON.md` plus bounded COMMOT/CellNEST evidence where needed | satisfied for partial metrics; improve paper-aligned quality before adding more metric tables |

## Claim Boundaries

Evidence labels must stay explicit:

- `benchmark` or `bounded_benchmark`: metric evidence with a real target/GT
  boundary.
- `bridge_smoke`: Agent/adapter/contract route works, but this is not a
  performance claim.
- `proxy`: plumbing or weak substitute evidence only.
- `blocked`: missing GT, missing resources, or invalid scientific premise.

## Remaining Blockers

The generated `blocked_or_environment_only_count=8` summary combines 7
`blocked_or_environment_only` rows plus Nicheformer's retained
`agent_route_blocked_by_runtime_requirements` row. None of these should be
inflated into a passed Agent route without new scientific inputs:

| function | tool | current reason | automatic next step |
|---|---|---|---|
| SDD | BayesTME | installed BayesTME API is deconvolution/spatial transcriptional programs, not native SDD clustering | none; keep semantic blocker unless scope is changed |
| SDD | Nicheformer | real runner/env/source/vocabulary route exists, but `nicheformer.ckpt` is missing; current MVC h5ad also has 0/1020 overlap with the Ensembl model-mean vocabulary | requires checkpoint plus Ensembl-aligned input or reliable gene-symbol-to-Ensembl mapping |
| SVG | SpatialExperiment | R container/resource, not standalone SVG method | keep resource row |
| SVG | Squidpy | support/framework row; standalone SVG route is counted as MoranI | keep support row |
| Cell Type | Azimuth | R package is importable, but no local `ref.Rds`/`idx.annoy` or AzimuthData reference bundle exists for true `RunAzimuth` | requires user-provided/reference-bundle input, then a dedicated Azimuth adapter/contract |
| Deconvolution | Giotto | broad framework/support row; DWLS capability is counted under SpatialDWLS | keep framework row |
| Deconvolution | scvi | broad framework/support row; deconvolution capability is counted under DestVI | keep framework row |
| Pathway | msigdbr | gene-set resource package, not standalone enrichment route | keep resource row |

There is no single valid "Core8 global score".

Pathway matched-GMT runs are bridge/contract evidence only. Do not report them
as Pathway leaderboard or biological discovery claims.

CCI claim-ready evidence is narrow:

- scope: DLPFC/Table S2 only
- tools: SpaCCI and CellPhoneDB paper-aligned artifacts
- target comparison: `docs/CCI_TARGET_COMPARISON.md`
- result: SpaCCI Avg F1 `0.400000` vs paper target `0.492000`;
  CellPhoneDB_v3 alias-aware Avg F1 `0.352941` vs paper target `0.494000`.
  Both are claim-ready but below target; neither beats the paper target.

CCI bounded bridge metric evidence:

- `commot_lr_coexpression`: `data/derived/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json`
  reports Table S1 proxy pathway-recovery F1 `0.758621`, precision `1.000000`,
  recall `0.611111` from 8 LR coexpression rows. It is metric evidence for the
  Agent bridge only; `benchmark_claim_ready=false`.
- `cellnest`: `data/derived/cell_communication_trials/cellnest_bounded_metric_evidence.v1.json`
  reports bounded route/schema counts from the retained CellNEST run: 24 cells,
  48 genes, 81 raw graph edges, 40 normalized CCI rows, and no p-value/q-value
  columns. It is CellNEST route/schema metric evidence only;
  `benchmark_claim_ready=false` and `leaderboard_claim_ready=false`.

Deconvolution metric boundary:

- seqFISH_10000 retained predictions now have a real supplemental spatialDWLS
  GT JSD/RMSE table at
  `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json`
  and `.csv`; 16 prediction CSVs were scored, with 9 coordinate-aligned rows and
  7 weaker ordinal-location-order fallback rows.
- Best coordinate-aligned row: SpatialDWLS, JSD `0.063692`, RMSE `0.111658`.
- The exact paper path/file `Out_cell_ratio_1x.csv` is still absent, so keep
  this labeled as supplemental seqFISH+ rescoring rather than exact paper-file
  recovery.
- `Out_rect_locations_1x.csv` is tracked as optional/auxiliary location context;
  the current scorer uses `Out_rect_locations.csv`.
- MERFISH JSD/RMSE remains blocked by missing `simMERFISH_20.RDS` plus R-side
  validation of usable `gtSpotTopics` and matching MERFISH prediction tables.
- Because the current stage only requires one Deconvolution metric dataset, the
  missing MERFISH resources and exact `Out_cell_ratio_1x.csv` are not blockers
  for current-stage acceptance.

## Environment

Use:

```text
/home/indulge/envs/spatial-explorer/bin/python
```

Import-ready does not equal benchmark-ready. Retained Agent/bridge artifacts
are required before a tool is counted as Agent-connected.

## Do Not Delete Or Compress

- `data/datasets/`
- `data/derived/`
- retained `outputs/`
- `docs/tool_strategy/`
- `docs/validation_audits/`
- `docs/nature_methods_scope/`
- `docker/`
- `.venvs/`
- original large SDD environment/resources

Do not expose or write API keys.

## Next Work

Recommended next sequence:

1. Start from `docs/NEXT_CONVERSATION_ENTRY_20260612.md`; it is the current
   API-switch entry and supersedes older ad hoc handoff files.
2. Keep `docs/AGENT_TOOL_GAP_MATRIX_20260606.md` as the source of truth for
   Core8 Agent route coverage, and keep the generated matrix interpretation at
   `needs_agent_route=0` unless the project scope changes.
3. Do not launch full Active9 or an expensive real all-feasible sweep as the
   first action. The next required task is a no-execution all-feasible-tool
   sweep preflight for the 5 representative real datasets.
4. In that preflight, list every function-matched feasible or near-feasible
   tool for each dataset, including runner script, environment route, required
   inputs, scorer availability, expected artifacts, resource blockers, and
   safe parallelism. Do not interpret this as all 140 registry tools for every
   dataset.
5. After the user reviews the preflight, run the 5 representative datasets
   across all feasible tools, score every valid output, and use the results to
   improve `agent_runtime.selection_policy` and per-function configuration.
6. Only after Representative5 improves or root causes are clearly documented
   should the remaining active9 datasets or full Active9 run be proposed.
7. Continue to keep claim-ready, bounded route evidence, retained-prediction
   validation, and paper-best wins separate in every report.
