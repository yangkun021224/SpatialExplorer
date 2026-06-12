# Heavy GRN Docker Reproducibility

更新时间：2026-06-07

This document covers the heavyweight GRN tools that must eventually produce
real Agent contracts but should not be installed into the default
SpatialExplorer Python environment:

- SCRIPro
- Dictys
- SCENIC+

These tools are not optional in the final GRN coverage target. They are kept in
isolated Docker/conda environments because their runtime references, input
modalities, and dependency stacks are too heavy for the default reproducible
environment.

## Policy

- Do not reuse the old 200GB / 139-tool environment as evidence.
- Do not install these stacks into `/home/indulge/envs/spatial-explorer`.
- Do not count import smoke as tool execution.
- Do not use coexpression, GRNBoost, or expression-only fallbacks under these
  tool names.
- A tool counts only after it writes a retained `grn_result.v1.json` plus a
  real edge/output table from the actual tool route.

## Resource Layout Source Of Truth

Before building Docker images or running heavy GRN contracts, regenerate and
check the resource-layout manifest:

```bash
PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python \
  scripts/build_grn_resource_layout_manifest.py --write --check
```

Generated files:

- `docs/grn_resource_layout_manifest.v1.json`
- `docs/GRN_RESOURCE_LAYOUT.md`

These files define the stable host paths, Docker mount groups, current retained
Agent contracts, and pending manual downloads. Large resources must be mounted
read-only from `data/datasets/GRN/...`; they should not be baked into Docker
images.

The canonical GRN data layout is:

```text
data/datasets/GRN/source_archives/      downloaded tool source archives
data/datasets/GRN/runtime_resources/    heavyweight mounted resources
data/datasets/GRN/test_inputs/          tutorial and bounded validation inputs
data/datasets/GRN/docs/                 GRN-specific notes
```

Root-level legacy names such as `data/datasets/GRN/scenicplus_resources` and
`data/datasets/GRN/SCRIPro_references` are compatibility symlinks. New code and
Docker mounts should use the canonical paths above. The compatibility symlinks
are kept so active manual downloads and older notes do not break immediately.

## Build Images

Build the shared base first, then the three heavy GRN images:

```bash
cd /mnt/f/resource/spatialexplorer_standalone
docker-compose -f baselines/docker/docker-compose.yml build base
docker-compose -f baselines/docker/docker-compose.yml build scripro dictys scenicplus
```

SCENIC+ uses pre-staged source tarballs:

```text
baselines/envs/gh_tarball_cache/pycisTopic-1.0.2.tar.gz
baselines/envs/gh_tarball_cache/pycistarget-1.1.tar.gz
baselines/envs/gh_tarball_cache/scenicplus-1.0.0.tar.gz
```

If any tarball is absent, download it before building the image.

## Runtime Readiness Probe

Run this before attempting full Agent contracts:

```bash
PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python \
  scripts/probe_heavy_grn_requirements.py
```

Outputs:

- `docs/heavy_grn_runtime_requirements.v1.json`
- `docs/HEAVY_GRN_RUNTIME_REQUIREMENTS.md`

The probe checks env/import status and required runtime resources. It does not
download files and does not execute the full algorithms.

## SCRIPro

SCRIPro requires an isolated Python 3.8/lisa2 stack and SCRIPro runtime
reference files. These files are required to execute SCRIPro itself, not just
to reproduce a benchmark.

Manual downloads:

```text
https://zenodo.org/api/records/11343637/files/hg38_scripro.h5/content
target: data/datasets/GRN/runtime_resources/SCRIPro_references/hg38_scripro.h5
size: about 11.28 GB

https://zenodo.org/api/records/11343637/files/TF_target_RP.h5/content
target: data/datasets/GRN/runtime_resources/SCRIPro_references/TF_target_RP.h5
size: about 67 MB

https://zenodo.org/api/records/11343637/files/mm10_scripro.h5/content
target: data/datasets/GRN/runtime_resources/SCRIPro_references/mm10_scripro.h5
size: about 7.07 GB
```

The Docker image does not bake these files into the image. Mount them at
runtime from `data/datasets/GRN/runtime_resources/SCRIPro_references` to keep the image smaller
and legally/shareably safer.

Smoke command after image build:

```bash
docker-compose -f baselines/docker/docker-compose.yml run --rm scripro \
  conda run -n scripro_env --no-capture-output python -c "import scripro; print('scripro import OK')"
```

Current bounded Agent acceptance is retained at
`outputs/grn_agent_lightcheck_20260607_scripro_fresh_executable/agent_function_result_contract.v1.json`
with 160 edges, 8 TFs, and 60 query genes. This is the SCRIPro/LISA
RNA-reference stage only. A future full SCRIPro claim still requires the
metacell ISD and/or chromatin/multiome workflow and conversion of the resulting
TF-target output into `grn_result.v1.json`.

## Dictys

Dictys is executable for the current bounded network-reconstruct Agent contract.
The retained evidence is
`outputs/grn_agent_lightcheck_20260607_dictys_fresh_executable_osmfish2/agent_function_result_contract.v1.json`
with 152 edges, 8 TF-like regulators, and 20 genes. This is route/output
evidence only and does not claim the full chromatin footprint/HOMER/binlinking
pipeline.

