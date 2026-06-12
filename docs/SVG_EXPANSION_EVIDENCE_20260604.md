# SVG Expansion Evidence

Updated: 2026-06-06

## Scope

This document summarizes bounded SVG adapter execution after the full-50 resource coverage audit. It does not replace the SVG paper target table and is not a full 50-dataset leaderboard claim.

## Summary

- Evidence level: `bounded_adapter_execution`
- Evidence scope: `sparkx_plus_spatialde_somde_scgco_metric_backfill_20260606`
- Benchmark scope: `svg_selected_five_plus_missing_platforms_expansion`
- Completed results: 19/19
- Completed datasets: 13/50
- Completed platforms: 9
- Mean auPRC: 0.988701
- Mean Kendall: 0.595544
- Mean ranked genes: 93.684211
- Full paper leaderboard claim: `false`

## Batch Summary

| batch | completed | datasets | platforms | mean auPRC | mean Kendall |
|---|---:|---:|---|---:|---:|
| svg_contract_trial_20260603_execute_batch_sparkx_100 | 5/5 | 5 | 10x_Visium, 10x_Xenium, MERFISH, STARmap, slide_seqv2 | 0.997347 | 0.709031 |
| svg_contract_trial_20260604_execute_batch_sparkx_missing_platforms_100 | 4/4 | 4 | DBiT_seq, seqFISH, slide_tag, stereo_seq | 0.991387 | 0.647165 |
| svg_contract_trial_20260604_execute_batch_sparkx_stereo_seq_100 | 4/4 | 4 | stereo_seq | 0.982131 | 0.475794 |
| svg_contract_trial_20260606_metric_backfill_scgco_retry | 2/2 | 2 | 10x_Visium, STARmap | 0.977781 | 0.447336 |
| svg_contract_trial_20260606_metric_backfill_scgco_somde_spatialde | 4/4 | 2 | 10x_Visium, STARmap | 0.987240 | 0.595917 |

## Per-Dataset Results

| dataset | platform | method | auPRC | Kendall | joined rows | paper Kendall leader | paper auPRC leader |
|---|---|---|---:|---:|---:|---|---|
| 01_10x_Visium_mouse_brain | 10x_Visium | sparkx | 0.996472 | 0.600321 | 100 | GPcounts (0.957543) | SpatialDE2 (0.999237) |
| 21_slide_seqv2_Mouse_Olfactory_Bulb | slide_seqv2 | sparkx | 0.997997 | 0.685084 | 100 | SPARK-X (0.924164) | SPARK-X (0.997377) |
| 32_10x_Xenium_Human_Colon_Cancer | 10x_Xenium | sparkx | 0.998231 | 0.748029 | 100 | Spanve (0.995238) | SPARK-X (0.997849) |
| 34_MERFISH_Human_cortex | MERFISH | sparkx | 0.996431 | 0.674897 | 100 | SPARK-X (0.805983) | SpatialDE2 (0.992004) |
| 49_STARmap_Wang2018_2D_zstep10_0 | STARmap | sparkx | 0.997603 | 0.836823 | 100 | SPARK-X (0.941338) | SPARK-X (0.996320) |
| 26_DBiT_seq_E10_brain | DBiT_seq | sparkx | 0.992108 | 0.785403 | 100 | SPARK (0.782566) | SpaGFT (0.994847) |
| 39_seqFISH_Mouse_Organogenesis | seqFISH | sparkx | 0.987957 | 0.548075 | 100 | nnSVG (0.992381) | nnSVG (0.998352) |
| 42_slide_tag_human_skin_melanoma | slide_tag | sparkx | 0.991007 | 0.681642 | 100 | SPARK-X (0.704236) | SpatialDE2 (0.983408) |
| 47_stereo_seq_Drosophila_embryo_E10.5 | stereo_seq | sparkx | 0.994475 | 0.573539 | 100 | SPARK-X (0.779218) | nnSVG (0.993057) |
| 44_stereo_seq_Drosophila_embryo_E7 | stereo_seq | sparkx | 0.963425 | 0.205644 | 100 | SPARK-X (0.770441) | SpaGFT (0.992720) |
| 45_stereo_seq_Drosophila_embryo_E9.1 | stereo_seq | sparkx | 0.982027 | 0.499585 | 100 | SPARK-X (0.796925) | SpaGFT (0.992317) |
| 46_stereo_seq_Drosophila_embryo_E6.3 | stereo_seq | sparkx | 0.988127 | 0.426948 | 100 | SPARK (0.783827) | SpaGFT (0.993496) |
| 48_stereo_seq_Drosophila_embryo_E5.6 | stereo_seq | sparkx | 0.994947 | 0.771001 | 100 | SPARK-X (0.833428) | SpaGFT (0.994896) |
| 01_10x_Visium_mouse_brain | 10x_Visium | scgco | 0.968331 | 0.204620 | 80 | GPcounts (0.957543) | SpatialDE2 (0.999237) |
| 49_STARmap_Wang2018_2D_zstep10_0 | STARmap | scgco | 0.987230 | 0.690052 | 80 | SPARK-X (0.941338) | SPARK-X (0.996320) |
| 01_10x_Visium_mouse_brain | 10x_Visium | somde | 0.993677 | 0.716121 | 80 | GPcounts (0.957543) | SpatialDE2 (0.999237) |
| 49_STARmap_Wang2018_2D_zstep10_0 | STARmap | somde | 0.977018 | 0.690265 | 80 | SPARK-X (0.941338) | SPARK-X (0.996320) |
| 01_10x_Visium_mouse_brain | 10x_Visium | spatialde | 0.985390 | 0.455658 | 80 | GPcounts (0.957543) | SpatialDE2 (0.999237) |
| 49_STARmap_Wang2018_2D_zstep10_0 | STARmap | spatialde | 0.992874 | 0.521622 | 80 | SPARK-X (0.941338) | SPARK-X (0.996320) |

## Output Files

- `data/derived/svg_expansion_evidence_20260604/svg_expansion_evidence.v1.json`
- `data/derived/svg_expansion_evidence_20260604/svg_expansion_runs.v1.csv`

## Boundaries

- The SPARK-X expansion used `max_genes=100`; it is adapter-contract evidence, not the paper's full method configuration.
- Current completed coverage is useful for platform breadth, not enough for a full 50-dataset SVG leaderboard.
- The target-to-beat table remains `data/datasets/targets/svg/svg_target_to_beat.csv`.
