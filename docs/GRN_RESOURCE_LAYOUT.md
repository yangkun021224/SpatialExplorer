# GRN Resource Layout

Generated from `scripts/build_grn_resource_layout_manifest.py`.

## Policy

- Keep the current canonical paths stable until code, tests, Docker mounts, and docs are updated together.
- Do not bake large `.h5`, `.feather`, `.tar.gz`, or `.tsv.gz` resources into Docker images.
- Mount large runtime resources read-only into Docker containers.
- Keep retained Agent contract outputs under `outputs/` and write future Docker outputs there.
- SCENIC+ rankings feather is present, and a retained bounded SCENIC+ Agent contract now exists.

## Canonical Directory Roles

| Directory | Role | Status |
|---|---|---|
| `data/datasets/GRN` | source archives, runtime resources, and test inputs for GRN tools | present (-) |
| `data/datasets/GRN/source_archives` | canonical shelf for downloaded GRN tool source archives | present (-) |
| `data/datasets/GRN/runtime_resources` | canonical shelf for mounted heavyweight runtime resources | present (-) |
| `data/datasets/GRN/test_inputs` | canonical shelf for lightweight and tutorial validation inputs | present (-) |
| `data/datasets/GRN/docs` | GRN-specific dataset and tool notes | present (-) |
| `data/derived/core5_tools/GRN` | extracted source trees and local source patches | present (-) |
| `data/datasets/GRN/runtime_resources/SCRIPro_references` | SCRIPro/LISA h5 reference files | present (-) |
| `data/datasets/GRN/test_inputs/dictys_inputs` | Dictys official tutorial and future chromatin-aware inputs | present (-) |
| `data/datasets/GRN/test_inputs/scenicplus_inputs` | SCENIC+ multiome test inputs | present (-) |
| `data/datasets/GRN/runtime_resources/scenicplus_resources` | SCENIC+ cisTarget/motif/runtime resources | present (-) |

## Docker Mount Groups

| Group | Host path | Container path | Mode |
|---|---|---|---|
| `scripro_references` | `data/datasets/GRN/runtime_resources/SCRIPro_references` | `/opt/spatialexplorer/resources/grn/scripro_references` | `ro` |
| `dictys_inputs` | `data/datasets/GRN/test_inputs/dictys_inputs` | `/opt/spatialexplorer/resources/grn/dictys_inputs` | `ro` |
| `scenicplus_inputs` | `data/datasets/GRN/test_inputs/scenicplus_inputs` | `/opt/spatialexplorer/resources/grn/scenicplus_inputs` | `ro` |
| `scenicplus_resources` | `data/datasets/GRN/runtime_resources/scenicplus_resources` | `/opt/spatialexplorer/resources/grn/scenicplus_resources` | `ro` |
| `grn_contract_outputs` | `outputs` | `/opt/spatialexplorer/outputs` | `rw` |

## Compatibility Aliases

Old root-level paths are retained as compatibility aliases so existing docs, user muscle memory, and active manual downloads do not immediately break. New code and Docker mounts should use the canonical paths above.

| Alias | Target | Symlink | Resolves |
|---|---|---|---|
| `data/datasets/GRN/SCRIPro_references` | `runtime_resources/SCRIPro_references` | True | True |
| `data/datasets/GRN/scenicplus_resources` | `runtime_resources/scenicplus_resources` | True | True |
| `data/datasets/GRN/dictys_inputs` | `test_inputs/dictys_inputs` | True | True |
| `data/datasets/GRN/scenicplus_inputs` | `test_inputs/scenicplus_inputs` | True | True |
| `data/datasets/GRN/GRN_FINAL_CLEAN.md` | `docs/GRN_FINAL_CLEAN.md` | True | True |
| `data/datasets/GRN/arboreto-master.zip` | `source_archives/arboreto-master.zip` | True | True |
| `data/datasets/GRN/pySCENIC-master.zip` | `source_archives/pySCENIC-master.zip` | True | True |
| `data/datasets/GRN/GENIE3-master.zip` | `source_archives/GENIE3-master.zip` | True | True |
| `data/datasets/GRN/CellOracle-master.zip` | `source_archives/CellOracle-master.zip` | True | True |
| `data/datasets/GRN/SCING-main.zip` | `source_archives/SCING-main.zip` | True | True |
| `data/datasets/GRN/dictys-master.zip` | `source_archives/dictys-master.zip` | True | True |
| `data/datasets/GRN/SCRIPro-main.zip` | `source_archives/SCRIPro-main.zip` | True | True |
| `data/datasets/GRN/scenicplus-main.zip` | `source_archives/scenicplus-main.zip` | True | True |

## Runtime Resources

