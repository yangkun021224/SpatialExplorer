# SVG Full-50 Resource Coverage Audit

Date: 2026-06-04

## Scope

This audit checks local SVG paper-target resources before any expanded execution. It is not a new performance run and does not replace the selected-five SVG contract evidence.

## Summary

- Target table rows: 1362
- Real benchmark simulation datasets: 50
- Aggregate method-mean dataset_id rows: 2 (Table S1_method_mean, Table S2_method_mean)
- Simulation h5ad coverage: 50/50
- Paper methods with full 50 CSV coverage: 8/14
- Datasets with all paper-method CSVs available: 30/50
- Existing execution remains bounded selected-five evidence: not_full_leaderboard_execution=true

## Aggregate Paper Leaders

| metric | leader method | target value | source |
|---|---|---:|---|
| mean_Kendall | SPARK-X | 0.884811021581092 | Table S1: Kendall correlation; method mean over numeric datasets |
| mean_auPRC | SPARK-X | 0.99389998566266 | Table S2: auPRC; method mean over numeric datasets |

## Method CSV Coverage

| paper method | archive method | CSV coverage | missing |
|---|---|---:|---:|
| BOOST-GP | BOOST-GP | 40/50 | 10 |
| GPcounts | GPcounts | 46/50 | 4 |
| Moran's I | MoranI | 50/50 | 0 |
| SOMDE | SOMDE | 44/50 | 6 |
| SPARK | SPARK | 50/50 | 0 |
| SPARK-X | SPARK-X | 50/50 | 0 |
| Sepal | Sepal | 45/50 | 5 |
| SpaGCN | SpaGCN | 43/50 | 7 |
| SpaGFT | SpaGFT | 50/50 | 0 |
| Spanve | Spanve | 50/50 | 0 |
| SpatialDE | SpatialDE | 50/50 | 0 |
| SpatialDE2 | SpatialDE2 | 50/50 | 0 |
| nnSVG | nnSVG | 49/50 | 1 |
| scGCO | scGCO | 50/50 | 0 |

## Recommended Next Batch

Recommended first expansion batch: `sparkx_missing_platforms_size_minimized`. It covers platforms absent from the selected-five trial while keeping h5ad sizes bounded.

| dataset | platform | h5ad size | Kendall leader | Kendall target | auPRC leader | auPRC target |
|---|---|---:|---|---:|---|---:|
| 26_DBiT_seq_E10_brain | DBiT_seq | 8.2 MiB | SPARK | 0.782566016015697 | SpaGFT | 0.994846576830991 |
| 39_seqFISH_Mouse_Organogenesis | seqFISH | 59.6 MiB | nnSVG | 0.992380952380952 | nnSVG | 0.998351785327744 |
| 42_slide_tag_human_skin_melanoma | slide_tag | 16.3 MiB | SPARK-X | 0.704236349543989 | SpatialDE2 | 0.983407976276667 |
| 47_stereo_seq_Drosophila_embryo_E10.5 | stereo_seq | 5.7 MiB | SPARK-X | 0.779218103216288 | nnSVG | 0.993056739938566 |

Optional larger bounded batch:

```text
26_DBiT_seq_E10_brain 39_seqFISH_Mouse_Organogenesis 42_slide_tag_human_skin_melanoma 47_stereo_seq_Drosophila_embryo_E10.5 45_stereo_seq_Drosophila_embryo_E9.1 44_stereo_seq_Drosophila_embryo_E7 48_stereo_seq_Drosophila_embryo_E5.6 46_stereo_seq_Drosophila_embryo_E6.3
```

## Output Files

- `data/derived/svg_full50_resource_coverage_20260604/svg_full50_resource_coverage.json`
- `data/derived/svg_full50_resource_coverage_20260604/svg_full50_dataset_coverage.csv`
- `data/derived/svg_full50_resource_coverage_20260604/svg_full50_method_coverage.csv`

## Boundaries

- This audit separates 50 true simulated datasets from the 2 aggregate method-mean target rows.
- It records resource availability and recommended execution scope only.
- Do not interpret selected-five execution or future bounded batches as the full SVG paper leaderboard unless all required dataset-method scope is executed and rescored.
