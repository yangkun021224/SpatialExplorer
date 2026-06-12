# Agent Tool Gap Matrix

Generated from retained environment probes, Agent/Core8 contracts, and metric artifacts.

## Summary

- functions: `8`
- tool rows: `94`
- Agent-connected tools: `82`
- Agent-routed blocked tools: `1`
- proxy/fallback rows detected: `5`
- tools with metric evidence: `74`
- tools needing Agent route: `0`
- blocked/environment-only rows: `8`

## Function Summary

| function | tools | Agent-connected | Agent-blocked | metric evidence | needs route | blocked/env-only |
|---|---:|---:|---:|---:|---:|---:|
| quality_control | 6 | 6 | 0 | 6 | 0 | 0 |
| spatial_domain_detection | 21 | 19 | 1 | 19 | 0 | 2 |
| spatial_variable_genes | 10 | 8 | 0 | 8 | 0 | 2 |
| cell_type_annotation | 14 | 12 | 0 | 11 | 0 | 1 |
| deconvolution | 19 | 16 | 0 | 16 | 0 | 2 |
| pathway_enrichment | 7 | 6 | 0 | 6 | 0 | 1 |
| cell_communication | 8 | 7 | 0 | 7 | 0 | 0 |
| gene_regulatory_network | 9 | 8 | 0 | 1 | 0 | 0 |

## Tool Rows

