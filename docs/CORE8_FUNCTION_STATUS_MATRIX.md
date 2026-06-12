# Core8 Function Status Matrix

This matrix separates full-pipeline smoke evidence from function-specific benchmark evidence.

## Summary

- functions: `8`
- minimal bridge smoke passed: `8`
- functions with bounded or narrow claim-ready function-specific evidence, not full leaderboard readiness: `5`
- note: Core8 has complete bounded bridge smoke evidence, including WT3/WT4 scANVI bridges with native COMMOT CCI selected 8/8 and six same-dataset derived-expression LR-coexpression CCI bridges selected 8/8. Full performance claims remain function-specific and are not represented by one global metric.

## Reporting Guardrails

- evidence labels: `benchmark, bounded_benchmark, bridge_smoke, proxy, blocked`
- core8 evidence summary consumed by reports: `True`
- retained Core8 arbitration label counts: `{"blocked": 12, "bridge_smoke": 347, "proxy": 1}`

## Environment Isolation

- `sdd_legacy_environment`: separate_large_proven_environment; compression `compress_later_only_after_separate_audit`
- `core8_bridge_env`: current_minimal_bridge_smoke_environment; compression `do_not_compress_until_core8_docs_and_smokes_are_stable`
- `benchmark_function_envs`: future_per_function_isolated_benchmark_environments; compression `package_after_per_function_metrics_are_validated`

## Function Matrix

This Core8 matrix is not the source of truth for current Agent/tool route coverage. Use `docs/AGENT_TOOL_GAP_MATRIX_20260606.md` for current per-tool Agent-connected counts.

| function | bridge smoke | evidence label | contracted tool | benchmark status | primary metrics | best current tool | blocker/next gap |
|---|---|---|---|---|---|---|---|
| quality_control | passed | `bridge_smoke` | `scrublet` | bounded_downstream_stability_available | doublet_rate, downstream_ARI_shift, downstream_NMI_shift | `scrublet` | no doublet ground truth is available; downstream stability is a bounded proxy metric |
| spatial_domain_detection | passed | `bridge_smoke` | `graphst_domains/banksy_domains/stagate_domains/adept/bass` | representative_benchmark_available | ARI, NMI, PAS | `graphst/banksy_by_dataset` | keep SDD environment isolated before later compression; STAGATE now has bounded retained-output ARI/NMI/PAS evidence, but it is not a paper-aligned STAGATE leaderboard run |
| spatial_variable_genes | passed | `bridge_smoke` | `moran_i` | bounded_full50_benchmark_available | auPRC, Kendall | `sparkx` | SPARK-X and MoranI completed full50 bounded runs; Spanve full50 also completed; nnSVG full49 also completed; SpatialDE has bounded partial adapter metrics and a high-CPU limitation signal; use the platform-aware policy artifact: default broad/auPRC route is SPARK-X, stereo-seq Kendall route is MoranI; keep claim as bounded 100/300-gene evidence, not a full 14-method leaderboard |
| cell_type_annotation | passed | `bridge_smoke` | `celltypist/scanpy/scanvi/seurat/sctype/celldex/spatialanno_by_route` | bounded_benchmark_available | Accuracy, Macro F1, Weighted F1 | `singler/scanvi_by_metric` | recommended_v1 covers 15 labeled Cell Type trials x 6 connected tools, and retained Scanpy/Seurat/scType/Celldex/SpatialAnno single-function Agent direct-template evidence is available; scType is marker-database scoring rather than reference-atlas transfer, so its retina DV1 0.0 metrics are route/output-contract evidence only; Celldex is a reference provider used through SingleR, not a standalone annotation algorithm, and its MouseRNAseqData broad-label retina DV1 metrics are route/output-contract evidence only; SpatialAnno is marker-derived annotation and its retina DV1 output collapsed to one label with low Macro-F1, so it is route/output-contract evidence only; SingleR is the bounded mean-accuracy leader and scANVI is the bounded mean Macro-F1 leader; keep this separate from full paper leaderboard claims |
| deconvolution | passed | `bridge_smoke` | `tangram/rctd/spotlight/card/spatialdwls/spatialdecon/destvi/cell2location/stdeconvolve/spicemix/stereoscope/stride/nmfreg/dstg/berglund/sd2` | bounded_seqfish_metric_available_merfish_blocked | JSD, RMSE, Pearson | `tangram/rctd/spotlight/card/spatialdwls/spatialdecon/destvi/cell2location/stdeconvolve/spicemix/stereoscope/stride/nmfreg/dstg/berglund/sd2_by_route_contract` | Tangram, RCTD, SPOTlight, CARD, SpatialDWLS, SpatialDecon, DestVI, cell2location, and STdeconvolve adapter/Agent contracts are available, and paper baseline metrics are available; SpiceMix, stereoscope, STRIDE, NMFreg, DSTG, Berglund, and SD2 now have retained prediction CSV Agent contract routes; each route validates and normalizes an existing prediction table and does not execute the original algorithm; SpatialDecon uses a bounded profile matrix derived from the reference h5ad labels plus a constant low background rather than a GeoMx paper-faithful profile/background bundle; STdeconvolve is reference-free topic proportion evidence rather than named cell-type composition; supplemental spatialDWLS seqFISH+ spot-level GT now supports a real JSD/RMSE table for 16 retained seqFISH_10000 prediction CSVs, including 9 coordinate-aligned tools and 7 ordinal-location-order fallback tools; MERFISH remains blocked by missing simMERFISH_20.RDS/gtSpotTopics and matching MERFISH prediction tables; the exact paper file Out_cell_ratio_1x.csv is still absent |
| pathway_enrichment | passed | `bridge_smoke` | `gseapy_prerank_plus_ora` | bounded_biological_recovery_available_not_leaderboard | known_pathway_recovery, top_pathway_overlap | `gseapy_prerank_plus_ora_go_bp` | GO BP prerank recovers known DLPFC myelination and synaptic/neuron themes, and decoupler ORA/activity, AUCell, and GSVA/ssGSEA now have bounded adapter and Core8 bridge evidence, but target definitions remain not_direct_dataset_leaderboard |
| cell_communication | passed | `bridge_smoke` | `commot_native_spatial_communication/commot_import_plus_lr_coexpression_smoke/cellphonedb_statistical/cellchat_spatial_probability/spatialdm_global_zscore/spacci/cellnest` | paper_aligned_benchmark_claim_available_plus_bounded_proxy_metric | Pathway_F1, Precision, Recall | `spacci` | current CCI claim audit has paper-aligned claim-ready artifacts; only truth tables/tools explicitly listed in the audit should be reported as benchmark evidence |
| gene_regulatory_network | passed | `bridge_smoke` | `coexpression_proxy_fallback` | interpretation_contract_only | edge_recovery, AUPRC, motif_support | `arboreto_grnboost2/genie3/pyscenic_grnboost2/celloracle/scing/dictys/scripro_interpretation_contracts` | current Arboreto/GENIE3/pySCENIC/CellOracle/SCING/Dictys/SCRIPro GRN-only outputs are interpretation contracts, not validated GRN leaderboard evidence; Dictys is bounded network-reconstruct evidence only, and SCRIPro is bounded RNA/LISA reference-stage evidence only |
