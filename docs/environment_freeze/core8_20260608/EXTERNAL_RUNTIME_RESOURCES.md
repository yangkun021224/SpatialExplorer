# External Runtime Resources And Data Boundary

This note defines what must be supplied outside the Python/R environment when a tool needs large references, model/resource files, or real input data.

## Boundary Rule

Do not put benchmark data, user data, or heavyweight runtime resources inside `envs/` or inside a Docker image layer.

Use this separation:

| Asset class | Where it belongs | Packaged as environment? |
|---|---|---:|
| Python/R virtual environments | `archives/envs/` | yes |
| Source/build metadata and small rebuild assets | `archives/runtime_resources/` | no, sidecar only |
| Tool runtime resources, such as `.h5`, `.feather`, motif databases, helper binaries | `archives/runtime_resources/` or user-restored resource path | no, sidecar only |
| User datasets and benchmark inputs | external `data/` tree or user-provided paths | no |

## Size Policy

Use these thresholds for future freezes and rebuilds:

| Size class | Rule |
|---|---|
| `<300 MB` | May be bundled only if it is small, license-compatible, deterministic rebuild metadata or a tiny helper. It still stays external if it is user data, benchmark input, restricted reference data, or a companion file for a larger external resource set. |
| `>=300 MB` | Must be treated as an external resource or external data. Do not put it in `envs/` and do not bake it into Docker image layers. |
| `>=500 MB` | Must be explicitly listed in this document or a runtime resource manifest with tool name, URL/source, target path, post-download action, and whether it is required for execution or only for benchmark validation. |

The practical minimum for an item to be classified as a large external resource is therefore 300 MB. The 500 MB mark is the stronger documentation gate.

Small companion files can remain external even when they are below 300 MB. Examples: a `.tbi` index next to a large fragments file, a helper binary next to SCENIC+ cisTarget databases, or a motif annotation zip used with multi-GB rankings.

The current freeze stores known GRN runtime resources as a separate sidecar archive:

```text
archives/runtime_resources/grn_runtime_resources_scenicplus_scripro_20260608.tar.gz
```

When restoring, extract this archive into a project-local or mounted external data/resource area, not into `envs/`.

Recommended restore target in this workspace layout:

```text
data/datasets/GRN/runtime_resources/
```

For Docker, mount the restored directory read-only, for example:

```text
host: data/datasets/GRN/runtime_resources/
container: /opt/spatialexplorer/resources/grn/runtime_resources/
mode: read-only
```

## GRN Heavy Tool Resources

These resources are required to run the named tool routes. They are not benchmark data and they are not Python/R package environments. If the sidecar archive is not restored, download them manually.

### SCRIPro

SCRIPro requires the isolated SCRIPro/LISA Python stack plus species reference files.

| Resource | URL | Target path | Notes |
|---|---|---|---|
| `hg38_scripro.h5` | `https://zenodo.org/api/records/11343637/files/hg38_scripro.h5/content` | `data/datasets/GRN/runtime_resources/SCRIPro_references/hg38_scripro.h5` | about 11 GB; large external runtime resource; required for human runs |
| `mm10_scripro.h5` | `https://zenodo.org/api/records/11343637/files/mm10_scripro.h5/content` | `data/datasets/GRN/runtime_resources/SCRIPro_references/mm10_scripro.h5` | about 7 GB; large external runtime resource; required for mouse runs |
| `TF_target_RP.h5` | `https://zenodo.org/api/records/11343637/files/TF_target_RP.h5/content` | `data/datasets/GRN/runtime_resources/SCRIPro_references/TF_target_RP.h5` | about 67 MB; companion runtime reference; keep external with SCRIPro references |

Configuration:

```bash
export SPATIAL_EXPLORER_SCRIPRO_PYTHON=/path/to/scripro/bin/python
```

The current project default expects:

```text
.venvs/scripro_uv310/bin/python
data/datasets/GRN/runtime_resources/SCRIPro_references/
```

### SCENIC+

SCENIC+ requires a SCENIC+ environment, species-matched multiome input, and cisTarget resources. The resource files below are large and must stay outside the environment.

| Resource | URL | Target path | Notes |
|---|---|---|---|
| `cbust` | `https://resources.aertslab.org/cistarget/programs/cbust` | `data/datasets/GRN/runtime_resources/scenicplus_resources/programs/cbust` | about 3 MB; companion helper binary; run `chmod +x` after download |
| `v10nr_clust_public.zip` | `https://resources.aertslab.org/cistarget/motif_collections/v10nr_clust_public/v10nr_clust_public.zip` | `data/datasets/GRN/runtime_resources/scenicplus_resources/aertslab_motif_collection/v10nr_clust_public.zip` | about 86 MB; companion motif collection; unzip under the same motif collection directory |
| `hg38_screen_v10_clust.regions_vs_motifs.rankings.feather` | `https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather` | `data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.rankings.feather` | about 35 GB; large external runtime resource; required for the recommended human hg38 route |
| `hg38_screen_v10_clust.regions_vs_motifs.scores.feather` | `https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/screen/mc_v10_clust/region_based/hg38_screen_v10_clust.regions_vs_motifs.scores.feather` | `data/datasets/GRN/runtime_resources/scenicplus_resources/hg38_screen_v10_clust.regions_vs_motifs.scores.feather` | about 14 GB; large external runtime resource; required for DEM/scoring routes |

