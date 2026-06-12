# Overnight Agent Tool Integration Report

Updated: 2026-06-07 SCENIC+ GRN and CellTrek bounded routes supersede original overnight snapshot

## Scope

This report covers the overnight Agent/bridge integration pass across all 8
Core8 functions. The main project evaluation scope is still the 5-function
stage: SDD, SVG, Cell Type, Deconvolution, and CCI. QC, Pathway, and GRN are
tracked here for route coverage and evidence boundaries only.

Metric work remains bounded. Do not interpret bridge smoke outputs as full
leaderboard or paper-level benchmark claims.

The latest matrix classifies resource/dependency rows separately from true
route gaps. Squidpy/SpatialExperiment/msigdbr and GRN ctxcore/dask/distributed
are support/resource/dependency rows. After correcting SDD from the stale
5-tool subset to the full 21-tool registry scope and running the bounded SDD
contract batch, the current generated matrix has no true needs-route rows.

## Current Matrix

Generated files:

- `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`
- `docs/agent_tool_gap_matrix_20260606.v1.json`
- `docs/agent_tool_gap_matrix_20260606.csv`

Historical note: the original overnight pass used an older 79-row matrix before
the SDD 21-tool scope correction, and an intermediate 80-connected snapshot
before the retained bounded SCENIC+ Agent contract. Do not use those snapshots
for current planning; use the current matrix below and
`docs/CURRENT_PROJECT_STATUS.md`.

Current corrected summary after SDD route closure, SCENIC+ bounded GRN execution,
and CellTrek bounded coordinate mapping:

```text
functions=8
tool_rows=94
agent_connected=82
proxy_or_fallback_rows=5
metric_evidence=74
needs_agent_route=0
blocked_or_environment_only=8
```

## Function Status

| function | tools | Agent-connected | metric evidence | remaining route gaps / blockers |
|---|---:|---:|---:|---|
| QC | 6 | 6 | 6 | CellBender, DropletUtils, scDblFinder, Scrublet, singleCellTK, and SoupX are retained QC Agent/bridge routes. CellBender has a real raw 10x h5 Agent contract with retained `cellbender_output.h5`, filtered h5, posterior h5, and metrics CSV; DropletUtils, scDblFinder, and singleCellTK have retained isolated-R contracts, including the mito-preserved singleCellTK DLPFC run. These are bounded route metrics, not doublet/ambient/per-cell QC leaderboard claims. |
| SDD | 21 | 19 | 19 | Generic SDD runner coverage is closed for the current stage, but the strict real-native count is 19/21. BayesTME is blocked as a semantic mismatch because the installed API is deconvolution/spatial transcriptional programs, not native domain clustering. Nicheformer has a real Agent route through `nicheformer_env`, and local source/vocabulary are ready, but native execution is blocked by missing `nicheformer.ckpt`; the current MVC bounded h5ad also has 0/1020 overlap with the Nicheformer Ensembl model-mean vocabulary, so a future run needs Ensembl-aligned input or reliable gene-symbol-to-Ensembl mapping. The old `Nicheformer-fallback(PCA+KMeans,k=7)` output remains proxy-only and is not counted as a real native Agent route. SpaGCN, stLearn, and SpatialPCA now have bounded Agent contracts; BASS is not counted from `selected_tools` and counts only because retained `bass_domains` evidence exists. |
| SVG | 10 | 8 | 8 | MoranI, SPARK-X, Spanve, nnSVG, SPARK, SpatialDE, SOMDE, and scGCO now have retained Agent/Core8 or single-function Agent direct-template evidence plus bounded metric evidence. Squidpy/SpatialExperiment are support/resource rows rather than independent SVG tools. |
| Cell Type | 14 | 12 | 11 | CellTypist, scANVI, SingleR, STAMapper, RCTD, Tangram, Scanpy, Seurat, scType, Celldex, SpatialAnno, and CellTrek count. RCTD/Tangram/Scanpy/Seurat/scType/Celldex/SpatialAnno evidence is single-function Agent direct-template route evidence with bounded MERFISH retina metrics, not a full8 chained contract. These retained contracts now explicitly carry `metrics_claim=bounded_cell_type_route_metric_evidence`, `benchmark_claim_ready=false`, and `leaderboard_claim_ready=false`. scType is marker database scoring, not reference-atlas transfer, so its 0.0 retina metrics are route/output-contract evidence only. Celldex is a reference provider used through SingleR, not a standalone annotation algorithm; its MouseRNAseqData broad-label retina DV1 Accuracy/Macro F1 are 0.0 and count as route/output-contract evidence only. SpatialAnno is marker-derived annotation; the bounded run collapsed to one label with Accuracy 0.3875 and Macro F1 0.0931, so it is route/output-contract evidence only. CellTrek now has retained bounded scRNA-to-ST coordinate-mapping Agent evidence at `outputs/overnight_celltrek_agent_20260607_retina_dv1_bounded/agent_function_result_contract.v1.json`, mapping 236 reference scRNA cells onto 80 spatial locations with 120 genes and `metrics_claim=bounded_celltrek_coordinate_mapping_evidence`; it does not compute ST spot Accuracy/Macro F1. Azimuth is blocked without a local `ref.Rds`/`idx.annoy` or AzimuthData reference bundle for true `RunAzimuth`. |
| Deconvolution | 19 | 16 | 16 | Tangram, RCTD, SPOTlight, CARD, SpatialDWLS, SpatialDecon, DestVI, cell2location, STdeconvolve, SpiceMix, stereoscope, STRIDE, NMFreg, DSTG, Berglund, and SD2 count. SpiceMix/stereoscope/STRIDE/NMFreg/DSTG/Berglund/SD2 are retained prediction CSV contract routes that validate and normalize existing prediction tables; they do not execute the original algorithms. Supplemental spatialDWLS seqFISH+ GT now supports real JSD/RMSE for 16 retained seqFISH_10000 prediction CSVs: 9 coordinate-aligned rows and 7 weaker ordinal fallback rows; SpatialDWLS is best among coordinate-aligned rows with JSD `0.063692` and RMSE `0.111658`. SpatialDecon uses a bounded reference-derived profile matrix and constant low background, not a GeoMx paper-faithful profile/background bundle. STdeconvolve is reference-free `topic_*` proportion evidence, not named biological cell-type composition. Exact `Out_cell_ratio_1x.csv` and MERFISH `simMERFISH_20.RDS/gtSpotTopics` remain absent. |
| Pathway | 7 | 6 | 6 | GSEApy, fgsea, clusterProfiler, decoupler, AUCell, GSVA count. msigdbr is a gene-set resource package, not a standalone route. |
| CCI | 8 | 7 | 7 | COMMOT, LR coexpression bridge, CellChat, CellPhoneDB, SpaCCI, SpatialDM, and CellNEST count. LR coexpression now has bounded proxy pathway-recovery metric evidence; CellNEST now has bounded attention route/schema metric-table evidence; spatial-contact proxy is not counted. |
| GRN | 8 real source tools (+ proxy row tracked separately) | 8 real executable | 1 | Arboreto, GENIE3, pySCENIC GRNBoost2 stage, CellOracle, SCING, Dictys, SCRIPro, and SCENIC+ count as real Agent-connected source tools. Dictys is bounded network-reconstruct evidence only, not a full chromatin footprint/HOMER/binlinking pipeline claim. SCRIPro is bounded RNA/LISA reference-stage evidence only, not a full metacell ISD/multiome SCRIPro paper workflow. SCENIC+ now has retained bounded TF-target/eRegulon evidence at `outputs/grn_agent_lightcheck_20260607_scenicplus_fresh_executable/agent_function_result_contract.v1.json` with 632 edges and 8 eRegulons; it is not a full enhancer-to-gene/cistrome/DEM/perturbation/leaderboard workflow claim. CellOracle is bounded Links route/schema evidence on Paul et al. data with local mm9 base-GRN. Arboreto/pySCENIC now auto-select the local mouse TF list on bundled Paul data when the default human TF list has no overlap. Coexpression fallback is proxy-only. |

