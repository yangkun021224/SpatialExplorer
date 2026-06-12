# External Resource Action Items

Generated: 2026-06-09 01:38 CST

This file lists resources or network conditions that are outside the portable environment payload. Do not copy `data/` or `outputs/` into an environment archive.

## Immediate Network/API Retests

| Tool | Current status | Required action |
|---|---|---|
| `api_tcia` | Default smoke SKIP; forced check fails with SSL handshake timeout after urllib retries and curl fallback | Retest from another network or after endpoint availability changes. URL: `https://services.cancerimagingarchive.net/services/v4/TCIA/query/getCollectionValues` |
| `api_cellxgene_census` | Default smoke SKIP from current network; forced recheck PASS on 2026-06-09 | Retest on target deployment network if API-dependent workflows are needed. |
| `api_reactome` | Default smoke SKIP from current network; forced recheck PASS on 2026-06-09 | Retest on target deployment network if API-dependent workflows are needed. |
| `api_tabula` | Default smoke SKIP from current network; forced recheck PASS on 2026-06-09 | Retest on target deployment network if API-dependent workflows are needed. |

## Host-Side Validation Layers

| Layer | Current local path | Size | Action |
|---|---|---:|---|
| R 4.6 tool-fix minlib | `/home/indulge/envs/spatialexplorer_r46_toolfix_minlib` | about 6.3 GB | Optional to archive separately if host-side exact reproduction is required; otherwise rebuild from logs/specs. |
| Minimal spacedeconv conda env | `/home/indulge/miniforge3/envs/spacedeconv-env` | about 555 MB | Optional host-side layer. Rebuild with mamba/conda and set `RETICULATE_MINICONDA_PATH=/home/indulge/miniforge3`. |

These are runtime layers, not user data and not retained outputs.

## Tool-Specific External Resources

| Tool/function | Resource | Size class | Required for |
|---|---|---:|---|
| SCENIC+ | hg38 cisTarget ranking feather | about 35 GB | real SCENIC+ eGRN route |
| SCENIC+ | hg38 cisTarget scores feather | about 14 GB | DEM/scoring route |
| SCENIC+ | 10x multiome human brain fragments | about 1.5 GB | bounded validation input |
| SCRIPro | `hg38_scripro.h5` | about 11 GB | human SCRIPro runs |
| SCRIPro | `mm10_scripro.h5` | about 7 GB | mouse SCRIPro runs |
| Dictys | `inference-test.tar.xz` | about 1.1 GB | chromatin-aware/full tutorial validation |
| Foundation model routes | model weights under `tools/` | varies, current local `tools/` about 28 GB | WSI/foundation model routes |
| Nicheformer | pretrained checkpoint | large optional model resource | native Nicheformer route |

Detailed URLs and target paths are in:

```text
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/02_external_resources/EXTERNAL_RUNTIME_RESOURCES.md
/mnt/f/Resource/SpatialExplorer_Core8_Consolidated_Runtime_20260608/02_external_resources/BUILD_TIME_EXTERNAL_ASSETS.md
```

## Metric Expansion Inputs

For future paper-style metrics, prepare task-specific ground truth instead of reusing the whole local `data/` tree:

| Function | Needed input |
|---|---|
| Deconvolution | additional spot-level composition ground truth, e.g. MERFISH `simMERFISH_20.RDS` / `gtSpotTopics` if targeting that paper table |
| Cell communication | pathway/LR ground truth or benchmark target tables per tool |
| Cell type annotation | labeled spatial or paired reference/spatial benchmark with target labels |
| GRN | gold/proxy TF-target or eGRN modules plus required SCENIC+/Dictys resources |
| QC | doublet/empty-droplet labels if evaluating beyond output validity |
| SDD | matched domain labels and paper-aligned preprocessing parameters |
| SVG | curated spatial-variable gene target lists per dataset/platform |
| Pathway | target gene sets/themes and paper-aligned enrichment settings |
