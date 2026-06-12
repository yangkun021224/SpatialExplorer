# SpatialExplorer Next API Handoff

时间：2026-06-12 strict postrun re-arbitration with SDD CHAOS and SVG truth/Kendall refresh

本文件仍保留为详细 handoff 兼容入口；新的首选第一入口是
`docs/NEXT_CONVERSATION_ENTRY_20260612.md`。新对话框应先读该文件，再按
其中 Read Order 读取本文件和其他当前权威文档。本文件记录当前阶段的真实
进度和 claim 边界，不保留旧 run-log 的过期结论。

## 2026-06-12 Strict-Gate Snapshot

- Current Agent/tool matrix: 8 functions, 94 tool rows, 82 Agent-connected, 74
  metric-evidence rows, 5 proxy/fallback rows, 0 needs-route rows, and 8
  blocked/resource/support rows.
- Latest full tool smoke: 140 tools tested, 136 PASS, 0 FAIL, 4 SKIP due to
  network/geoblock checks.
- Latest fresh real-data Agent output root:
  `outputs/overnight_20260609_fresh_full70/`.
- Latest fresh70 readable summary:
  `docs/CORE7_FRESH_FULL70_SUMMARY_20260609.md`. Treat older
  `CORE7_REAL_DATA_FULL_RERUN_SUMMARY_20260608` files as compatibility exports,
  not as the next-stage reading entry.
- Latest GRN full8 output root: `outputs/grn_fresh_full8_20260609/`.
- Selected paper-ranking package: `docs/leaderboard10_20260609/` keeps its
  historical name, but the active validation scope is now 9 leaderboards.
  `deconv_merfish_figure3b` is excluded by user decision due to unverified
  paper-exact spot-level ground truth. The current active audit is
  `docs/leaderboard10_20260609/AGENT_RUNTIME_LEADERBOARD9_DATASET_METRIC_AUDIT.md`
  with `audit_status=passed`, `target_rows_total=191`, and `error_counts={}`.
- Current representative real-run status is summarized by
  `docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md` and the
  strict post-run re-arbitrated gate
  `outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/agent_runtime_postrun_claim_gate.v1.json`.
  It reports strict claim-ready `5/5`. The re-arbitration reused existing
  candidate outputs only and ran `executed_command_count=0`.
- Representative paper-target outcome is still weak: the 5 claim-ready
  representatives beat only `5/16` collected paper target rows. Strict
  claim-ready means artifacts, scorer inputs, and post-run gates are valid; it
  does not mean the Agent exceeds the best paper baseline.
- SDD is claim-ready after CHAOS was computed from retained subjob h5ad spatial
  coordinates and domain CSV outputs. SVG is claim-ready after the scorer treats
  `spatial_var` as simulated truth and computes paper-style per-gene Kendall;
  SVG still misses both collected paper-best targets.
- The duplicate failed/partial fresh output root from the earlier 2026-06-09
  attempt was removed during closeout. The matrix was rebuilt afterward and
  still reports 94/82/0.
- `docs/AGENT_TOOL_GAP_MATRIX_20260606.md` and
  `docs/agent_tool_gap_matrix_20260606.v1.json` are the current per-tool route
  source of truth. `docs/CORE8_FUNCTION_STATUS_MATRIX.md` and
  `docs/core8_function_status_matrix.v1.json` are retained as older
  function-level bridge evidence.
- `docs/STAGE_CLOSEOUT_20260611.md` is the closeout manifest for this stage and
  explains the active 9-scope validation boundary, representative evidence,
  protected evidence roots, and safe cleanup policy.

## 一句话状态

SpatialExplorer 当前处于 **Core8 Agent/bridge route coverage + bounded
per-function evidence auditing** 阶段。过夜任务已把 8 个功能纳入工具矩阵，
但主要评价仍以 5 个功能为主：SDD、SVG、Cell Type、Deconvolution、CCI。
当前阶段验收口径是：优先把 5 个主功能下所有可行工具接入
Agent/bridge/contract；不能接入的工具必须写明原因；指标只用于证明每个
功能的独立 Agent 能力。每个主功能至少 1 个真实或论文数据集指标对比表，
最多 2 个；Deconvolution 当前只需要 1 个指标数据集，已有 seqFISH+
JSD/RMSE 表满足当前阶段，MERFISH 已退出当前 active leaderboard 范围；
MERFISH 和精确 paper 文件恢复只作为后续质量提升。

