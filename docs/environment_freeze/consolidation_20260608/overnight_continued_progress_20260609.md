# Overnight Continued Progress 20260609

Generated: 2026-06-09 02:53 CST

## Fresh Tool Smoke
- Fresh all-tool connectivity smoke: `136 PASS / 0 FAIL / 4 SKIP` across `140` tools.
- SKIP tools: `api_cellxgene_census` (geo-blocked from CN (re-test on unblocked network)), `api_reactome` (geo-blocked from CN (re-test on unblocked network)), `api_tabula` (geo-blocked from CN (re-test on unblocked network)), `api_tcia` (geo-blocked from CN (re-test on unblocked network))
- Evidence: `docs/environment_freeze/consolidation_20260608/fresh_overnight_checks_20260609/full_tool_smoke_fresh_021053.json`
- Fresh recheck after CLI cleanup: `136 PASS / 0 FAIL / 4 SKIP`, evidence `docs/environment_freeze/consolidation_20260608/fresh_overnight_checks_20260609/full_tool_smoke_fresh_after_cli_fix_025002.json`.
- Added explicit `--no-geoblock-skip` smoke CLI flag. Default smoke remains conservative SKIP for known network-sensitive APIs; forced mode probes them.
- Forced API4 recheck after CLI cleanup: `3 PASS / 1 FAIL / 0 SKIP`, evidence `docs/environment_freeze/consolidation_20260608/api4_forced_after_cli_fix_20260609.json`.
  - PASS in forced mode: `api_cellxgene_census`, `api_reactome`, `api_tabula`.
  - FAIL in forced mode: `api_tcia`, SSL handshake timeout after retries and curl fallback.
- TCIA smoke now prefers explicit `ping_url` over a generic URL embedded in comments/templates. Forced TCIA recheck still fails at `https://services.cancerimagingarchive.net/services/v4/TCIA/query/getCollectionValues`, so the remaining issue is classified as current network/upstream TLS reachability, not a local install failure.

## SCENIC+ GRN
- Fresh Agent SCENIC+ status: `passed`.
- Edges/modules: `632` edges, `8` TFs, `80` genes, `8` bounded eRegulons; result JSON `outputs/overnight_20260609_continued/grn_scenicplus_fresh_claim_boundary_022749/csv/grn_adapter_bridge/scenicplus/grn_result.v1.json`.
- Resource audit: rankings=True, scores=True, motif=True, cbust=True, multiome=True, tf_to_gene_stage=executed, eregulon_stage=executed.
- Claim boundary: bounded SCENIC+ package-backed TF-target/eRegulon route, not full paper enhancer/cistrome/motif benchmark. Retained result has `claim_level_egrn_ready=false`, `retained_output_kind=bounded_scenicplus_tf_to_gene_proxy`, and missing stages `enhancer_to_gene`, `cistrome_motif_enrichment`, `dem`, `motif_pruned_eregulon`.

## Fresh GRN Full8
- New same-batch fresh GRN run completed at `outputs/grn_fresh_full8_20260609` with 8 tools: `arboreto_grnboost2`, `genie3`, `pyscenic_grnboost2`, `celloracle`, `scing`, `dictys`, `scripro`, `scenicplus`.
- Batch runner: `scripts/run_grn_full8_agent_batch.py`.
- Input policy: bounded real local data/resources; no old 200GB environment reuse; GRN runtime resources remain external sidecar resources, not environment payload.
- Status: `8/8 passed`; artifact check `8/8 artifact_status=passed`.
- Evidence: `outputs/grn_fresh_full8_20260609/batch_summary.v1.json`.
- Edge counts: Arboreto `474`, GENIE3 `474`, pySCENIC-GRNBoost2 `474`, CellOracle `500`, SCING `240`, Dictys `152`, SCRIPro `160`, SCENIC+ `500`.
- Claim boundary: all GRN rows are `interpretation_contract` / route-schema evidence. Dictys is bounded network-reconstruct only; SCRIPro is bounded RNA/LISA reference-stage only; SCENIC+ is bounded TF-to-gene/eRegulon proxy only.

