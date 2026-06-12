# Deconvolution: Tools, Datasets, Metrics

更新时间：2026-06-02

## Current Project Coverage

Existing tools in `tools.json`:

| tool | status |
|---|---|
| `card` | present |
| `cell2location` | present |
| `cytospace` | present |
| `rctd` | present |
| `spacedeconv` | present |
| `stdeconvolve` | present |
| `tangram` | present |

Current gap: key benchmark tools and reference-free/reference-dependent baselines are missing.

## Tools to Collect / Add

| Tool | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `SPOTlight` | P0 | common deconvolution benchmark method | ST expression, scRNA reference, cell type labels | spot x cell-type proportion matrix |
| `Stereoscope` | P0 | common probabilistic benchmark method | ST expression, scRNA reference | proportion matrix |
| `DestVI` | P0 | scvi-tools deconvolution model | ST expression, scRNA reference | abundance/proportion estimates |
| `SpatialDWLS` | P0 | Giotto ecosystem deconvolution | ST expression, marker/signature matrix | proportion matrix |
| `STRIDE` | P0 | benchmarked deconvolution method | ST expression, scRNA reference | proportion matrix |
| `novoSpaRc` | P1 | spatial reconstruction / mapping | expression, reference, spatial constraints | mapped cell distribution |
| `SpaOTsc` | P1 | optimal transport mapping | scRNA, spatial expression | mapped cell distribution |
| `DSTG` | P1 | graph/deep method in benchmarks | ST/scRNA inputs | proportion matrix |
| `MuSiC` | P1 | classic bulk/scRNA deconvolution baseline | ST expression, scRNA reference | proportion matrix |

## Papers / Benchmarks To Track

| Source | Link | Use |
|---|---|---|
| Deconvolution benchmark article | https://pmc.ncbi.nlm.nih.gov/articles/PMC10027878/ | benchmark tools and metrics |
| Spotless benchmark repository | https://github.com/saeyslab/spotless-benchmark | data/code benchmark resource |
| Nature Reviews Genetics 2025 deconvolution review | https://www.nature.com/articles/s41576-025-00845-y | current review and method landscape |

## Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| Visium + matched scRNA reference | scRNA cell type labels, ST spots | main deconvolution setting |
| synthetic mixtures | known proportions | best for RMSE/correlation |
| spatial proteomics / imaging-derived cell type map | external cell composition evidence | useful for biological validation |
| spot-level ST with histology/cell-type annotation | weak GT/proxy | useful if no true proportions |

## Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| RMSE / MAE | GT/simulation | requires known proportions |
| Pearson / Spearman correlation | GT/simulation | per cell type and global |
| Jensen-Shannon / KL divergence | GT/simulation | distribution comparison |
| cell-type spatial pattern recovery | biological evidence | compare known tissue localization |
| marker consistency | non-GT evidence | inferred abundance should match marker expression |

## Agent Contract

Input features required:

- `has_expression_matrix=true`
- `has_spatial_coordinates=true`
- `has_reference_scrna=true` for reference-dependent tools
- `has_cell_type_labels=true` for reference cell labels

Output contract:

```json
{
  "schema_version": "deconvolution_result.v1",
  "proportions": {
    "format": "obs_by_cell_type_matrix",
    "rows": "spots_or_cells",
    "columns": "cell_types"
  },
  "tool_id": "string",
  "reference_source": "string",
  "normalization": "string",
  "warnings": []
}
```

Implementation priority:

```text
SPOTlight / Stereoscope / DestVI first, then SpatialDWLS / STRIDE.
```