当前 5 个代表真实数据集的 strict claim gate 是 `5/5`：SDD、SVG、Cell
Type、Deconvolution、CCI 均为 claim-ready。但这只是 artifact/scorer/gate
闭环，不代表全部超过论文最优基线；当前 paper target 只赢了 `5/16`。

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

当前矩阵：

```text
functions=8
tool_rows=94
agent_connected=82
proxy_or_fallback_rows=5
metric_evidence=74
needs_agent_route=0
blocked_or_environment_only=8
```

08:30 CST final snapshot:

- Historical note: the 08:30 snapshot reported `79` tool rows and `0` true
  needs-route rows before the SDD catalog was corrected from the stale 5-tool
  subset to the full 21-tool registry scope. A later intermediate matrix still
  had SDD route gaps. The current regenerated matrix is `94` rows, `82`
  Agent-connected tools, `5` proxy/fallback rows, and `0` needs-route rows.
- GRN now includes retained CellOracle bounded Links Agent direct-template
  evidence:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_celloracle_paul_bounded_20260606/agent_function_result_contract.v1.json`.
- No background pytest/gdown/Agent experiment process was left running.
- Passed retained single-function Agent contracts with result paths were
  checked for existing `result_json`/`result_csv` files.
- The old failed SpatialDecon bounded contract is retained only as failure
  provenance; the matrix counts the successful `_fullgenes` contract.

## 必读顺序

1. `docs/STAGE_CLOSEOUT_20260611.md`
2. `docs/CURRENT_PROJECT_STATUS.md`
3. `docs/leaderboard10_20260609/AGENT_RUNTIME_ACTIVE9_STATUS_REPORT.md`
4. `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
5. `docs/agent_tool_gap_matrix_20260606.v1.json`
6. `docs/FIVE_FUNCTION_AGENT_COMPLETION_CRITERIA.md`
7. `docs/CCI_TOP4_RERUN_AUDIT_20260611.md`
8. `docs/CORE8_FUNCTION_STATUS_MATRIX.md`
9. `docs/DECONVOLUTION_GT_AUDIT.md`
10. `docs/DECONVOLUTION_GT_CANDIDATE_VALIDATION.md`

## 最新关键结论

- SVG route coverage improved materially: MoranI, SPARK-X, Spanve, nnSVG,
  SPARK, SpatialDE, SOMDE, and scGCO now have retained Agent/Core8 or
  single-function Agent direct-template route evidence. SOMDE required
  rebuilding `somoclu` locally from source because the previous wheel required
  `GLIBC_2.38` on this `GLIBC_2.35` host. scGCO uses the local source package's
  GMM/graph-cut core with bounded compatibility shims. SpatialDE, SOMDE, and
  scGCO now also have bounded two-dataset metric evidence in
  `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json`;
  SVG metric evidence is now 8/10, with Squidpy/SpatialExperiment still
  classified as support/resource rows.
- SpaCCI is now wired into Agent/Core8 CCI routing and is counted as `spacci` in
  the matrix. CellNEST now has a retained bounded single-function Agent route
  through official CellNEST preprocess + one-epoch `run`; its attention bundle
  is converted into the standard `cell_communication_result.v1` schema. This is
  route/schema evidence only, not a full CellNEST ensemble or CCI leaderboard
  claim. `commot_lr_coexpression` now has bounded proxy pathway-recovery
  metric evidence at
  `data/derived/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json`:
  Table S1 F1 `0.758621`, precision `1.000000`, recall `0.611111`, with
  `benchmark_claim_ready=false`.