| function | tool | Agent | metric | status | reason |
|---|---|---:|---:|---|---|
| quality_control | `cellbender` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| quality_control | `dropletutils` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| quality_control | `scdblfinder` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| quality_control | `scrublet` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| quality_control | `singlecelltk` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| quality_control | `soupx` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `adept` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `banksy` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `bass` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `bayesspace` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `bayestme` | no | no | `blocked_or_environment_only` | BayesTME is installed, but the local BayesTME 1.0.0 API exposes reference-free deconvolution and spatial transcriptional program workflows, not a native spatial-domain clustering output. A forced cell-type-probability argmax route would be a proxy and must not be counted as canonical SDD Agent evidence. |
| spatial_domain_detection | `ccst` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `const` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `deepst` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `graphst` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `mender` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `nicheformer` | no | no | `agent_route_blocked_by_runtime_requirements` | Nicheformer has a real Agent route through `nicheformer_env`, and the local source/vocabulary are present, but native execution is blocked until the published pretrained checkpoint is supplied at `baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt` or via `SE_NICHEFORMER_CHECKPOINT`. The old retained `Nicheformer-fallback(PCA+KMeans,k=7)` artifact is proxy-only and must not count as native Nicheformer evidence. |
| spatial_domain_detection | `novae` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `precast` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `sedr` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `spaceflow` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `spacel` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `spagcn` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `spatialmgcn` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `spatialpca` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `stagate` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_domain_detection | `stlearn` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `moran_i` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `nnsvg` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `scgco` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `somde` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `spanve` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `spark` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `sparkx` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `spatialde` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| spatial_variable_genes | `spatialexperiment` | no | no | `blocked_or_environment_only` | SpatialExperiment is an R data container/resource for SVG workflows, not a standalone retained SVG Agent route. |
| spatial_variable_genes | `squidpy` | no | no | `blocked_or_environment_only` | Squidpy is a spatial graph/autocorrelation support package here; the retained standalone SVG route is tracked as moran_i, not a separate squidpy row. |
| cell_type_annotation | `azimuth` | no | no | `blocked_or_environment_only` | Azimuth R package is importable, but no local Azimuth reference bundle with ref.Rds/idx.annoy or AzimuthData is available for a true RunAzimuth route; ordinary Seurat reference transfer is already tracked as `seurat` and must not be counted again as Azimuth. |
| cell_type_annotation | `celldex` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `celltrek` | yes | no | `agent_connected_coordinate_mapping_evidence` | Retained CellTrek Agent route maps scRNA-seq cells to ST coordinates; this is bounded coordinate-mapping evidence, not ST spot label-transfer Accuracy/Macro F1 evidence. |
| cell_type_annotation | `celltype_proxy_marker_summary` | no | no | `proxy_or_fallback_not_counted` | Retained contract contains a proxy/fallback route; this is tracked but not counted as a real Agent tool. |
| cell_type_annotation | `celltypist` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `rctd` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `scanpy` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `scanvi` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `sctype` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `seurat` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `singler` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `spatialanno` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `stamapper` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_type_annotation | `tangram` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `berglund` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `card` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `cell2location` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `destvi` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `dstg` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `giotto` | no | no | `blocked_or_environment_only` | Giotto is a broad spatial framework/support row here; the Giotto DWLS deconvolution capability is counted under `spatialdwls` only when retained SpatialDWLS Agent contracts exist. Do not count generic `giotto` as a separate deconvolution route; seqFISH+ JSD/RMSE metric evidence is attributed to the scored method rows, not this framework row. |
| deconvolution | `nmfreg` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `no_reference_fallback` | no | no | `proxy_or_fallback_not_counted` | Retained contract contains a proxy/fallback route; this is tracked but not counted as a real Agent tool. |
| deconvolution | `rctd` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `scvi` | no | no | `blocked_or_environment_only` | scvi-tools is a broad framework/support row here; the scvi-tools deconvolution capability is counted under `destvi` only when retained DestVI Agent contracts exist. Do not count generic `scvi` as a separate deconvolution route; seqFISH+ JSD/RMSE metric evidence is attributed to the scored method rows, not this framework row. |
| deconvolution | `sd2` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `spatialdecon` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `spatialdwls` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `spicemix` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `spotlight` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `stdeconvolve` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `stereoscope` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `stride` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| deconvolution | `tangram` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| pathway_enrichment | `aucell` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| pathway_enrichment | `clusterprofiler` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| pathway_enrichment | `decoupler` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| pathway_enrichment | `fgsea` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| pathway_enrichment | `gseapy` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| pathway_enrichment | `gsva` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| pathway_enrichment | `msigdbr` | no | no | `blocked_or_environment_only` | msigdbr is a gene-set resource package, not a standalone retained Pathway Agent route. |
| cell_communication | `cellchat` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_communication | `cellnest` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_communication | `cellphonedb` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_communication | `commot` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_communication | `commot_lr_coexpression` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_communication | `spacci` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| cell_communication | `spatial_contact_proxy_fallback` | no | no | `proxy_or_fallback_not_counted` | Retained contract contains a proxy/fallback route; this is tracked but not counted as a real Agent tool. |
| cell_communication | `spatialdm` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| gene_regulatory_network | `arboreto` | yes | no | `agent_connected_route_schema_evidence` | Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed. |
| gene_regulatory_network | `celloracle` | yes | no | `agent_connected_route_schema_evidence` | Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed. |
| gene_regulatory_network | `coexpression_proxy_fallback` | no | no | `proxy_or_fallback_not_counted` | Retained contract contains a proxy/fallback route; this is tracked but not counted as a real Agent tool. |
| gene_regulatory_network | `dictys` | yes | no | `agent_connected_route_schema_evidence` | Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed. |
| gene_regulatory_network | `genie3` | yes | yes | `agent_connected_with_metric_evidence` | Agent route and bounded metric/contract evidence are present; this is not a paper-aligned leaderboard claim unless explicitly marked claim-ready. |
| gene_regulatory_network | `pyscenic` | yes | no | `agent_connected_route_schema_evidence` | Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed. |
| gene_regulatory_network | `scenicplus` | yes | no | `agent_connected_route_schema_evidence` | Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed. |
| gene_regulatory_network | `scing` | yes | no | `agent_connected_route_schema_evidence` | Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed. |
| gene_regulatory_network | `scripro` | yes | no | `agent_connected_route_schema_evidence` | Retained GRN Agent route writes bounded grn_result.v1 route/schema evidence; no motif/prior-network leaderboard metric is claimed. |