## 2026-06-06 QC/GRN Recheck Addendum

- CellBender was rechecked against local raw 10x/SpaceRanger h5 resources. Raw
  inputs exist, including DLPFC `151673_raw_feature_bc_matrix.h5`. The installed
  site-packages CellBender 0.3.0 route failed at checkpoint pickle, but the
  retained local CellBender source has a dill-enabled checkpoint implementation.
  Running the Agent route with that source on `PYTHONPATH` produced
  `cellbender_output.h5`, `cellbender_output_filtered.h5`,
  `cellbender_output_posterior.h5`, `cellbender_output_metrics.csv`, and
  `qc_cellbender_result.v1.json`. HTML report generation still failed because
  `jupyter` is unavailable, but the retained h5/metrics outputs are valid and
  CellBender now counts as bounded QC Agent route evidence.
- SDD was re-audited with stricter fallback detection: the count is now 19/21
  real native Agent-connected tools. BayesTME remains a semantic mismatch rather
  than a native SDD route gap. Nicheformer now has a real Agent route attempt
  through `nicheformer_env`, but native execution remains blocked by missing
  `nicheformer.ckpt`; the old `Nicheformer-fallback(PCA+KMeans,k=7)` artifact
  is retained only as proxy/fallback provenance and not counted.
- GRN was re-audited: Dictys now has a retained bounded network-reconstruct
  Agent contract. This counts for bounded Agent route coverage but does not
  claim the full chromatin footprint/HOMER/binlinking Dictys pipeline. The
  original 2026-06-06 SCENIC+ blocker is superseded by the fresh 2026-06-07
  bounded SCENIC+ Agent contract below; current GRN route coverage is 8/8 real
  source tools. ctxcore/dask/distributed are dependency rows, and coexpression
  fallback remains proxy-only.

## 2026-06-07 GRN 8-Tool Agent Contract Addendum

The GRN scope is now the 8 real source tools listed in
`data/datasets/GRN/docs/GRN_FINAL_CLEAN.md`, excluding dependency-only rows and
excluding `coexpression_proxy_fallback` from the source-tool count.

Real executable Agent contracts:

- Arboreto:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_arboreto_paul_auto_tf_bounded_20260607/agent_function_result_contract.v1.json`
  - status `passed`, 2189 edges, 11 TFs, 200 genes; default human TF list
    automatically fell back to local mouse `mm_mgi_tfs.txt`.
- pySCENIC GRNBoost2 stage:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_pyscenic_paul_auto_tf_bounded_20260607/agent_function_result_contract.v1.json`
  - status `passed`, 1000 edges, 11 TFs, 200 genes; ctx/motif pruning and
    AUCell remain out of scope.
- GENIE3:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_genie3_paul_mouse_tf_bounded_20260607/agent_function_result_contract.v1.json`
  - status `passed`, 833 edges, 7 TFs, 120 genes.
- CellOracle:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_celloracle_paul_bounded_20260606/agent_function_result_contract.v1.json`
  - status `passed`, 2000 edges, 87 TFs, 1400 genes, 2 clusters.
