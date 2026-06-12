# SVG Spatially Variable Genes: Tools, Datasets, Metrics

更新时间：2026-06-02

## Current Project Coverage

Existing tools in `tools.json`:

| tool | status |
|---|---|
| `spatialde` | present |
| `spark` | present |
| `somde` | present |
| `sepal` | present |
| `hotspotsc` | present |
| `squidpy` | supporting spatial statistics |

Current gap: coverage is too small for a Nature Methods-level core SVG claim.

## Tools to Collect / Add

| Tool | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `SPARK-X` | P0 | scalable SVG method common in benchmarks | expression matrix, spatial coordinates | ranked gene table with statistic, p-value/FDR |
| `nnSVG` | P0 | modern SVG benchmark method | expression matrix, spatial coordinates | ranked SVG table |
| `MERINGUE` | P0 | spatial autocorrelation/SVG method | expression matrix, spatial graph/coordinates | ranked gene table |
| `scGCO` | P0 | graph-cut spatial gene detection | expression matrix, spatial graph | ranked gene table and spatial patterns |
| `Trendsceek` | P0 | classic spatial trend method | expression matrix, coordinates | ranked gene table |
| `BOOST-GP` | P1 | Gaussian-process SVG method | expression matrix, coordinates | ranked gene table |
| `SMASH` | P1 | spatial marker/SVG method noted in reviews | expression matrix, coordinates | ranked marker/SVG table |
| `GLISS` | P1 | interpretable spatial gene module/signature method | expression, coordinates | gene/signature scores |
| `STANCE` | P1 | newer SVG/spatial pattern method | expression, coordinates | ranked gene table |

## Papers / Benchmarks To Track

| Source | Link | Use |
|---|---|---|
| Genome Biology 2025 SVG benchmark | https://genomebiology.biomedcentral.com/articles/10.1186/s13059-025-03731-2 | benchmark tools, 96 datasets, metrics |
| Nature Communications 2025 SVG method classification | https://www.nature.com/articles/s41467-025-56080-w | broad method taxonomy and missing methods |
| Nature Communications 2025 SVG/benchmark related article | https://www.nature.com/articles/s41467-025-57117-w | additional SVG method/evaluation context |

## Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| Visium tissue with known marker regions | domain/layer markers, coordinates | DLPFC is useful but not enough alone |
| Slide-seq / high-resolution ST | coordinates, high spatial resolution | good for spatial pattern recovery |
| MERFISH/STARmap targeted panels | known spatial marker genes | useful if gene panel has known biology |
| simulation / spike-in SVG benchmark | known true SVG/non-SVG labels | best for AUROC/AUPRC |

## Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| AUROC / AUPRC | GT/simulation | requires known SVG labels |
| top-k marker overlap | biological evidence | compare top SVGs to known regional markers |
| rank correlation | benchmark comparison | compare against paper/tool ranking |
| Moran's I / Geary's C consistency | non-GT evidence | supporting metric, not final proof |
| FDR calibration | statistical evidence | check p-value behavior when benchmark supports it |

## Agent Contract

Input features required:

- `has_expression_matrix=true`
- `has_spatial_coordinates=true`
- optional `known_marker_sets`
- optional `domain_labels` from SDD

Output contract:

```json
{
  "schema_version": "svg_result.v1",
  "ranked_genes": [
    {
      "gene": "string",
      "tool_id": "string",
      "score": 0.0,
      "p_value": 0.0,
      "fdr": 0.0,
      "evidence": ["spatial_autocorrelation", "regional_marker_overlap"]
    }
  ]
}
```

Implementation priority:

```text
SPARK-X / nnSVG / MERINGUE first, then scGCO / Trendsceek.
```