- ADEPT now has retained bounded SDD Agent direct evidence via the real
  `legacy_pyg` ADEPT runner and produced `adept_domains`; this is route
  connectivity evidence, not a full benchmark claim. BASS now has a retained
  bounded Agent-style SDD contract through the real isolated `r_spatial` BASS
  runner and produced `bass_domains` on an 80-spot BenchmarkST MVC subset. The
  bounded BASS run reports ARI `0.3379`, NMI `0.5348`, and PAS `0.2375`; this
  is route/output-contract metric evidence, not a paper-level BASS benchmark.
  The generalized SDD contract runner has now also retained bounded Agent
  contracts for SpaGCN, stLearn, and SpatialPCA. SDD is 19/21
  Agent-connected under the strict no-fallback-counting rule. BayesTME is
  blocked because the installed BayesTME 1.0.0 API is deconvolution/spatial
  transcriptional programs, not native spatial-domain clustering. Nicheformer's
  old retained output-contract files use `Nicheformer-fallback(PCA+KMeans,k=7)`
  and are proxy/fallback only. The fresh `20260607` Agent rerun routes through
  `nicheformer_env` but is blocked by the missing pretrained checkpoint
  `nicheformer.ckpt`.
- Cell Type RCTD, Tangram, Scanpy, Seurat, scType, Celldex, and SpatialAnno now have retained
  single-function Agent direct-template route evidence on MERFISH retina
  inputs. Scanpy uses `scanpy.tl.ingest` reference label transfer; Seurat uses
  `FindTransferAnchors`/`TransferData` reference label transfer. scType uses
  marker database scoring, not reference-atlas transfer; its retina DV1
  Accuracy/Macro F1 are `0.0` and count only as route/output-contract evidence.
  Celldex is a reference provider used through SingleR, not a standalone
  annotation algorithm; its MouseRNAseqData broad-label retina DV1
  Accuracy/Macro F1 are `0.0` and count only as route/output-contract evidence.
  SpatialAnno uses marker-derived annotation; the retained DV1 run collapsed to one
  predicted label with Accuracy `0.3875` and Macro F1 `0.0931`, so it also counts
  only as route/output-contract evidence. These are bounded Agent route contracts,
  not full8 chained contracts. The retained single-function Cell Type contracts
  now explicitly carry `metrics_claim=bounded_cell_type_route_metric_evidence`,
  `benchmark_claim_ready=false`, and `leaderboard_claim_ready=false`.
- Deconvolution CARD, SpatialDWLS, SpatialDecon, DestVI, cell2location, and
  STdeconvolve now have retained single-function Agent direct-template routes
  on bounded breast cancer spatial/reference inputs. NMFreg, stereoscope, and
  STRIDE now also have fresh bounded original-adapter Agent contracts in
  `outputs/overnight_20260609_fresh_full70/`. SpiceMix, DSTG, Berglund, and SD2
  remain retained-prediction validation routes on seqFISH_10000 prediction
  tables; those four validate and normalize existing prediction tables and do
  not prove current original-algorithm execution. Supplemental spatialDWLS
  seqFISH+ GT now
  supports a real JSD/RMSE table for 16 retained seqFISH_10000 prediction CSVs:
  9 coordinate-aligned rows and 7 weaker ordinal-location-order fallback rows.
  SpatialDWLS is best among coordinate-aligned rows with JSD `0.063692` and RMSE
  `0.111658`. This is retained prediction rescoring, not new original algorithm
  execution or full leaderboard recovery.
  SpatialDWLS uses host-R Giotto DWLS matrix-level execution with `quadprog`.
  SpatialDecon uses a bounded reference-derived profile matrix and constant
  low background via local/source SpatialDecon fallback, not a GeoMx
  paper-faithful profile/background bundle. DestVI uses `scvi-tools==1.4.2`
  with an explicit `CondSCVI(prior='mog')` compatibility setting.
  cell2location uses `cell2location==0.1.5` with CPU-safe bounded epochs and
  cleaned abundance column names. STdeconvolve uses the R `STdeconvolve`
  package for reference-free LDA topic proportions. These count as Agent
  route/output-contract evidence only; STdeconvolve `topic_*` columns are not
  named biological cell types without downstream annotation. The exact
  `Out_cell_ratio_1x.csv` file and MERFISH `simMERFISH_20.RDS/gtSpotTopics`
  remain absent. These missing MERFISH/exact paper resources are not blockers
  for the current stage because one Deconvolution metric dataset is sufficient
  and seqFISH+ already provides that evidence.