- SCING:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_scing_microglia_bounded_20260607_final/agent_function_result_contract.v1.json`
  - status `passed`, 160 edges, 39 TFs, 60 genes; bounded builder-stage
    contract only, no full bagging/merge consensus.
- Dictys:
  `outputs/grn_agent_lightcheck_20260607_dictys_fresh_executable_osmfish2/agent_function_result_contract.v1.json`
  - status `passed`, 152 edges, 8 TF-like regulators, 20 genes; bounded
    network-reconstruct contract only, no full chromatin footprint/HOMER/
    binlinking pipeline.
- SCRIPro:
  `outputs/grn_agent_lightcheck_20260607_scripro_fresh_executable/agent_function_result_contract.v1.json`
  - status `passed`, 160 edges, 8 regulators, 60 query genes; bounded
    RNA/LISA reference-stage contract only, no full SCRIPro metacell ISD,
    chromatin/multiome, or paper benchmark workflow.
- SCENIC+:
  `outputs/grn_agent_lightcheck_20260607_scenicplus_fresh_executable/agent_function_result_contract.v1.json`
  - status `passed`, 632 edges, 8 TFs, 80 genes, 8 eRegulons; bounded
    TF-target/eRegulon contract only, no full enhancer-to-gene/cistrome/DEM/
    perturbation or leaderboard workflow.

Superseded blocked provenance:

- SCENIC+:
  `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_scenicplus_blocked_20260607/agent_function_result_contract.v1.json`
  - status `blocked`; retained only as historical failure provenance. It is no
    longer the current SCENIC+ status and must not be used to downgrade GRN from
    8/8 executable.

## New Evidence Produced

Selected new retained evidence:

- `outputs/overnight_agent_tool_integration_20260605/agent_function_grn_celloracle_paul_bounded_20260606/agent_function_result_contract.v1.json`
  - status: `passed`
  - GRN tool: `celloracle`
  - evidence: bounded CellOracle Links route on bundled Paul et al. data using
    `layers['raw_count']`, local mm9 promoter base-GRN, 120 cells, 1400 genes,
    2 clusters, and 2000 regulator-target edges
  - limitation: route/schema interpretation evidence only; no prior-network,
    motif-pruning, perturbation-simulation, or GRN leaderboard claim

- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_nnsvg_full8_matched_gmt_20260606/core8_result_contract.v1.json`
  - status: `passed`, results: `8`
  - SVG tool: `nnsvg`
  - SVG ranking: 20 genes
  - limitation: GRN fell back to `coexpression_proxy_fallback`; this run counts for nnSVG route evidence, not GRN benchmark evidence.
- `outputs/overnight_agent_tool_integration_20260605/core8_agent_svg_spatialde_full8_matched_gmt_20260606/core8_result_contract.v1.json`
  - status: `passed`, results: `8`
  - SVG tool: `spatialde`
  - SVG ranking: 20 genes
  - limitation: bounded SpatialDE adapter; p/q values use clipped chi-square and BH correction; GRN was proxy fallback.

Previously produced and now counted correctly:

- `core8_agent_svg_sparkx_matched_gmt_20260606`: SPARK-X Agent/Core8 route.
- `core8_agent_svg_spanve_matched_gmt_20260606`: Spanve Agent/Core8 route.
- `core8_agent_cci_spacci_matched_gmt_20260606`: SpaCCI Agent/Core8 route.
- `outputs/contract_direct_sdd_smoke_adept_benchmarkst_mvc_tiny_20260606/result.json`: ADEPT Agent direct route evidence. This used `SE_ADEPT_EPOCHS=2` for bounded connectivity verification and is not a benchmark-performance claim.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_sdd_bass_bounded_mvc_tiny_20260606/agent_function_result_contract.v1.json`: BASS Agent-style SDD route evidence through the real isolated `r_spatial` BASS runner. The bounded 80-spot BenchmarkST MVC run produced `bass_domains` with ARI `0.3379`, NMI `0.5348`, and PAS `0.2375`. This is route/output-contract metric evidence, not a paper-level BASS benchmark.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_rctd_retina_dv1_20260606/agent_function_result_contract.v1.json`: RCTD Cell Type Agent direct-template evidence, 80-cell MERFISH retina bounded run, Accuracy `0.837500`, Macro F1 `0.505181`; `benchmark_claim_ready=false`.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_tangram_retina_dv1_20260606/agent_function_result_contract.v1.json`: Tangram Cell Type Agent direct-template evidence, 80-cell MERFISH retina bounded run, Accuracy `0.150000`, Macro F1 `0.112141`; `benchmark_claim_ready=false`.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_scanpy_retina_dv1_20260606/agent_function_result_contract.v1.json`: Scanpy Cell Type Agent direct-template evidence using `scanpy.tl.ingest` reference label transfer, 80-cell MERFISH retina bounded run, Accuracy `0.512500`, Macro F1 `0.357722`; `benchmark_claim_ready=false`.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_seurat_retina_dv1_20260606/agent_function_result_contract.v1.json`: Seurat Cell Type Agent direct-template evidence using `FindTransferAnchors`/`TransferData` reference label transfer, 80-cell MERFISH retina bounded run, Accuracy `0.587500`, Macro F1 `0.477352`; `benchmark_claim_ready=false`.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_sctype_retina_dv1_20260606/agent_function_result_contract.v1.json`: scType Cell Type Agent direct-template evidence using marker database scoring, 80-cell MERFISH retina bounded run, Accuracy `0.000000`, Macro F1 `0.000000`; `benchmark_claim_ready=false`. This counts for route/output-contract connectivity only, not reference-transfer performance.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_celldex_retina_dv1_20260606/agent_function_result_contract.v1.json`: Celldex reference-provider route using SingleR with MouseRNAseqData, 80-cell MERFISH retina bounded run, Accuracy `0.000000`, Macro F1 `0.000000`; `benchmark_claim_ready=false`. This counts for route/output-contract connectivity only; Celldex is not a standalone annotation algorithm and the broad MouseRNAseqData labels do not match the retina truth label space.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_celltype_spatialanno_retina_dv1_20260606_retained2/agent_function_result_contract.v1.json`: SpatialAnno Cell Type Agent direct-template evidence using marker-derived annotation, 80-cell MERFISH retina bounded run, Accuracy `0.387500`, Macro F1 `0.093093`; `benchmark_claim_ready=false`. The prediction collapsed to one label and R loglik output includes NaN iterations, so this counts for route/output-contract connectivity only, not high-quality annotation performance.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_spark_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`: SPARK SVG Agent direct-template evidence, 80-spot x 120-gene mouse brain bounded run, 40 genes ranked. This counts for SPARK route connectivity, not a full8 chained contract.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_somde_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`: SOMDE SVG Agent direct-template evidence, 60-spot x 120-gene mouse brain bounded run, 40 genes ranked. This counts for SOMDE route connectivity, not a full8 chained contract or SVG leaderboard claim.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_svg_scgco_mouse_brain_tiny_20260606/agent_function_result_contract.v1.json`: scGCO SVG Agent direct-template evidence, 40-spot x 40-gene mouse brain bounded run with 20 genes ranked. This counts for scGCO route/output-contract connectivity, not a full8 chained contract or SVG leaderboard claim.
- `outputs/svg_contract_trial_20260606_metric_backfill_scgco_somde_spatialde/svg_trial_result.v1.json`: bounded SVG metric backfill for SOMDE and SpatialDE on mouse brain plus STARmap at 80 genes. SOMDE completed 2/2 with mean auPRC `0.985348` and mean Kendall `0.703193`; SpatialDE completed 2/2 with mean auPRC `0.989132` and mean Kendall `0.488640`. The original scGCO rows in this batch failed before the NumPy `in1d` compatibility shim and are superseded by the retry artifact below.
- `outputs/svg_contract_trial_20260606_metric_backfill_scgco_retry/svg_trial_result.v1.json`: bounded scGCO retry after adding the NumPy 2.x `np.in1d -> np.isin` compatibility shim. scGCO completed 2/2 with mean auPRC `0.977781` and mean Kendall `0.447336`.
- `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json`: merged current SVG metric evidence. It now includes SPARK-X platform expansion plus SpatialDE/SOMDE/scGCO backfills, 19/19 completed runs across 13 datasets and 9 platforms, mean auPRC `0.988701`, mean Kendall `0.595544`.
- `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json` and `.csv`: real supplemental spatialDWLS seqFISH+ GT JSD/RMSE scoring for 16 retained seqFISH_10000 prediction CSVs. Coordinate-aligned rows: 9; ordinal-location-order fallback rows: 7. Best coordinate-aligned row: SpatialDWLS, JSD `0.063692`, RMSE `0.111658`.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_card_bc_tiny_20260606/agent_function_result_contract.v1.json`: CARD Deconvolution Agent direct-template evidence, bounded breast cancer run, 19 spots x 49 cell types after CARD QC, row-normalized proportions. This counts for CARD route connectivity, not JSD/RMSE scoring.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdwls_bc_tiny_20260606/agent_function_result_contract.v1.json`: SpatialDWLS Deconvolution Agent direct-template evidence, bounded breast cancer run, 20 spots x 49 cell types and 85 shared genes after filtering. This counts for route/output-contract connectivity, not JSD/RMSE scoring.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdecon_bc_tiny_20260606_fullgenes/agent_function_result_contract.v1.json`: SpatialDecon Deconvolution Agent direct-template evidence, bounded breast cancer run, 20 spots x 49 cell types and 105 shared genes in the Agent contract. It uses a reference-derived profile matrix and constant low background through local/source SpatialDecon fallback; this counts for route/output-contract connectivity, not GeoMx paper-faithful execution or JSD/RMSE scoring.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_destvi_bc_tiny_20260606/agent_function_result_contract.v1.json`: DestVI Deconvolution Agent direct-template evidence, bounded breast cancer run, 12 spots x 49 cell types and 40 shared genes, row-normalized proportions. This uses `scvi-tools==1.4.2` and an explicit `CondSCVI(prior='mog')` compatibility setting; it counts for DestVI route/output-contract connectivity, not JSD/RMSE scoring.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_cell2location_bc_tiny_20260606/agent_function_result_contract.v1.json`: cell2location Deconvolution Agent direct-template evidence, bounded breast cancer run, 10 spots x 49 cell types and 30 shared genes, row-normalized proportions with cleaned cell type column names. This uses `cell2location==0.1.5` and CPU-safe bounded epochs; it counts for cell2location route/output-contract connectivity, not JSD/RMSE scoring.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stdeconvolve_bc_tiny_20260606_spotid/agent_function_result_contract.v1.json`: STdeconvolve Deconvolution Agent direct-template evidence, bounded breast cancer run, 80 spots x 4 reference-free LDA topics and 12 genes, row-normalized `spot_id,topic_*` proportions. This counts for STdeconvolve route/output-contract connectivity, not named cell-type composition or JSD/RMSE scoring.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spicemix_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`: SpiceMix retained prediction CSV Agent route, 71 spots x 6 cell types from seqFISH_10000 retained predictions, row-normalized with no NaN/negative entries. This validates an existing prediction table and does not execute the original SpiceMix algorithm.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stereoscope_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`: stereoscope retained prediction CSV Agent route, 71 spots x 6 cell types, row-normalized with no NaN/negative entries. This is route/output-contract evidence only.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_stride_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`: STRIDE retained prediction CSV Agent route, 71 spots x 6 cell types, row-normalized with no NaN/negative entries. This is route/output-contract evidence only.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_nmfreg_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`: NMFreg retained prediction CSV Agent route, 71 spots x 6 cell types, row-normalized with no NaN/negative entries. This is route/output-contract evidence only.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_dstg_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`: DSTG retained prediction CSV Agent route, 71 spots x 6 cell types, row-normalized with no NaN/negative entries. This is route/output-contract evidence only.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_berglund_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`: Berglund retained prediction CSV Agent route, 71 spots x 6 cell types, row-normalized with no NaN/negative entries. This is route/output-contract evidence only.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_sd2_seqfish10000_retained_20260606/agent_function_result_contract.v1.json`: SD2 retained prediction CSV Agent route, 71 spots x 6 cell types, row-normalized with no NaN/negative entries. This is route/output-contract evidence only.
- `outputs/overnight_agent_tool_integration_20260605/agent_function_cci_cellnest_bounded_20260606/agent_function_result_contract.v1.json`: CellNEST CCI Agent direct-template evidence using official preprocess + one-epoch run on a 24-cell x 48-gene bounded subset. The converted standard CCI table has 40 rows from 81 raw CellNEST graph edges. This is route/schema evidence only, not CCI benchmark performance.
- `data/derived/cell_communication_trials/cci_target_comparison.v1.json` and `docs/CCI_TARGET_COMPARISON.md`: claim-ready DLPFC_S36B target comparison for retained SpaCCI and CellPhoneDB full4 artifacts. SpaCCI Avg F1 is 0.400000 vs paper target 0.492000; CellPhoneDB_v3 alias-aware Avg F1 is 0.352941 vs paper target 0.494000. Both are claim-ready but below target.
- `data/derived/cell_communication_trials/commot_lr_coexpression_metric_evidence.v1.json` and `docs/COMMOT_LR_COEXPRESSION_METRIC_EVIDENCE_20260606.md`: bounded metric evidence for the `commot_lr_coexpression` Agent bridge on IPMN/Table S1. The proxy pathway-recovery summary reports F1 `0.758621`, precision `1.000000`, recall `0.611111`, TP/FP/FN/TN `11/0/7/0`, with `benchmark_claim_ready=false`.