| Tool | Resource | Path | Status | Mount group |
|---|---|---|---|---|
| scripro | `hg38_scripro.h5` | `data/datasets/GRN/runtime_resources/SCRIPro_references/hg38_scripro.h5` | present (10.51 GB) | `scripro_references` |
| scripro | `mm10_scripro.h5` | `data/datasets/GRN/runtime_resources/SCRIPro_references/mm10_scripro.h5` | present (6.59 GB) | `scripro_references` |
| scripro | `TF_target_RP.h5` | `data/datasets/GRN/runtime_resources/SCRIPro_references/TF_target_RP.h5` | present (64.14 MB) | `scripro_references` |
| scenicplus | `cbust` | `data/datasets/GRN/runtime_resources/scenicplus_resources/programs/cbust` | present (3.06 MB) | `scenicplus_resources` |
| scenicplus | `v10nr_clust_public.zip` | `data/datasets/GRN/runtime_resources/scenicplus_resources/aertslab_motif_collection/v10nr_clust_public.zip` | present (85.55 MB) | `scenicplus_resources` |
| scenicplus | `hg38_screen_v10_clust.regions_vs_motifs.scores.feather` | `data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.scores.feather` | present (12.93 GB) | `scenicplus_resources` |
| scenicplus | `hg38_screen_v10_clust.regions_vs_motifs.rankings.feather` | `data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather` | present (32.78 GB) | `scenicplus_resources` |

## Test Inputs

| Tool | Input | Path | Status | Mount group |
|---|---|---|---|---|
| dictys | `inference-test.tar.xz` | `data/datasets/GRN/test_inputs/dictys_inputs/inference-test.tar.xz` | present (1.04 GB) | `dictys_inputs` |
| dictys | `inference-test` | `data/datasets/GRN/test_inputs/dictys_inputs/inference-test` | present (-) | `dictys_inputs` |
| scenicplus | `human_brain_3k_atac_fragments` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz` | present (1.53 GB) | `scenicplus_inputs` |
| scenicplus | `human_brain_3k_atac_fragments_index` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz.tbi` | present (922.48 KB) | `scenicplus_inputs` |
| scenicplus | `human_brain_3k_filtered_feature_bc_matrix` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/filtered_feature_bc_matrix.tar.gz` | present (162.23 MB) | `scenicplus_inputs` |
| scenicplus | `human_cerebellum_cell_annotations` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/cell_data_human_cerebellum.tsv` | present (301.96 KB) | `scenicplus_inputs` |

## Retained GRN Agent Contracts

| Tool | Contract | Status | Edges | CSV rows | Valid |
|---|---|---|---:|---:|---|
| arboreto_grnboost2 | `outputs/grn_agent_lightcheck_20260607_arboreto_fresh2/agent_function_result_contract.v1.json` | passed | 158 | 158 | True |
| pyscenic_grnboost2 | `outputs/grn_agent_lightcheck_20260607_pyscenic_fresh2/agent_function_result_contract.v1.json` | passed | 158 | 158 | True |
| genie3 | `outputs/grn_agent_lightcheck_20260607_genie3_fresh2/agent_function_result_contract.v1.json` | passed | 120 | 120 | True |
| celloracle | `outputs/grn_agent_lightcheck_20260607_celloracle_fresh3/agent_function_result_contract.v1.json` | passed | 200 | 200 | True |
| scing | `outputs/grn_agent_lightcheck_20260607_scing_fresh2/agent_function_result_contract.v1.json` | passed | 120 | 120 | True |
| dictys | `outputs/grn_agent_lightcheck_20260607_dictys_fresh_executable_osmfish2/agent_function_result_contract.v1.json` | passed | 152 | 152 | True |
| scripro | `outputs/grn_agent_lightcheck_20260607_scripro_fresh_executable/agent_function_result_contract.v1.json` | passed | 160 | 160 | True |
| scenicplus | `outputs/grn_agent_lightcheck_20260607_scenicplus_fresh_executable/agent_function_result_contract.v1.json` | passed | 632 | 632 | True |

## Source Archives

Source archives now live in `data/datasets/GRN/source_archives/`. Root-level archive names are compatibility symlinks only. Source archives are not runtime Docker mounts.

| Tool | Archive | Derived source | Archive status | Derived status |
|---|---|---|---|---|
| arboreto_grnboost2 | `data/datasets/GRN/source_archives/arboreto-master.zip` | `data/derived/core5_tools/GRN/arboreto-master/arboreto-master` | present (63.30 MB) | present (-) |
| pyscenic_grnboost2 | `data/datasets/GRN/source_archives/pySCENIC-master.zip` | `data/derived/core5_tools/GRN/pySCENIC-master/pySCENIC-master` | present (26.47 MB) | present (-) |
| genie3 | `data/datasets/GRN/source_archives/GENIE3-master.zip` | `data/derived/core5_tools/GRN/GENIE3-master/GENIE3-master` | present (29.47 KB) | present (-) |
| celloracle | `data/datasets/GRN/source_archives/CellOracle-master.zip` | `data/derived/core5_tools/GRN/CellOracle-master/CellOracle-master` | present (728.76 MB) | present (-) |
| scing | `data/datasets/GRN/source_archives/SCING-main.zip` | `data/derived/core5_tools/GRN/SCING-main/SCING-main` | present (69.62 MB) | present (-) |
| dictys | `data/datasets/GRN/source_archives/dictys-master.zip` | `data/derived/core5_tools/GRN/dictys-master/dictys-master` | present (9.57 MB) | present (-) |
| scripro | `data/datasets/GRN/source_archives/SCRIPro-main.zip` | `data/derived/core5_tools/GRN/SCRIPro-main/SCRIPro-main` | present (8.20 MB) | present (-) |
| scenicplus | `data/datasets/GRN/source_archives/scenicplus-main.zip` | `data/derived/core5_tools/GRN/scenicplus-main/scenicplus-main` | present (12.51 MB) | present (-) |

## Validation

- passed: `True`
- errors: `0`
- warnings: `0`