A full canonical Dictys route still requires chromatin-aware inputs. An
expression-only h5ad is not sufficient for that future claim.

Required input directory:

```text
data/datasets/GRN/test_inputs/dictys_inputs/
```

Recommended short-term source:

```text
https://zenodo.org/api/records/7226859/files/inference-test.tar.xz/content
target: data/datasets/GRN/test_inputs/dictys_inputs/inference-test.tar.xz
size: about 1.11 GB
after download: extract under data/datasets/GRN/test_inputs/dictys_inputs/inference-test/
```

Optional downstream-analysis tutorial source:

```text
https://zenodo.org/api/records/7226859/files/analysis-skin.tar.xz/content
target: data/datasets/GRN/test_inputs/dictys_inputs/analysis-skin.tar.xz
size: about 72 MB
after download: extract only if validating tutorial analysis outputs
```

The selected Dictys route must document which tutorial/input form it follows.
At minimum, provide matched scRNA-seq and scATAC/chromatin accessibility files
required by the route. Depending on the route, this may include count matrices,
peak files, BAM/BAI files, metadata, or tutorial-derived prepared inputs. A
downloaded tarball alone is not sufficient; the Agent route must consume the
extracted Dictys input and write a real network output.

Smoke command after image build:

```bash
docker-compose -f baselines/docker/docker-compose.yml run --rm dictys \
  conda run -n dictys_env --no-capture-output python -c "import dictys; print('dictys import OK')"
```

Current bounded Agent acceptance is already retained for Dictys network
reconstruct. Full chromatin-aware acceptance requires a retained Dictys run on
matched chromatin-aware input and conversion of that real Dictys network table
into `grn_result.v1.json`.

## SCENIC+

SCENIC+ requires both a SCENIC+ environment and resource-complete multiomic
input plus species-matched cisTarget resources.

Resource directory:

```text
data/datasets/GRN/runtime_resources/scenicplus_resources/
```

Input directory:

```text
data/datasets/GRN/test_inputs/scenicplus_inputs/
```

Resource source:

```text
https://resources.aertslab.org/cistarget/
```

Recommended short-term human hg38 resource route:

```text
https://resources.aertslab.org/cistarget/programs/cbust
target: data/datasets/GRN/runtime_resources/scenicplus_resources/programs/cbust
size: about 3.1 MB
after download: chmod +x data/datasets/GRN/runtime_resources/scenicplus_resources/programs/cbust

https://resources.aertslab.org/cistarget/motif_collections/v10nr_clust_public/v10nr_clust_public.zip
target: data/datasets/GRN/runtime_resources/scenicplus_resources/aertslab_motif_collection/v10nr_clust_public.zip
size: about 89.7 MB
after download: unzip under data/datasets/GRN/runtime_resources/scenicplus_resources/aertslab_motif_collection/

https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather
target: data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather
size: about 35.19 GB

https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.scores.feather
target: data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.scores.feather
size: about 13.88 GB
```

Recommended short-term 10x multiome input route:

```text
https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz
target: data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz
size: about 1.65 GB

https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz.tbi
target: data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz.tbi
size: about 945 KB

https://cf.10xgenomics.com/samples/cell-arc/2.0.0/human_brain_3k/human_brain_3k_filtered_feature_bc_matrix.tar.gz
target: data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/filtered_feature_bc_matrix.tar.gz
size: about 170 MB
after download: extract under data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/filtered_feature_bc_matrix/

https://raw.githubusercontent.com/aertslab/pycisTopic/polars/data/cell_data_human_cerebellum.tsv
target: data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/cell_data_human_cerebellum.tsv
size: about 309 KB
```

The exact ranking/motif files must match the species and genome build of the
selected input. For the recommended short-term route, use human hg38 input with
the human hg38 cisTarget ranking database. Do not count SCENIC+ based on import
smoke, motif annotation files, or fragments alone.

Smoke command after image build:

```bash
docker-compose -f baselines/docker/docker-compose.yml run --rm scenicplus \
  conda run -n scenicplus_env --no-capture-output python -c "import scenicplus; print('scenicplus import OK')"
```

Full Agent acceptance requires a retained SCENIC+ eGRN run and conversion of
real eGRN edges/modules into `grn_result.v1.json`.

## Agent Contract Targets

The final accepted outputs for SCRIPro/SCENIC+ and any future full Dictys
pipeline must live under:

```text
outputs/overnight_agent_tool_integration_20260605/agent_function_grn_<tool>_<tag>/agent_function_result_contract.v1.json
```

Each passed contract must include:

- `status="passed"`
- `function="gene_regulatory_network"`
- `tool` equal to `scripro`, `dictys`, or `scenicplus`
- `result_json` pointing to a `grn_result.v1.json`
- `metrics.n_edges > 0`
- no `blocked_by_runtime_dependencies`
- warnings that clearly state the run is route/output-contract evidence unless
  a prior-network truth benchmark is separately audited.

Until those contracts exist, SCRIPro and SCENIC+ remain deployment-in-progress
and must not be counted as real executable Agent GRN evidence. Dictys is already
counted only for the bounded network-reconstruct route; do not report it as a
full chromatin-aware Dictys pipeline until the stronger contract exists.