Adapter probes also succeeded:

- `outputs/overnight_agent_tool_integration_20260605/svg_adapter_nnsvg_probe_20260606/nnsvg_svg_result.v1.json`
- `outputs/overnight_agent_tool_integration_20260605/svg_adapter_spatialde_probe_20260606/spatialde_svg_result.v1.json`

## Code And Matrix Fixes

- `src/spatial_explorer/agents/analyst_agent.py`
  - SpaCCI direct CCI route is wired through `run_spacci_cci_adapter`.
  - Alias `spacci_global_pvalue -> spacci` is supported.
  - ADEPT direct SDD route is wired through a `legacy_pyg` subprocess that calls real `baselines.runners.adept_runner.run()` and imports `adept_domains`.
- `src/spatial_explorer/core8_result_contract.py`
  - SVG contract discovery accepts any `csv/svg_adapter_bridge/*/*_svg_result.v1.json`, not only MoranI.
- `baselines/runners/_dataset_loader.py`
  - Avoids duplicating platform path prefixes such as `data/datasets/visium/visium/...`.
- `baselines/runners/adept_runner.py`
  - Supports `SE_ADEPT_EPOCHS` for bounded connectivity checks; default remains 1000 epochs.
- `scripts/build_agent_tool_gap_matrix.py`
  - Proxy/fallback rows are tracked but not counted as real Agent-connected.
  - Contract tool names are normalized by function, so SpaCCI is not split from `spacci_global_pvalue`.
  - Direct SDD evidence is now inferred from actual `accuracy.results[].column` values such as `banksy_domains`, `graphst_domains`, or `adept_domains`, not from `selected_tools`. This prevents BASS from being counted without a real BASS output.
  - Single-function SDD contracts with real domain-column metrics, including
    bounded BASS `bass_domains`, are counted as SDD Agent metric evidence.
  - Single-function `agent_function_result_contract.v1` artifacts are counted
    only when status is `passed`; this supports retained Agent direct-template
    evidence without pretending it is a full8 chained contract.
  - `commot_lr_coexpression_metric_evidence.v1.json` is counted as bounded CCI
    metric evidence only when schema/tool/metrics fields match the expected
    LR-coexpression evidence contract.
- `scripts/build_commot_lr_coexpression_metric_evidence.py`
  - Builds proxy pathway predictions from the retained LR coexpression CCI CSV,
    scores them against Benchmarking-CCI Table S1 truth, and writes a bounded
    metric evidence summary plus Markdown. The output is explicitly not
    claim-ready CCI leaderboard evidence.
- `scripts/run_agent_function_cell_type_contract.py`
  - Runs the Cell Type Agent direct template on real reference/spatial h5ad inputs
    and writes `agent_function_result_contract.v1.json`.
- `scripts/run_agent_function_svg_contract.py`
  - Runs one SVG tool through the Agent direct template on a bounded h5ad subset
    and writes `agent_function_result_contract.v1.json`.
- `scripts/run_agent_function_deconvolution_contract.py`
  - Runs one Deconvolution tool through the Agent direct template on bounded
    spatial/reference h5ad inputs and writes `agent_function_result_contract.v1.json`.
  - Supports retained prediction CSV routes for SpiceMix, stereoscope, STRIDE,
    NMFreg, DSTG, Berglund, and SD2 via `--retained-prediction-csv`; reference
    h5ad is not required for these retained prediction contract routes.
  - If the Agent template falls back and no adapter result JSON is produced, it
    now writes a retained `status=failed` contract instead of crashing before
    the failure can be audited.
- `src/spatial_explorer/core5/deconvolution_adapters.py`
  - Adds a bounded CARD adapter using `createCARDObject` and
    `CARD_deconvolution`; output remains `deconvolution_result.v1`.
  - Adds a bounded SpatialDWLS adapter using host-R Giotto
    `makeSignMatrixDWLSfromMatrix` plus matrix-level DWLS optimization. The
    route filters non-finite, zero, and non-variable genes before fitting and
    writes the same `deconvolution_result.v1` contract.
  - Adds a bounded SpatialDecon adapter using the local/source SpatialDecon
    implementation when the R package is not installed. The route writes a
    reference-derived profile matrix, uses a constant low background for Visium
    h5ad inputs, and emits the same row-normalized `deconvolution_result.v1`
    contract.
  - Adds a bounded DestVI adapter using `scvi-tools==1.4.2`
    `CondSCVI`/`DestVI`, CPU-safe tiny defaults, explicit `prior='mog'` for the
    current `from_rna_model` API, and row-normalized `deconvolution_result.v1`
    output.
  - Adds a bounded cell2location adapter using `cell2location==0.1.5`,
    CPU-safe regression/location training, raw abundance retention, cleaned
    `q05cell_abundance_w_sf_`-style column prefixes, and row-normalized
    `deconvolution_result.v1` output.
  - Adds a bounded STdeconvolve adapter using the R `STdeconvolve` package for
    reference-free LDA topics. The normalized CSV uses `spot_id` as the first
    column header; `topic_*` columns are not named biological cell types without
    downstream annotation.
  - Adds a retained prediction CSV adapter that writes `deconvolution_result.v1`
    for existing prediction tables, normalizes rows, clips invalid values, and
    labels the mode as `retained_prediction_contract`.