- BASS is deliberately **not** counted from `selected_tools`. The previous
  Rcpp ABI load failure is caused by default user-level R library pollution;
  isolated `r_spatial` loading can import BASS. BASS now counts only because a
  real retained bounded `bass_domains` artifact exists.
- Proxy/fallback rows are tracked but not counted as real Agent tools.
- The matched GMT used in recent Pathway runs is bridge/contract evidence only,
  not a Pathway leaderboard or discovery claim.

## New Retained Outputs

SVG:

- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_sparkx_matched_gmt_20260606/core8_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_spanve_matched_gmt_20260606/core8_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_nnsvg_full8_matched_gmt_20260606/core8_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_spatialde_full8_matched_gmt_20260606/core8_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_spark_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_somde_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_scgco_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`
- `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json`

CCI:

- `outputs/overnight_agent_tool_integration_20260605/core8_agent_cci_spacci_matched_gmt_20260606/core8_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/agent_function_result_contract.v1.json`
- `data/derived/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json`
- `docs/COMMOT_LR_COEXPRESSION_METRIC_EVIDENCE_20260606.md`

SDD:

- `outputs/contract_direct_sdd_smoke_adept_benchmarkst_mvc_tiny_20260606/result.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_sdd_bass_bounded_mvc_tiny_20260606/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260606/spagcn_mvc_tiny/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260606/stlearn_mvc_tiny/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260606/spatialpca_mvc_tiny/agent_function_result_contract.v1.json`
- `outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint/agent_function_result_contract.v1.json`
- `docs/SDD_MISSING_RUNNER_AUDIT_20260606.md`

Cell Type:

- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_rctd_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_tangram_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_scanpy_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_seurat_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_sctype_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_celldex_retina_dv1_20260606/agent_function_result_contract.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_spatialanno_retina_dv1_20260606_retained2/agent_function_result_contract.v1.json`
- `outputs/overnight_celltrek_agent_20260607_retina_dv1_bounded/agent_function_result_contract.v1.json`

Deconvolution:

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

Generated matrix:

- `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
- `docs/agent_tool_gap_matrix_20260606.v1.json`
- `docs/agent_tool_gap_matrix_20260606.csv`

## Claim Boundaries

Do not report Core8 bridge smoke as a global performance score.

Stage metric scope:

- Report one or two metric comparison tables per primary function, not every
  available benchmark table.
- If a primary function already has one real or paper-derived dataset metric
  table, treat metrics as sufficient for the current stage and put effort into
  Agent route coverage or quality improvements.
- Deconvolution uses the supplemental seqFISH+ JSD/RMSE table as its current
  stage metric proof. MERFISH GT recovery remains future work unless the user
  explicitly expands the scope.

CCI:

- Claim-ready is narrow: DLPFC/Table S2 only.
- SpaCCI and CellPhoneDB have audited paper-aligned claim-ready artifacts.
- `docs/CCI_TARGET_COMPARISON.md` now compares the claim-ready DLPFC_S36B
  full4 artifacts against paper targets: SpaCCI Avg F1 `0.400000` vs target
  `0.492000`; CellPhoneDB_v3 alias-aware Avg F1 `0.352941` vs target
  `0.494000`. Both are claim-ready but below target.
- COMMOT, SpatialDM, CellChat, LR-coexpression, and CellNEST are bridge or
  bounded route/schema evidence unless the audit explicitly marks a benchmark
  claim. The spatial-contact proxy is not counted as a real CCI Agent tool.
- `commot_lr_coexpression` specifically has bounded proxy pathway-recovery F1
  `0.758621` on Table S1. It is metric evidence for the Agent bridge, not full
  COMMOT optimal transport or paper-aligned claim-ready CCI evidence.

Deconvolution:

- Tangram/RCTD/SPOTlight/CARD/SpatialDWLS/SpatialDecon/DestVI/cell2location/STdeconvolve/SpiceMix/stereoscope/STRIDE/NMFreg/DSTG/Berglund/SD2 Agent routes count.
- NMFreg/stereoscope/STRIDE have fresh bounded original-adapter contracts.
- SpiceMix/DSTG/Berglund/SD2 remain retained prediction CSV validation routes:
  they validate and normalize existing prediction tables and do not prove
  current original-algorithm execution.
- SpatialDecon uses a bounded reference-derived profile matrix and constant
  low background; it is route/output-contract evidence, not GeoMx
  paper-faithful execution.
- STdeconvolve is reference-free topic proportion evidence, not named
  biological cell-type composition.
- seqFISH_10000 retained predictions now have real supplemental spatialDWLS GT
  JSD/RMSE scoring at
  `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json`
  and `.csv`; 16 prediction CSVs scored, 9 coordinate-aligned and 7
  ordinal-location-order fallback. Best coordinate-aligned row: SpatialDWLS, JSD
  `0.063692`, RMSE `0.111658`.
- The exact paper file `Out_cell_ratio_1x.csv` is still absent, so label this as
  supplemental seqFISH+ rescoring. `Out_rect_locations_1x.csv` remains optional
  context; the current scorer uses `Out_rect_locations.csv`.
- MERFISH JSD/RMSE remains blocked by missing `simMERFISH_20.RDS`, R-side
  `gtSpotTopics` validation, and matching MERFISH prediction tables.
- Current-stage Deconvolution metric acceptance is already satisfied by the
  seqFISH+ table above; do not chase MERFISH as a blocker unless the scope is
  explicitly changed.

SVG:

- SPARK-X, MoranI, Spanve, nnSVG, SPARK, SpatialDE, SOMDE, and scGCO route
  evidence exists, and all 8 real SVG tool rows now have bounded metric
  evidence in the gap matrix.
- The current merged SVG metric evidence is 19/19 bounded adapter runs across
  13 datasets and 9 platforms, mean auPRC `0.988701`, mean Kendall `0.595544`.
  Keep claims bounded. Do not call this a full 14-method or 50-dataset
  leaderboard.

Cell Type:

- CellTypist, scANVI, SingleR, STAMapper, RCTD, Tangram, Scanpy, Seurat,
  scType, Celldex, SpatialAnno, and CellTrek now count as Agent-connected.
- RCTD/Tangram/Scanpy/Seurat/scType/Celldex/SpatialAnno are single-function Agent direct-template
  contracts with bounded truth-label metrics, not full8 chained runs. These
  contracts explicitly set `metrics_claim=bounded_cell_type_route_metric_evidence`,
  `benchmark_claim_ready=false`, and `leaderboard_claim_ready=false`. scType is
  marker database scoring, not reference-atlas transfer. Celldex is a
  reference-provider route through SingleR, not a standalone annotation
  algorithm. SpatialAnno is marker-derived annotation and low-quality route
  evidence only.
- CellTrek has a separate retained bounded scRNA-to-ST coordinate-mapping
  contract at
  `outputs/overnight_celltrek_agent_20260607_retina_dv1_bounded/agent_function_result_contract.v1.json`.
  It uses `CellTrek::celltrek_from_dist`, maps 236 reference scRNA cells onto
  80 spatial locations with 120 genes, and records
  `metrics_claim=bounded_celltrek_coordinate_mapping_evidence`. Do not score
  it as ST spot label-transfer Accuracy/Macro F1.

Pathway:

- matched-GMT runs are bridge contract evidence only.
- `msigdbr` is a gene-set resource package, not a standalone Agent route.

GRN:

- Arboreto, GENIE3, pySCENIC GRNBoost2 stage, CellOracle, SCING, Dictys,
  SCRIPro, and SCENIC+ now count as real executable Agent routes under the
  8-tool GRN source scope from `data/datasets/GRN/docs/GRN_FINAL_CLEAN.md`.
- CellOracle now has retained bounded `grn_result.v1` Agent evidence on Paul
  et al. data using local mm9 promoter base-GRN.
- SCING has retained bounded builder-stage Agent evidence on bundled
  `microglia.h5ad`; full SCING bagging/merge consensus remains out of scope.
- Arboreto and pySCENIC now auto-fall back from the default human TF list to
  the local mouse `mm_mgi_tfs.txt` when the selected input genes have no human
  TF overlap; this fixes false failures on bundled Paul mouse data.
- Dictys has retained bounded network-reconstruct Agent evidence at
  `outputs/grn_fresh_full8_20260609/dictys/agent_function_result_contract.v1.json`;
  it is not a full chromatin footprint/HOMER/binlinking pipeline claim.
- SCRIPro has retained bounded RNA/LISA reference-stage Agent evidence at
  `outputs/grn_fresh_full8_20260609/scripro/agent_function_result_contract.v1.json`;
  it is not a full metacell ISD/chromatin/multiome SCRIPro paper workflow.
- SCENIC+ has retained bounded TF-target/eRegulon Agent evidence at
  `outputs/grn_fresh_full8_20260609/scenicplus/agent_function_result_contract.v1.json`.
  The retained result JSON is
  `outputs/grn_fresh_full8_20260609/scenicplus/csv/grn_adapter_bridge/scenicplus/grn_result.v1.json`
  with `n_edges=632`, `n_tfs_used=8`, `n_genes_used=80`, and
  `n_eregulons=8`. This route imports SCENIC+ in the isolated environment and
  verifies staged multiome/cisTarget resources, but does not claim full
  enhancer-to-gene, cistrome, DEM, perturbation, or leaderboard execution.
- No motif/prior-network leaderboard truth is present.
- Coexpression fallback is proxy only.

## Remaining Route Work

Highest-value next tasks:

1. SDD: generic runner coverage is closed for the current stage, but the strict
   matrix count is 19/21 real native Agent-connected tools. BayesTME is blocked
   as a non-native SDD semantic mismatch, and Nicheformer has a real Agent route
   attempt blocked by missing `nicheformer.ckpt` after excluding the old
   PCA+KMeans fallback artifact. Keep SpaGCN, stLearn, SpatialPCA, BASS, ADEPT,
   and STAGATE labeled as bounded route evidence unless a normal-budget
   paper-aligned SDD benchmark is requested.
2. SVG: SPARK, SOMDE, and scGCO now count through retained single-function
   Agent evidence, and SpatialDE/SOMDE/scGCO metric backfills are complete.
   Support rows must not be counted as independent tools.
3. Deconvolution: 16/19 rows now count through retained Agent evidence. The
   remaining non-counted Deconvolution rows are generic Giotto/scvi
   framework/support rows plus the no-reference proxy. seqFISH_10000 retained
   predictions now have supplemental spatialDWLS GT JSD/RMSE; exact
   `Out_cell_ratio_1x.csv` recovery and MERFISH scoring remain unresolved
   future quality work, not current-stage blockers.
4. Cell Type: CellTrek now has retained bounded coordinate-mapping Agent
   evidence, so the remaining true Cell Type blocker is Azimuth. Azimuth is
   importable but lacks a local `ref.Rds`/`idx.annoy` or AzimuthData reference
   bundle required for true `RunAzimuth`; ordinary Seurat reference transfer is
   already counted as `seurat` and must not be double-counted. Seurat, scType,
   Celldex, SpatialAnno, and CellTrek route evidence is now retained.
5. CCI: there are no remaining true CCI route gaps in the matrix after
   CellNEST, and `commot_lr_coexpression` plus CellNEST now have bounded
   metric evidence. Next CCI work should be paper-aligned claim-ready quality,
   not route-count inflation.
6. GRN: All 8 real source tools now have retained executable Agent evidence.
   CellOracle, Dictys, SCRIPro, and SCENIC+ are bounded `grn_result.v1`
   contracts, not full paper workflow claims. Dictys is bounded
   network-reconstruct evidence only, SCRIPro is bounded RNA/LISA
   reference-stage evidence only, and SCENIC+ is bounded TF-target/eRegulon
   evidence only. The next GRN work is optional quality expansion toward full
   chromatin/motif-aware workflows or benchmark truth, not route-count closure.

## Verification To Run Before Claiming A New Change

Use the project Python:

```text
/home/indulge/envs/spatial-explorer/bin/python
```

Latest verified checks after CellTrek/SCENIC+ matrix synchronization:

- Matrix rebuild produced `tools=94 agent_connected=82 needs_route=0`.
- Combined SDD + Cell Type + GRN route tests: `124 passed, 8 warnings`.
- All function Agent bridge tests: `80 passed, 7 warnings`.
- Core8/Core5 contract tests: `28 passed`.
- Metrics/result arbitration tests: `52 passed`.
- Environment/resource probe tests: `17 passed`.
- Tool selection/registry/schema tests: `49 passed`.
- Data I/O, profiler, dataset registry, and dry-run alignment tests:
  `85 passed, 5 skipped`.
- Full test suite: `1058 passed, 14 skipped, 37 warnings` in 641.25s.
- `compileall` over `src/`, `scripts/build_agent_tool_gap_matrix.py`, and
  `scripts/run_agent_function_cell_type_contract.py` passed.

Current generated matrix uses specific route-evidence states for two important
non-leaderboard cases: CellTrek is
`agent_connected_coordinate_mapping_evidence`, and GRN tools without benchmark
metric tables are `agent_connected_route_schema_evidence`.
Artifact row-count sanity also passed: CellTrek retained predictions and mapped
coordinates each have 236 data rows, and SCENIC+ retained edge CSV has 632 data
rows matching the contract metrics.

Focused commands:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_tool_gap_matrix.py \
  tests/test_deconvolution_agent_bridge.py \
  tests/test_run_deconvolution_contract_trial_script.py \
  tests/test_core8_result_contract.py \
  tests/test_cci_agent_bridge.py \
  tests/test_svg_agent_bridge.py -q
```

