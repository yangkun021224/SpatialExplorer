# SVG Stereo-Seq Control Evidence

Date: 2026-06-04

## Scope

This evidence compares nnSVG, Spanve, MoranI, and SPARK-X on the same four stereo-seq SVG datasets that showed weak bounded SPARK-X Kendall. It is not a full 50-dataset SVG paper leaderboard claim.

## Summary

- Evidence level: `bounded_adapter_control_execution`
- Evidence scope: `stereo_seq_low_kendall_controls_100genes`
- Completed results: 16/16
- Datasets: 4
- Best mean auPRC: `sparkx`
- Best mean Kendall: `moran_i`
- Full paper leaderboard claim: `false`

## Method Summary

| method | completed | mean auPRC | mean Kendall | mean joined rows |
|---|---:|---:|---:|---:|
| moran_i | 4/4 | 0.969274 | 0.641420 | 100.000000 |
| nnsvg | 4/4 | 0.980646 | 0.402515 | 100.000000 |
| spanve | 4/4 | 0.976296 | 0.416119 | 100.000000 |
| sparkx | 4/4 | 0.982131 | 0.475794 | 100.000000 |

## Per-Dataset Results

| dataset | method | auPRC | Kendall | joined rows | join key | paper Kendall leader | paper auPRC leader |
|---|---|---:|---:|---:|---|---|---|
| 44_stereo_seq_Drosophila_embryo_E7 | sparkx | 0.963425 | 0.205644 | 100 | feature_name:Row.names | SPARK-X (0.770441) | SpaGFT (0.992720) |
| 45_stereo_seq_Drosophila_embryo_E9.1 | sparkx | 0.982027 | 0.499585 | 100 | feature_name:Row.names | SPARK-X (0.796925) | SpaGFT (0.992317) |
| 46_stereo_seq_Drosophila_embryo_E6.3 | sparkx | 0.988127 | 0.426948 | 100 | feature_name:Row.names | SPARK (0.783827) | SpaGFT (0.993496) |
| 48_stereo_seq_Drosophila_embryo_E5.6 | sparkx | 0.994947 | 0.771001 | 100 | feature_name:Row.names | SPARK-X (0.833428) | SpaGFT (0.994896) |
| 44_stereo_seq_Drosophila_embryo_E7 | moran_i | 0.990107 | 0.650196 | 100 | feature_name | SPARK-X (0.770441) | SpaGFT (0.992720) |
| 45_stereo_seq_Drosophila_embryo_E9.1 | moran_i | 0.964240 | 0.657911 | 100 | feature_name | SPARK-X (0.796925) | SpaGFT (0.992317) |
| 46_stereo_seq_Drosophila_embryo_E6.3 | moran_i | 0.965511 | 0.645634 | 100 | feature_name | SPARK (0.783827) | SpaGFT (0.993496) |
| 48_stereo_seq_Drosophila_embryo_E5.6 | moran_i | 0.957239 | 0.611938 | 100 | feature_name | SPARK-X (0.833428) | SpaGFT (0.994896) |
| 44_stereo_seq_Drosophila_embryo_E7 | spanve | 0.964959 | 0.259218 | 100 | feature_name | SPARK-X (0.770441) | SpaGFT (0.992720) |
| 45_stereo_seq_Drosophila_embryo_E9.1 | spanve | 0.985332 | 0.431984 | 100 | feature_name | SPARK-X (0.796925) | SpaGFT (0.992317) |
| 46_stereo_seq_Drosophila_embryo_E6.3 | spanve | 0.974696 | 0.316914 | 100 | feature_name | SPARK (0.783827) | SpaGFT (0.993496) |
| 48_stereo_seq_Drosophila_embryo_E5.6 | spanve | 0.980198 | 0.656358 | 100 | feature_name | SPARK-X (0.833428) | SpaGFT (0.994896) |
| 44_stereo_seq_Drosophila_embryo_E7 | nnsvg | 0.956386 | 0.219656 | 100 | feature_name:gene_id | SPARK-X (0.770441) | SpaGFT (0.992720) |
| 45_stereo_seq_Drosophila_embryo_E9.1 | nnsvg | 0.991079 | 0.471555 | 100 | feature_name:gene_id | SPARK-X (0.796925) | SpaGFT (0.992317) |
| 46_stereo_seq_Drosophila_embryo_E6.3 | nnsvg | 0.982932 | 0.321859 | 100 | feature_name:gene_id | SPARK (0.783827) | SpaGFT (0.993496) |
| 48_stereo_seq_Drosophila_embryo_E5.6 | nnsvg | 0.992185 | 0.596989 | 100 | feature_name:gene_id | SPARK-X (0.833428) | SpaGFT (0.994896) |

## Interpretation

- MoranI has the strongest mean Kendall on this low-score stereo-seq control set.
- SPARK-X remains competitive by mean auPRC, but it is not the best Kendall choice for this stereo-seq subset at `max_genes=100`.
- Spanve completed all runs; the current result JSON does not persist adapter warning diagnostics, so warning-frequency claims require a logged rerun.
- These controls argue for platform-aware SVG tool selection instead of a single global SVG adapter choice.

## Output Files

- `data/derived/svg_stereo_seq_control_evidence_20260604/svg_stereo_seq_control_evidence.v1.json`
- `data/derived/svg_stereo_seq_control_evidence_20260604/svg_stereo_seq_control_runs.v1.csv`