- `src/spatial_explorer/core5/svg_adapters.py`
  - Adds a bounded SOMDE adapter using the package's `SomNode` flow and
    normalized `svg_result.v1` output. `somoclu` was rebuilt locally from
    source to resolve a GLIBC mismatch in the previous wheel.
  - Adds a bounded scGCO adapter using the scGCO GMM/graph-cut core with local
    compatibility shims for NumPy/Pandas/PySAL API drift; output remains
    normalized `svg_result.v1`.
  - Adds the NumPy 2.x `np.in1d -> np.isin` shim before invoking scGCO legacy
    graph-cut code. This fixed the bounded scGCO metric backfill failure while
    leaving the third-party source tree untouched.
- `scripts/build_svg_expansion_evidence.py`
  - Keeps all input `source_results` for traceability but reports the current
    `(method, dataset)` row when a later successful retry supersedes an older
    failed row. This prevents already-fixed scGCO failures from polluting the
    current SVG evidence summary.
- R environment
  - Installed `TOAST` and `MuSiC` so CARD can complete `CARD_deconvolution`.
- `src/spatial_explorer/core5/cell_type_adapters.py`
  - Adds a bounded SpatialAnno marker-derived adapter route and filters zero-expression marker genes plus degenerate non-marker genes before calling SpatialAnno. The R bridge uses sparse `Matrix` adjacency to satisfy SpatialAnno internals.
  - Normalizes adapter `warnings` to a JSON list before writing result contracts.
  - Adds a bounded Scanpy ingest reference label-transfer adapter that writes the
    standard `cell_type_annotation_result.v1` contract and is counted only when
    retained Agent direct-template evidence exists.
  - Adds a bounded Seurat reference label-transfer adapter using
    `FindTransferAnchors`/`TransferData`; the retained Agent direct-template
    evidence is counted as route/output-contract evidence, not Azimuth or full
    Seurat leaderboard evidence.
- Tests were added/updated for these behaviors.

## Claim Boundaries

- The matched GMT used for new Pathway bridge runs is bridge/contract evidence
  only. It is not a Pathway leaderboard or biological discovery claim.
- The new nnSVG/SpatialDE full8 runs are route evidence. They are small bounded
  smokes on 80 cells and 250 genes with SVG max genes set to 20.
- The new SPARK evidence is a single-function Agent direct-template run on 80
  spots and 120 genes with 40 ranked genes. It is not a full8 chained contract.
- The new SOMDE evidence is a single-function Agent direct-template run on 60
  spots and 120 genes with 40 ranked genes. It is route/output-contract
  evidence only, not full SVG leaderboard evidence.
- The new scGCO evidence is a single-function Agent direct-template run on 40
  spots and 40 genes with 20 ranked genes. It is route/output-contract evidence
  only, not full SVG leaderboard evidence.
- The new SpatialDE/SOMDE/scGCO metric backfills are bounded two-dataset,
  80-gene adapter metrics. They are enough for per-tool metric evidence in the
  Agent gap matrix, but still are not a full 14-method or 50-dataset SVG
  leaderboard.
- The new CARD evidence is a single-function Agent direct-template run on 20
  requested spots and 120 genes; CARD QC retained 19 spots and 59 genes. It is
  output-contract evidence only. It is not itself a paper-aligned JSD/RMSE
  rerun; seqFISH+ retained-prediction JSD/RMSE is tracked separately.
- The new SpatialDWLS evidence is a single-function Agent direct-template run
  on 20 spots, 49 cell types, and 85 shared genes after filtering. It is
  output-contract evidence only. The separate retained seqFISH_10000 SpatialDWLS
  prediction row is coordinate-aligned and currently best in the supplemental
  spatialDWLS GT table.
- The new SpatialDecon evidence is a single-function Agent direct-template run
  on 20 spots, 49 cell types, and 105 shared genes in the Agent contract. It
  uses a bounded profile matrix derived from reference h5ad labels plus a
  constant low background, not a GeoMx paper-faithful profile/background
  bundle. It is output-contract evidence only; the retained seqFISH_10000
  SpatialDecon prediction row has supplemental JSD/RMSE separately.
- The new DestVI evidence is a single-function Agent direct-template run on 12
  spots, 49 cell types, and 40 shared genes with one CondSCVI epoch and one
  DestVI epoch. It is output-contract evidence only; the retained seqFISH_10000
  DestVI prediction row has supplemental JSD/RMSE separately.
- The new cell2location evidence is a single-function Agent direct-template run
  on 10 spots, 49 cell types, and 30 shared genes with bounded CPU epochs. It is
  output-contract evidence only; the retained seqFISH_10000 cell2location
  prediction row has supplemental JSD/RMSE separately.
- The new STdeconvolve evidence is a single-function Agent direct-template run
  on 80 spots, 4 reference-free LDA topics, and 12 genes. It is output-contract
  evidence only; `topic_*` columns are not named biological cell types. The
  retained seqFISH_10000 STdeconvolve prediction row is scored only as weaker
  ordinal fallback evidence.
- The new SpiceMix/stereoscope/STRIDE/NMFreg/DSTG/Berglund/SD2 evidence is
  retained prediction CSV contract evidence on seqFISH_10000. These routes
  validate and normalize existing prediction tables; they do not execute the
  original algorithms. They now have supplemental spatialDWLS seqFISH+ JSD/RMSE
  rows where present in the 16 scored prediction CSVs, but that is retained
  prediction rescoring, not new original algorithm execution.
- The new `commot_lr_coexpression` metric evidence is bounded proxy
  pathway-recovery evidence. It uses transparent LR coexpression plus keyword
  pathway rules on IPMN/Table S1 and must not be reported as full COMMOT
  optimal transport or claim-ready Benchmarking-CCI performance.