Optional broader bridge checks:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_cell_type_agent_bridge.py \
  tests/test_deconvolution_agent_bridge.py \
  tests/test_grn_agent_bridge.py \
  tests/test_pathway_agent_bridge.py \
  tests/test_qc_agent_bridge.py -q
```

Always rebuild the matrix after route/evidence changes:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/build_agent_tool_gap_matrix.py \
  --root . \
  --out-json docs/agent_tool_gap_matrix_20260606.v1.json \
  --out-md docs/AGENT_TOOL_GAP_MATRIX_20260606.md \
  --out-csv docs/agent_tool_gap_matrix_20260606.csv
```

## Do Not Modify During Cleanup

- Do not delete `data/datasets/`, `data/derived/`, retained `outputs/`,
  `docker/`, `.venvs/`, or SDD large resources.
- Do not compress or move the SDD environment.
- Do not expose, print, or write API keys.

## Copy Prompt For A New Conversation

Add these current blocker/details when reusing the prompt below: Azimuth is
blocked until a local Azimuth reference bundle with `ref.Rds`/`idx.annoy` or
AzimuthData is available; CellTrek now has a retained bounded scRNA-to-ST
coordinate-mapping contract and must not be scored as ordinary ST spot label
transfer. Deconvolution seqFISH+ retained predictions now have supplemental
spatialDWLS GT JSD/RMSE, while exact `Out_cell_ratio_1x.csv` and MERFISH
`simMERFISH_20.RDS/gtSpotTopics` remain unresolved future quality work, not
current-stage blockers. SDD has no generic missing-runner route gap, but two
SDD rows are not counted as real native Agent-connected tools: BayesTME is
deconvolution/spatial-transcriptional-program software rather than native
domain clustering, and Nicheformer is blocked by missing
`baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt`
after the old `Nicheformer-fallback(PCA+KMeans,k=7)` artifact was excluded.
The current MVC bounded h5ad uses mouse gene symbols with 0/1020 overlap
against the Nicheformer Ensembl model-mean vocabulary, so a future Nicheformer
pass also needs Ensembl-aligned input or a reliable gene-symbol-to-Ensembl
mapping step.