## Fresh Real-Data Agent Full70
- Batch root: `outputs/overnight_20260609_fresh_full70`
- Progress: `70/70` completed; status counts `{'passed': 70}`.
- Function counts:
  - `cell_communication`: `{'passed': 7}`
  - `cell_type_annotation`: `{'passed': 12}`
  - `deconvolution`: `{'passed': 12}`
  - `pathway_enrichment`: `{'passed': 6}`
  - `quality_control`: `{'passed': 6}`
  - `spatial_domain_detection`: `{'passed': 19}`
  - `spatial_variable_genes`: `{'passed': 8}`
- Non-pass rows so far: `0`.
- Artifact check: `70/70` rows have `artifact_status=passed` in `batch_summary.v1.json`.
- Continued summary export: `outputs/tonight_metric_queue_20260609_continued/core7_fresh_full70_summary.continued.json`.
  - `70` total rows: `64` Agent contract rows passed plus `6` pathway contract rows completed.
  - This split is evidence-type accounting, not 6 failures.

## Agent Tool Gap Matrix
- Regenerated: `docs/agent_tool_gap_matrix_20260606.v1.json`, `docs/AGENT_TOOL_GAP_MATRIX_20260606.md`, `docs/agent_tool_gap_matrix_20260606.csv`.
- Scope: `94` curated core function/tool rows.
- Current matrix summary: `82` Agent-connected, `1` Agent-route-blocked, `5` proxy/fallback rows tracked but not counted, `74` rows with metric evidence, `0` rows needing a new Agent route, `8` blocked/environment-only support or non-standalone rows.
- Important interpretation: the fresh overnight reruns prove `70` non-GRN real-data rows plus `8` GRN bounded rows passed in new output roots; the matrix additionally includes support/resource/proxy rows that are intentionally not counted as executable standalone tools.
- Non-normal rows audit:
  - true external-resource blockers: `nicheformer` needs a native checkpoint; `azimuth` needs a local Azimuth reference bundle.
  - true executable but no normal benchmark metric: `celltrek` coordinate mapping evidence and GRN routes `arboreto`, `celloracle`, `dictys`, `pyscenic`, `scenicplus`, `scing`, `scripro`.
  - support/framework/resource rows, not standalone tools: `bayestme` as SDD, `spatialexperiment`, `squidpy`, generic `giotto`, generic `scvi`, `msigdbr`.
  - proxy/fallback rows not counted as tools: `celltype_proxy_marker_summary`, `no_reference_fallback`, `spatial_contact_proxy_fallback`, `coexpression_proxy_fallback`.

## Fresh Metric Queue
- CCI target comparison:`outputs/tonight_metric_queue_20260609_fresh/cci_target_comparison.fresh.json`. status=claim_ready_below_paper_targets, summary={'dataset_scope': 'DLPFC_S36B', 'claim_ready_tool_count': 2, 'tools_beating_dataset_target_count': 0, 'tools_below_dataset_target_count': 2, 'best_tool_by_avg_f1': 'SpaCCI', 'best_avg_f1': 0.4}
- CellPhoneDB 151508 pathway F1:`outputs/tonight_metric_queue_20260609_fresh/cci_cellphonedb_151508_pathway_f1.fresh.json`. F1=0.35294117647058826, precision=1.0, recall=0.21428571428571427
- SpaCCI 151507 pathway F1:`outputs/tonight_metric_queue_20260609_fresh/cci_spacci_151507_pathway_f1.fresh.json`. F1=0.4, precision=1.0, recall=0.25
- SpaCCI 151508 pathway F1:`outputs/tonight_metric_queue_20260609_fresh/cci_spacci_151508_pathway_f1.fresh.json`. F1=0.4, precision=1.0, recall=0.25
- COMMOT LR-coexpression bounded proxy metric:`outputs/tonight_metric_queue_20260609_fresh/commot_lr_coexpression_metric.fresh.json`. F1=0.7586206896551725, precision=1.0, recall=0.6111111111111112; bounded proxy, not CCI leaderboard claim.
- CellNEST bounded route/schema metric:`outputs/tonight_metric_queue_20260609_fresh/cellnest_bounded_metric.fresh.json`. Route/schema evidence only; not benchmark/leaderboard claim-ready.
- STAGATE bounded retained-output metric:`outputs/tonight_metric_queue_20260609_fresh/stagate_sdd_metric.fresh.json`. ARI=0.0338, NMI=0.071, PAS=0.35; bounded retained-output evidence, not a paper-aligned STAGATE leaderboard run.
- seqFISH+ deconvolution JSD/RMSE:`outputs/tonight_metric_queue_20260609_fresh/seqfish10000_spatialdwls_gt_metrics.rerun.json`. scored=16, coordinate=9, fallback=7
- deconvolution exact GT validator:`outputs/tonight_metric_queue_20260609_fresh/deconvolution_gt_candidate_validation.fresh.json`. status=blocked_missing_truth_csv