- Cell Type proxy rows from earlier full8 runs remain proxy-only and are not
  counted. The new RCTD/Tangram/Scanpy/Seurat/scType/Celldex/SpatialAnno Cell Type evidence is
  single-function Agent direct-template evidence, not a full8 chained run.
  scType must stay labeled as marker database scoring, not reference-atlas
  transfer. Celldex must stay labeled as a reference-provider route through
  SingleR, not a standalone annotation algorithm. SpatialAnno must stay labeled
  as marker-derived annotation and low-quality route evidence because the
  retained run collapsed to one predicted label.
- GRN fallback rows are not counted as real GRN Agent tools.
- Deconvolution seqFISH_10000 retained predictions now have real supplemental
  spatialDWLS GT JSD/RMSE scoring in
  `data/derived/deconvolution_trials/seqfish10000_spatialdwls_gt_metrics.v1.json`.
  The exact paper file `Out_cell_ratio_1x.csv` is still absent; keep this
  labeled as supplemental seqFISH+ rescoring. `Out_rect_locations_1x.csv` is
  optional/auxiliary context; the current scorer uses `Out_rect_locations.csv`.
  MERFISH JSD/RMSE remains blocked by missing `simMERFISH_20.RDS`, R-side
  `gtSpotTopics` validation, and matching MERFISH prediction tables.

## Verification

Fresh focused verification at 2026-06-06 04:53 CST:

```text
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_cell_type_adapters.py \
  tests/test_cell_type_agent_bridge.py \
  tests/test_run_agent_function_cell_type_contract.py \
  tests/test_agent_tool_gap_matrix.py \
  tests/test_core8_function_status_matrix.py -q

44 passed, 7 warnings in 49.76s

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_run_agent_function_cell_type_contract.py \
  tests/test_agent_tool_gap_matrix.py \
  tests/test_core8_function_status_matrix.py -q

19 passed in 20.17s

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_deconvolution_agent_bridge.py \
  tests/test_run_deconvolution_contract_trial_script.py \
  tests/test_agent_tool_gap_matrix.py \
  tests/test_core8_function_status_matrix.py -q

50 passed, 8 warnings in 27.87s
```

Matrix consistency check passed for these key rows:

- `spatial_domain_detection/adept`: Agent-connected with bounded route evidence.
- `spatial_domain_detection/bass`: Agent-connected with bounded `bass_domains`
  route/output-contract metric evidence.
- `spatial_variable_genes/nnsvg`: Agent-connected.
- `spatial_variable_genes/spatialde`: Agent-connected.
- `deconvolution/spatialdecon`: Agent-connected with bounded profile-matrix
  caveat.
- `deconvolution/stdeconvolve`: Agent-connected with reference-free topic
  proportion caveat.
- `deconvolution/spicemix`, `stereoscope`, `stride`, `nmfreg`, `dstg`,
  `berglund`, `sd2`: Agent-connected through retained prediction CSV contract
  routes; not original algorithm execution.
- `cell_communication/spacci`: Agent-connected.
- `cell_type_annotation/celldex`: Agent-connected through Celldex+SingleR
  reference-provider route; caveat retained in contract warnings.
- `gene_regulatory_network/coexpression_proxy_fallback`: proxy, not counted.

Historical note: the 08:30 CST verification snapshot predates the SDD 21-tool
scope correction and SDD route-closure pass. It is superseded by the current
snapshot below.

Current post-SCENIC+-and-CellTrek-bounded-route verification snapshot:

```text
timestamp: 2026-06-07 22:00:32 CST
functions=8
tool_rows=94
agent_connected=82
proxy_or_fallback_rows=5
metric_evidence=74
needs_agent_route=0
blocked_or_environment_only=8
```

Latest CellTrek/GRN/matrix verification checks:

```text
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_run_agent_function_sdd_contract.py \
  tests/test_baseline_unified_dispatcher.py \
  tests/test_agent_tool_gap_matrix.py \
  tests/test_cell_type_adapters.py \
  tests/test_cell_type_agent_bridge.py \
  tests/test_run_agent_function_cell_type_contract.py \
  tests/test_grn_adapters.py \
  tests/test_grn_agent_bridge.py \
  tests/test_run_agent_function_grn_contract.py -q

124 passed, 8 warnings

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_qc_agent_bridge.py \
  tests/test_svg_agent_bridge.py \
  tests/test_pathway_agent_bridge.py \
  tests/test_cci_agent_bridge.py \
  tests/test_deconvolution_agent_bridge.py \
  tests/test_cell_type_agent_bridge.py \
  tests/test_grn_agent_bridge.py -q

80 passed, 7 warnings
```

Additional low-risk verification passed after the same matrix rebuild: Core8/Core5
contract tests `28 passed`, metrics/result arbitration tests `52 passed`,
environment/resource probe tests `17 passed`, tool selection/registry/schema
tests `49 passed`, and data I/O/profiler/dataset-registry alignment tests
`85 passed, 5 skipped`. The full test suite also passed:
`1058 passed, 14 skipped, 37 warnings` in 641.25s. A `compileall` pass over
`src/`, `scripts/build_agent_tool_gap_matrix.py`, and
`scripts/run_agent_function_cell_type_contract.py` also passed.

Generated matrix statuses now distinguish bounded route evidence types:

- CellTrek: `agent_connected_coordinate_mapping_evidence`; retained contract
  top-level and nested metrics both use
  `bounded_celltrek_coordinate_mapping_evidence`.
- GRN tools without benchmark metric tables: `agent_connected_route_schema_evidence`;
  retained contracts write bounded `grn_result.v1` route/schema evidence and do
  not claim motif/prior-network leaderboard metrics.
- Artifact row-count sanity passed: CellTrek predictions and mapped-coordinate
  CSVs each contain 236 data rows matching the retained contract, and SCENIC+
  `grn_edges.v1.csv` contains 632 data rows matching `n_edges=632`.