```text
请进入项目路径 /mnt/f/resource/spatialexplorer_standalone，首先阅读 docs/CURRENT_PROJECT_STATUS.md、docs/AGENT_TOOL_GAP_MATRIX_20260606.md、docs/NEXT_API_DETAILED_HANDOFF_CURRENT.md、docs/FIVE_FUNCTION_AGENT_COMPLETION_CRITERIA.md 和 docs/SDD_MISSING_RUNNER_AUDIT_20260606.md。当前矩阵是 8 个功能、94 个工具行、82 个 Agent-connected、74 个 metric-evidence、5 个 proxy/fallback rows、0 个 needs-route、8 个 blocked/resource/support rows。主要评价仍以 5 个功能 SDD、SVG、Cell Type、Deconvolution、CCI 为主；QC/Pathway/GRN 先做 Agent route 覆盖，不要求指标。核心目标是所有可行工具接入 Agent/bridge/contract，不是只接主要工具；不能接入的工具必须说明具体原因。SDD 当前严格计数是 19/21 Agent-connected；BayesTME 未连接，原因是本地 BayesTME 1.0.0 API 是 deconvolution/spatial transcriptional programs，不是 native spatial-domain clustering，不能用 argmax proxy 冒充 SDD；Nicheformer 旧 retained result 是 `Nicheformer-fallback(PCA+KMeans,k=7)`，必须按 proxy/fallback 排除；新的 `outputs/sdd_agent_contract_batch_20260607/nicheformer_mvc_blocked_checkpoint/agent_function_result_contract.v1.json` 已证明 Agent route 能调到 `nicheformer_env`，且本地 source/vocabulary/env ready，但缺 `baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt`；当前 MVC bounded h5ad 与 Nicheformer Ensembl model-mean vocabulary overlap 为 0/1020，所以未来还需要 Ensembl-aligned 输入或可靠 gene-symbol 到 Ensembl 映射；下载源是 `https://data.mendeley.com/preview/87gm9hrgm8?a=d95a6dde-e054-4245-a7eb-0522d6ea7dff`，也可用 `SE_NICHEFORMER_CHECKPOINT` 指向权重。QC 当前 6/6 计入：CellBender、DropletUtils、scDblFinder、Scrublet、singleCellTK、SoupX；CellBender 通过 raw 10x h5 Agent contract 产出 `cellbender_output.h5`、filtered h5、posterior h5 和 metrics CSV，DropletUtils/scDblFinder/singleCellTK 通过 isolated-R QC Agent contracts 计入，Scrublet 的 fresh 单功能 Agent contract 是 `outputs/overnight_agent_tool_integration_20260605/agent_function_qc_scrublet_dlpfc151673_tiny_20260607/agent_function_result_contract.v1.json`，SoupX 的保留 Agent contract 是 `outputs/overnight_agent_tool_integration_20260605/agent_function_qc_soupx_dlpfc151673_tiny_20260606/agent_function_result_contract.v1.json`。Cell Type 当前 12/14 计入；CellTrek 的 retained bounded coordinate-mapping contract 是 `outputs/overnight_celltrek_agent_20260607_retina_dv1_bounded/agent_function_result_contract.v1.json`，它映射 scRNA cells 到 ST coordinates，不计算普通 ST spot label Accuracy/F1；Azimuth 仍因缺 `ref.Rds`/`idx.annoy` 或 AzimuthData reference bundle 阻塞。GRN 当前 8/8 都有真实 bounded executable Agent routes：Arboreto、GENIE3、pySCENIC GRNBoost2 stage、CellOracle、SCING、Dictys、SCRIPro、SCENIC+；SCENIC+ fresh contract 是 `outputs/grn_fresh_full8_20260609/scenicplus/agent_function_result_contract.v1.json`，写出 `grn_result.v1.json` 和 `grn_edges.v1.csv`，指标为 `n_edges=632`、`n_tfs_used=8`、`n_genes_used=80`、`n_eregulons=8`。Dictys 只声明 bounded network-reconstruct，不声明完整 chromatin footprint/HOMER/binlinking pipeline；SCRIPro 只声明 bounded RNA/LISA reference stage，不声明完整 metacell ISD/chromatin/multiome workflow；SCENIC+ 只声明 bounded TF-target/eRegulon route，不声明完整 enhancer-to-gene/cistrome/DEM/perturbation/leaderboard workflow。SpaGCN、stLearn、SpatialPCA 已有 bounded Agent contracts。环境策略是不复制旧历史大环境；当前 registry 是 140 工具，旧 139 taxonomy 已删除，optional build cache 已外部化。优先复用当前主环境和 side env，缺失工具才建小环境；不要删除 data/datasets、data/derived、retained outputs、docker latest 镜像或当前 .venvs，不要写入或回显 API key。
```
