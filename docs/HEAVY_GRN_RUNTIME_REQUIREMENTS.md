# Heavy GRN Runtime Requirements

Generated: 2026-06-07T19:36:23

This is a runtime-readiness probe for SCRIPro, Dictys, and SCENIC+.
It is not a benchmark audit and it does not download large resources.

## Policy

- These tools must be run in isolated Docker/conda environments.
- Missing resources listed here are required to execute the tools themselves, not just to run benchmark tests.
- The Agent must not silently replace these tools with coexpression, GRNBoost, or import smoke under the original tool name.

## Summary

| tool | status | import/env | runtime resources/input ready | default Agent policy |
|---|---|---:|---:|---|
| `scripro` | `ready_bounded_rna_lisa_reference_stage` | True | True | `auto_select_for_bounded_rna_lisa_reference_stage_only` |
| `dictys` | `ready_bounded_network_reconstruct` | True | True | `auto_select_for_bounded_network_reconstruct_only` |
| `scenicplus` | `ready` | True | True | `auto_select_for_bounded_tf_to_gene_eregulon_stage_only` |

## Required Manual Downloads

### scripro

- `hg38_scripro.h5`
  - URL/source: https://zenodo.org/api/records/11343637/files/hg38_scripro.h5/content
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/runtime_resources/SCRIPro_references/hg38_scripro.h5`
  - size: about 11.28 GB; required for human runs
- `TF_target_RP.h5`
  - URL/source: https://zenodo.org/api/records/11343637/files/TF_target_RP.h5/content
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/runtime_resources/SCRIPro_references/TF_target_RP.h5`
  - size: about 67 MB; required by SCRIPro reference installation
- `mm10_scripro.h5`
  - URL/source: https://zenodo.org/api/records/11343637/files/mm10_scripro.h5/content
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/runtime_resources/SCRIPro_references/mm10_scripro.h5`
  - size: about 7.07 GB; required for mouse runs

### dictys

- `dictys_inference_test_tarball`
  - URL/source: https://zenodo.org/api/records/7226859/files/inference-test.tar.xz/content
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/test_inputs/dictys_inputs/inference-test.tar.xz`
  - size: about 1.1 GB; official Dictys tutorial inference-test data
  - after download: extract under /mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/test_inputs/dictys_inputs/inference-test before counting Dictys ready
- `dictys_optional_analysis_skin_tarball`
  - URL/source: https://zenodo.org/api/records/7226859/files/analysis-skin.tar.xz/content
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/test_inputs/dictys_inputs/analysis-skin.tar.xz`
  - size: about 72 MB; downstream analysis tutorial data, useful for parser/output checks but not a full inference substitute
  - after download: optional; extract only if validating downstream tutorial analysis outputs

### scenicplus

- `cbust_binary`
  - URL/source: https://resources.aertslab.org/cistarget/programs/cbust
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/runtime_resources/scenicplus_resources/programs/cbust`
  - size: about 3.1 MB; required for custom cisTarget database generation
  - after download: make executable on Linux/WSL with chmod +x
- `v10nr_clust_public_motif_collection`
  - URL/source: https://resources.aertslab.org/cistarget/motif_collections/v10nr_clust_public/v10nr_clust_public.zip
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/runtime_resources/scenicplus_resources/aertslab_motif_collection/v10nr_clust_public.zip`
  - size: about 86 MB; contains human and mouse motif-to-TF annotation tables
  - after download: unzip under scenicplus_resources/aertslab_motif_collection
- `hg38_screen_region_based_rankings_direct_db`
  - URL/source: https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather`
  - size: about 35.19 GB; direct precomputed human hg38 region-based ranking database for cisTarget
  - after download: preferred short-term route for reproducible Agent execution; keep mounted, not baked into Docker
- `hg38_screen_region_based_scores_direct_db`
  - URL/source: https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.scores.feather
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.scores.feather`
  - size: about 13.88 GB; direct precomputed human hg38 region-based score database for DEM
  - after download: needed if the selected SCENIC+ route runs DEM in addition to cisTarget
- `human_brain_3k_atac_fragments`
  - URL/source: https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz`
  - size: about 1.5 GB; official 10x human brain 3k multiome ATAC fragments
  - after download: keep compressed and colocate the .tbi index
- `human_brain_3k_atac_fragments_index`
  - URL/source: https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz.tbi
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz.tbi`
  - size: about 922 KB
  - after download: must remain next to atac_fragments.tsv.gz
- `human_brain_3k_filtered_feature_bc_matrix`
  - URL/source: https://cf.10xgenomics.com/samples/cell-arc/2.0.0/human_brain_3k/human_brain_3k_filtered_feature_bc_matrix.tar.gz
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/filtered_feature_bc_matrix.tar.gz`
  - size: about 162 MB; official 10x human brain 3k GEX matrix
  - after download: extract under human_brain_3k/filtered_feature_bc_matrix before full SCENIC+ route
- `human_cerebellum_cell_annotations`
  - URL/source: https://raw.githubusercontent.com/aertslab/pycisTopic/polars/data/cell_data_human_cerebellum.tsv
  - target path: `/mnt/f/Resource/SpatialExplorer_Standalone/data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/cell_data_human_cerebellum.tsv`
  - size: about 302 KB; Aerts lab tutorial cell annotations
  - after download: use only with matching tutorial route; not a substitute for modality input