Latest SCENIC+/GRN focused checks:

```text
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_grn_adapters.py \
  tests/test_grn_agent_bridge.py \
  tests/test_run_agent_function_grn_contract.py -q

27 passed

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_agent_tool_gap_matrix.py -q

39 passed
```

Additional focused checks completed after the 08:25 documentation refresh:

```text
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_run_agent_function_cell_type_contract.py \
  tests/test_agent_tool_gap_matrix.py \
  tests/test_core8_function_status_matrix.py \
  tests/test_cell_type_agent_bridge.py \
  tests/test_cell_type_adapters.py -q

55 passed, 7 warnings

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_commot_lr_coexpression_metric_evidence.py \
  tests/test_cci_metrics.py \
  tests/test_cci_agent_bridge.py \
  tests/test_run_agent_function_cci_contract.py \
  tests/test_deconvolution_metrics.py \
  tests/test_build_deconvolution_adapter_evidence.py \
  tests/test_deconvolution_paper_metrics.py \
  tests/test_deconvolution_gt_audit.py \
  tests/test_deconvolution_gt_validator.py -q

75 passed, 6 warnings

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_svg_agent_bridge.py \
  tests/test_deconvolution_agent_bridge.py \
  tests/test_grn_agent_bridge.py \
  tests/test_pathway_agent_bridge.py \
  tests/test_qc_agent_bridge.py \
  tests/test_run_core8_combined_bridge_smoke_script.py -q

36 passed, 8 warnings

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_core8_result_contract.py \
  tests/test_core8_result_arbitration.py \
  tests/test_core8_evidence_summary.py \
  tests/test_result_arbitration.py \
  tests/test_run_deconvolution_contract_trial_script.py -q

34 passed, 1 warning

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_tool_selection_contract.py \
  tests/test_tool_selection_contract_real_reports.py \
  tests/test_tool_hard_filter_strategy.py \
  tests/test_core_function_tool_selection_report.py \
  tests/test_profile_to_tool_selection_dry_run.py \
  tests/test_tool_selection_report_dry_run.py -q

19 passed

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_svg_metrics.py \
  tests/test_svg_expansion_evidence.py \
  tests/test_svg_full50_resource_coverage.py \
  tests/test_svg_selection_evidence.py \
  tests/test_svg_stereo_seq_control_evidence.py \
  tests/test_svg_platform_policy.py -q

16 passed

/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_cell_type_metrics.py \
  tests/test_cell_type_adapter_evidence.py \
  tests/test_cell_type_annotation_trial_manifest.py \
  tests/test_cell_type_annotation_batch_trial.py -q

10 passed
```

Artifact integrity checks:

- No background pytest/gdown/Agent experiment process was left running at the
  final 08:30 CST snapshot.
- All passed retained single-function Agent contracts with `result_json` or
  `result_csv` point to existing files.
- One old failed SpatialDecon contract remains at
  `outputs/overnight_agent_tool_integration_20260605/agent_function_deconv_spatialdecon_bc_tiny_20260606/agent_function_result_contract.v1.json`;
  the matrix does not count it and uses the successful `_fullgenes` contract
  instead.

## Remaining Priority Work

1. SDD: generic runner coverage is closed for the current stage, but keep the
   strict real-native count at 19 connected tools. BayesTME remains blocked as
   non-native SDD; do not count a deconvolution argmax proxy as SDD. Nicheformer
   now has a real Agent route through `nicheformer_env`, and local
   source/vocabulary are ready, but native execution is blocked by the missing
   pretrained checkpoint `nicheformer.ckpt`; the current MVC bounded h5ad also
   has 0/1020 overlap with the Nicheformer Ensembl model-mean vocabulary, so a
   future pass needs Ensembl-aligned input or a reliable gene-symbol-to-Ensembl
   mapping step. The old
   `Nicheformer-fallback(PCA+KMeans,k=7)` artifact is proxy-only and must not
   count as native Nicheformer evidence.
2. Cell Type: RCTD/Tangram/Scanpy/Seurat/scType/Celldex/SpatialAnno now count through retained
   single-function Agent direct-template contracts, and CellTrek now counts
   through a separate retained bounded scRNA-to-ST coordinate-mapping contract.
   The remaining Cell Type blocker is Azimuth, which lacks a local reference
   bundle required by true `RunAzimuth`.
3. Deconvolution: 16/19 rows now count through retained Agent evidence. The
   retained seqFISH_10000 predictions now have a supplemental spatialDWLS GT
   JSD/RMSE table; the remaining non-counted Deconvolution rows are generic
   Giotto/scvi framework/support rows plus the no-reference proxy. Exact
   `Out_cell_ratio_1x.csv` recovery and MERFISH scoring remain unresolved.
4. SVG: SPARK, SOMDE, and scGCO now count through retained single-function
   Agent evidence. Squidpy and SpatialExperiment remain support/resource rows,
   not standalone SVG tools.
5. CCI: `commot_lr_coexpression` now has bounded proxy metric evidence and
   CellNEST has retained bounded Agent route/schema evidence. Next CCI work
   should focus on paper-aligned SpaCCI/CellPhoneDB claim-ready quality or
   clearly bounded CellNEST follow-up tables, not route-count inflation.
6. GRN: all 8 real source tools now have executable retained Agent routes:
   Arboreto, pySCENIC GRNBoost2 stage, GENIE3, CellOracle, SCING, Dictys,
   SCRIPro, and SCENIC+. Dictys counts only for the bounded
   network-reconstruct stage, SCRIPro only for the bounded RNA/LISA reference
   stage, and SCENIC+ only for bounded TF-target/eRegulon evidence. Full
   chromatin-aware Dictys, full SCRIPro metacell ISD/chromatin/multiome, and
   full SCENIC+ enhancer-to-gene/cistrome/DEM/perturbation workflows remain
   future quality work. Coexpression fallback remains proxy-only and must not be
   counted as a real GRN tool.