## Continued Metric Queue
- CCI target comparison: `outputs/tonight_metric_queue_20260609_continued/cci_target_comparison.continued.json`.
  - status: `claim_ready_below_paper_targets`.
  - claim-ready tools: `2`; tools beating dataset-level target: `0`.
  - best average F1: `SpaCCI` at `0.4`, below target `0.492`.
- CellPhoneDB 151508 pathway F1: `outputs/tonight_metric_queue_20260609_continued/cci_cellphonedb_151508_pathway_f1.continued.json`.
  - F1 `0.352941`, precision `1.0`, recall `0.214286`, benchmark claim-ready.
- SpaCCI 151508 pathway F1: `outputs/tonight_metric_queue_20260609_continued/cci_spacci_151508_pathway_f1.continued.json`.
  - F1 `0.4`, precision `1.0`, recall `0.25`, benchmark claim-ready.
- COMMOT LR-coexpression bounded proxy: `outputs/tonight_metric_queue_20260609_continued/commot_lr_coexpression_metric.continued.json`.
  - F1 `0.758621`, precision `1.0`, recall `0.611111`; not benchmark claim-ready.
- CellNEST bounded metric: `outputs/tonight_metric_queue_20260609_continued/cellnest_bounded_metric.continued.json`.
  - route/schema metric table only; not benchmark or leaderboard claim-ready.
- STAGATE bounded retained-output metric: `outputs/tonight_metric_queue_20260609_continued/stagate_sdd_metric.continued.json`.
  - ARI `0.0338`, NMI `0.071`, PAS `0.35`; bounded retained-output evidence only.
- SDD Full70 metric summary: `outputs/tonight_metric_queue_20260609_continued/sdd_full70_metric_summary.continued.json`.
  - `19/19` SDD Agent rows passed and had ARI/NMI/PAS metrics.
  - best ARI: `banksy` `0.6831`; best NMI: `ccst` `0.8272`; best PAS: `banksy` `0.0`.
  - Evidence is bounded real-data Agent output, not a full paper-aligned SDD leaderboard.
- Cell Type Full70 metric summary: `outputs/tonight_metric_queue_20260609_continued/cell_type_full70_metric_summary.continued.json`.
  - `11/11` cell-type Agent rows with truth-label Accuracy/Macro-F1/Weighted-F1 metrics passed.
  - best Accuracy: `rctd` `0.8`; best Macro F1: `seurat` `0.56656`; best Weighted F1: `rctd` `0.771067`.
  - CellTrek remains coordinate-mapping evidence and is intentionally not mixed into this spot-label metric table.