Recommended bounded human multiome input for SCENIC+ validation:

| Input | URL | Target path | Notes |
|---|---|---|---|
| ATAC fragments | `https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz` | about 1.5 GB; external validation input; keep compressed |
| ATAC fragments index | `https://cf.10xgenomics.com/samples/cell-arc/1.0.0/human_brain_3k/human_brain_3k_atac_fragments.tsv.gz.tbi` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/atac_fragments.tsv.gz.tbi` | about 1 MB; companion index; must stay next to fragments |
| GEX matrix | `https://cf.10xgenomics.com/samples/cell-arc/2.0.0/human_brain_3k/human_brain_3k_filtered_feature_bc_matrix.tar.gz` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/filtered_feature_bc_matrix.tar.gz` | about 170 MB; external validation input; extract before a full route |
| Cell annotations | `https://raw.githubusercontent.com/aertslab/pycisTopic/polars/data/cell_data_human_cerebellum.tsv` | `data/datasets/GRN/test_inputs/scenicplus_inputs/human_brain_3k/cell_data_human_cerebellum.tsv` | about 309 KB; tutorial metadata; not a substitute for modality input |

Configuration:

```bash
export SPATIAL_EXPLORER_SCENICPLUS_PYTHON=/path/to/scenicplus/bin/python
```

The current project default expects:

```text
.venvs/scenicplus/bin/python
data/datasets/GRN/runtime_resources/scenicplus_resources/
data/datasets/GRN/test_inputs/scenicplus_inputs/
```

SCENIC+ must not be counted from import success alone. A valid run must consume the restored/downloaded resources and write retained eGRN output such as `grn_result.v1.json`.

### Dictys

Dictys executable smoke can import the package, but chromatin-aware/full routes need matched input data outside the environment.

| Input | URL | Target path | Notes |
|---|---|---|---|
| `inference-test.tar.xz` | `https://zenodo.org/api/records/7226859/files/inference-test.tar.xz/content` | `data/datasets/GRN/test_inputs/dictys_inputs/inference-test.tar.xz` | about 1.1 GB; external validation input; extract under `dictys_inputs/inference-test/` |
| `analysis-skin.tar.xz` | `https://zenodo.org/api/records/7226859/files/analysis-skin.tar.xz/content` | `data/datasets/GRN/test_inputs/dictys_inputs/analysis-skin.tar.xz` | about 72 MB; optional companion tutorial downstream analysis data |

These are test inputs, not environment payload.

## Other Core8 Input Requirements

Most non-GRN tools do not require a fixed global runtime database. They require user-provided real input files that satisfy the function contract.

| Function/tool class | Required external input | Configuration knobs |
|---|---|---|
| QC CellBender route | raw 10x `.h5` input | `SPATIAL_EXPLORER_CELLBENDER_RAW_H5` |
| Cell type annotation | reference `.h5ad` with labels | `SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD`, `SPATIAL_EXPLORER_CELLTYPE_LABEL_COLUMN` |
| Deconvolution | reference `.h5ad` with cell-type labels | `SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD`, `SPATIAL_EXPLORER_DECONV_LABEL_COLUMN` |
| Cell communication | expression CSV or compatible AnnData-derived expression table | `SPATIAL_EXPLORER_CCI_EXPRESSION_CSV` |
| Pathway | GMT/gene-set file when not using the default bundled small resource | `SPATIAL_EXPLORER_PATHWAY_GMT` |
| GRN arboreto/GENIE3/pySCENIC-style routes | TF list matching species | `SPATIAL_EXPLORER_GRN_TF_LIST` |
| CellOracle route | base-GRN parquet matching species/genome | `SPATIAL_EXPLORER_CELLORACLE_BASE_GRN` |

These files may live under a user-controlled `data/` directory or another mounted path. They should be documented in run manifests, but they should not be bundled into the environment archive.

## Verification After Restore

After restoring or downloading resources, run the GRN resource probe:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/probe_heavy_grn_requirements.py
```

For freeze bundle integrity, verify archives with:

```bash
cd /mnt/f/Resource/SpatialExplorer_Core8_Runtime_Freeze_20260608
find archives project_code_snapshot -type f -name '*.sha256' -print -execdir sha256sum -c '{}' ';'
```

The integrity check verifies the frozen files. It does not prove that user-supplied external data are present or biologically matched to a chosen tool route.