- QC Full70 metric summary: `outputs/tonight_metric_queue_20260609_continued/qc_full70_metric_summary.continued.json`.
  - `6/6` QC Agent rows passed and had retained metric summaries.
  - doublet metric tools: `scdblfinder`, `scrublet`; `soupx` contamination fraction `0.05`; `cellbender` fraction counts removed `0.604756`.
- Pathway GSEApy GO BP biological recovery: `outputs/tonight_metric_queue_20260609_continued/pathway_gseapy_go_bp_recovery.continued.json`.
  - recovered `2/3` expected themes in top 20: myelination and synaptic/neuron signaling recovered; oxidative phosphorylation not recovered.
- Deconvolution seqFISH+ spatialDWLS GT scorer: `outputs/tonight_metric_queue_20260609_continued/seqfish10000_spatialdwls_gt_metrics.continued.json`.
  - scored `16/16`, coordinate-aligned `9`, ordinal fallback `7`, failed `0`.
  - best JSD/RMSE: SpatialDWLS, JSD median `0.063692`, total RMSE `0.111658`.
- Deconvolution exact GT validator: `outputs/tonight_metric_queue_20260609_continued/deconvolution_gt_candidate_validation.continued.json`.
  - status: `blocked_missing_truth_csv`; exact paper-style spot composition truth is still absent.

## Next Metric Candidates Completed
- GRN full8 mouse TF-target proxy overlap: `outputs/next_metric_candidates_20260609/grn_full8_mouse_tf_target_proxy/grn_full8_mouse_tf_target_proxy.json`.
  - `8` GRN tools scored against CellNEST `mouse_tf_target.csv`; total reference hits `3`.
  - Hits are very sparse: CellOracle `1/488`, SCRIPro `2/160`, others `0`.
  - This is weak bounded proxy evidence only, not a GRN benchmark or eGRN metric.
- Pathway fresh Full70 recovery for non-GSEApy adapters:
  - `outputs/next_metric_candidates_20260609/pathway_fgsea_recovery.json`: recovered `0/3`.
  - `outputs/next_metric_candidates_20260609/pathway_clusterprofiler_recovery.json`: recovered `0/3`.
  - `outputs/next_metric_candidates_20260609/pathway_decoupler_recovery.json`: recovered `0/3`.
  - These are bounded known-theme recovery checks, not direct pathway leaderboards.
- Deconvolution Full70 normalization/sparsity sanity: `outputs/next_metric_candidates_20260609/deconvolution_full70_sanity/deconvolution_full70_sanity.json`.
  - `12` deconvolution outputs checked for shape, row-sum behavior, and sparsity.
  - This validates output sanity only; JSD/RMSE remains blocked without verified spot-level composition ground truth.
- QC doublet agreement: `outputs/next_metric_candidates_20260609/qc_doublet_agreement/qc_doublet_agreement.json`.
  - joined cells `240`; Scrublet doublet rate `0.166667`; scDblFinder doublet rate `0.054167`; call agreement `0.820833`; score Spearman `0.268964`.
  - This is bounded agreement evidence, not doublet ground-truth AUROC/AUPRC.
- Cell type prediction consensus attempt: `outputs/next_metric_candidates_20260609/cell_type_full70_consensus/`.
  - `12` prediction CSVs were found, but common cell-id intersection was `0`; simple pairwise consensus is not valid until prediction IDs are harmonized.

## Remaining
- GRN full8 is complete and passed; no non-pass GRN rows remain in `outputs/grn_fresh_full8_20260609/batch_summary.v1.json`.
- Keep default API SKIPs classified as network/geoblock-sensitive. In forced mode, `api_cellxgene_census`, `api_reactome`, and `api_tabula` now pass from this network; `api_tcia` remains a forced-network failure due to TLS handshake timeout.
- For deconvolution paper-exact metrics, user/resource still needed: exact `Out_cell_ratio_1x.csv` and MERFISH `simMERFISH_20.RDS`/matching predictions.
- For benchmark-level GRN metrics, still need prior-network/motif truth; SCENIC+ now has bounded real route evidence, not leaderboard truth evidence.
