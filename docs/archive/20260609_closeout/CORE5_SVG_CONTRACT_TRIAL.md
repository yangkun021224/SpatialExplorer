# Core5 SVG Contract Trial

更新时间：2026-06-03

## Scope

This document records the first SVG single-function contract trial. It is a controlled SVG trial, not the full Core6 autonomous pipeline.

The current SVG flow is:

```text
selected SVG benchmark archives
  -> bounded asset extraction
  -> replay scoring of published benchmark CSVs
  -> deterministic SVG tool selection report
  -> executable Moran's I adapter
  -> adapter-vs-truth metric JSON
```

## Assets

Controlled extraction output:

```text
data/derived/svg_trial_assets/
```

Extraction command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/extract_svg_trial_assets.py \
  --out-root data/derived/svg_trial_assets \
  --datasets 01_10x_Visium_mouse_brain 21_slide_seqv2_Mouse_Olfactory_Bulb 32_10x_Xenium_Human_Colon_Cancer 34_MERFISH_Human_cortex 49_STARmap_Wang2018_2D_zstep10_0
```

Result:

| item | count / size |
|---|---:|
| selected h5ad files | 5 |
| selected benchmark CSVs | 67 |
| missing benchmark CSV warnings | 3 |
| extracted directory size | 263M |

Missing CSVs are expected from the source archive:

- `SpaGCN/21_slide_seqv2_Mouse_Olfactory_Bulb.csv`
- `BOOST-GP/32_10x_Xenium_Human_Colon_Cancer.csv`
- `BOOST-GP/49_STARmap_Wang2018_2D_zstep10_0.csv`

## Replay Benchmark Scoring

Replay output:

```text
outputs/svg_contract_trial_20260603_replay/
```

Replay mode scores existing benchmark CSVs without running tools. Metrics use:

- label: `spatial_var > 0`
- primary metric: auPRC
- secondary metric: Kendall correlation
- method-specific score polarity from `src/spatial_explorer/core5/svg_metrics.py`

Representative replay ranking by mean auPRC:

| rank | method | mean auPRC | mean Kendall | n |
|---:|---|---:|---:|---:|
| 1 | SPARK-X | 0.994769 | 0.647877 | 5 |
| 2 | MoranI | 0.993855 | 0.688237 | 5 |
| 3 | SpatialDE2 | 0.993134 | 0.641792 | 5 |
| 4 | nnSVG | 0.992834 | 0.695355 | 5 |
| 5 | SpaGFT | 0.988239 | 0.495700 | 5 |
| 6 | SOMDE | 0.976614 | 0.549616 | 5 |
| 7 | GPcounts | 0.976607 | 0.358900 | 5 |
| 8 | SPARK | 0.976334 | 0.339832 | 5 |
| 9 | scGCO | 0.974858 | 0.440280 | 5 |
| 10 | Spanve | 0.974326 | 0.390907 | 5 |
| 11 | SpatialDE | 0.974241 | 0.602220 | 5 |
| 12 | BOOST-GP | 0.951868 | 0.002442 | 3 |
| 13 | SpaGCN | 0.944166 | -0.025450 | 4 |
| 14 | Sepal | 0.943518 | -0.039061 | 5 |

Best replay method by mean auPRC: `SPARK-X`.

Best replay method by mean Kendall: `nnSVG`.

## Executable Adapter Trial

Executable SVG adapter:

```text
src/spatial_explorer/core5/svg_adapters.py
```

Current implemented adapter:

| adapter | route | status |
|---|---|---|
| `moran_i` | local Python env, Squidpy Moran's I | passed 5-dataset batch execution |
| `spanve` | local Python env, Spanve | passed 5-dataset batch execution |
| `nnsvg` | Docker `spatialexplorer/core5-r-apt:latest`, nnSVG numeric-matrix route | passed 5-dataset batch execution |
| `sparkx` | host R `SPARK` package, genes-by-spots route | passed 5-dataset batch execution |
| `spark` | host R `SPARK` package, original SPARK route | partial batch: 2/5 completed, 3/5 timed out |

Adapter batch execution now records partial results when one tool/dataset fails or times out. Failed rows are kept in `svg_trial_metrics.csv` with `status=failed` and an `error` message, so one slow or broken adapter cannot erase completed trial evidence.

Small real execution output:

```text
outputs/svg_contract_trial_20260603_execute/moran_i_01_mouse_brain/
```

Command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/run_svg_contract_trial.py \
  --mode execute \
  --tool moran_i \
  --h5ad-path data/derived/svg_trial_assets/simulation_data/01_10x_Visium_mouse_brain.h5ad \
  --truth-csv data/derived/svg_trial_assets/benchmark_outputs/MoranI/01_10x_Visium_mouse_brain.csv \
  --out-dir outputs/svg_contract_trial_20260603_execute/moran_i_01_mouse_brain \
  --max-genes 300 \
  --n-perms 20 \
  --seed 13
```

Metric result:

| metric | value |
|---|---:|
| join key | `feature_name` |
| joined rows | 300 |
| auPRC | 0.995742 |
| Kendall | 0.821829 |

Important correction: SVG simulation data has duplicated base gene names with feature suffixes. Adapter-vs-truth scoring must prefer `feature_name`; joining only on `gene` creates duplicated matches and invalid metrics.

5-dataset batch output:

```text
outputs/svg_contract_trial_20260603_execute_batch_moran_spanve/
```

Batch command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/run_svg_contract_trial.py \
  --mode execute-batch \
  --asset-root data/derived/svg_trial_assets \
  --out-dir outputs/svg_contract_trial_20260603_execute_batch_moran_spanve \
  --datasets 01_10x_Visium_mouse_brain 21_slide_seqv2_Mouse_Olfactory_Bulb 32_10x_Xenium_Human_Colon_Cancer 34_MERFISH_Human_cortex 49_STARmap_Wang2018_2D_zstep10_0 \
  --tools moran_i spanve \
  --truth-methods MoranI Spanve \
  --max-genes 300 \
  --n-perms 20 \
  --seed 13
```

Batch result:

| method | mean auPRC | mean Kendall | n |
|---|---:|---:|---:|
| `moran_i` | 0.988432 | 0.647213 | 5 |
| `spanve` | 0.972446 | 0.400891 | 5 |

Per-dataset batch metrics:

| method | dataset | auPRC | Kendall | joined rows |
|---|---|---:|---:|---:|
| `moran_i` | `01_10x_Visium_mouse_brain` | 0.995742 | 0.821829 | 300 |
| `moran_i` | `21_slide_seqv2_Mouse_Olfactory_Bulb` | 0.997704 | 0.700228 | 210 |
| `moran_i` | `32_10x_Xenium_Human_Colon_Cancer` | 0.986803 | 0.823259 | 300 |
| `moran_i` | `34_MERFISH_Human_cortex` | 0.983020 | 0.403140 | 300 |
| `moran_i` | `49_STARmap_Wang2018_2D_zstep10_0` | 0.978889 | 0.487606 | 300 |
| `spanve` | `01_10x_Visium_mouse_brain` | 0.985515 | 0.578298 | 300 |
| `spanve` | `21_slide_seqv2_Mouse_Olfactory_Bulb` | 0.985283 | 0.542593 | 210 |
| `spanve` | `32_10x_Xenium_Human_Colon_Cancer` | 0.994260 | 0.763025 | 300 |
| `spanve` | `34_MERFISH_Human_cortex` | 0.965016 | 0.228241 | 300 |
| `spanve` | `49_STARmap_Wang2018_2D_zstep10_0` | 0.932154 | -0.107702 | 300 |

The Spanve STARmap result is a real limitation signal for the current bounded adapter run, not a hidden success. It should be inspected before using Spanve as a general first-choice SVG tool.

nnSVG single-dataset smoke:

```text
outputs/svg_contract_trial_20260603_execute/nnsvg_01_mouse_brain/
```

Metric result:

| metric | value |
|---|---:|
| join key | `feature_name:gene_id` |
| joined rows | 100 |
| auPRC | 0.995428 |
| Kendall | 0.705387 |

The single-dataset smoke established Docker/R adapter viability before the later 5-dataset batch run.

nnSVG 5-dataset batch output:

```text
outputs/svg_contract_trial_20260603_execute_batch_nnsvg_100/
```

Batch command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/run_svg_contract_trial.py \
  --mode execute-batch \
  --asset-root data/derived/svg_trial_assets \
  --out-dir outputs/svg_contract_trial_20260603_execute_batch_nnsvg_100 \
  --datasets 01_10x_Visium_mouse_brain 21_slide_seqv2_Mouse_Olfactory_Bulb 32_10x_Xenium_Human_Colon_Cancer 34_MERFISH_Human_cortex 49_STARmap_Wang2018_2D_zstep10_0 \
  --tools nnsvg \
  --truth-methods nnSVG \
  --max-genes 100 \
  --seed 13 \
  --per-run-timeout-seconds 900
```

Batch result:

| method | mean auPRC | mean Kendall | n | failed |
|---|---:|---:|---:|---:|
| `nnsvg` | 0.987698 | 0.661717 | 5 | 0 |

Per-dataset nnSVG metrics:

| dataset | auPRC | Kendall | joined rows |
|---|---:|---:|---:|
| `01_10x_Visium_mouse_brain` | 0.995428 | 0.705387 | 100 |
| `21_slide_seqv2_Mouse_Olfactory_Bulb` | 0.997499 | 0.725492 | 100 |
| `32_10x_Xenium_Human_Colon_Cancer` | 0.966128 | 0.496595 | 100 |
| `34_MERFISH_Human_cortex` | 0.981939 | 0.491546 | 100 |
| `49_STARmap_Wang2018_2D_zstep10_0` | 0.997494 | 0.889563 | 100 |

SPARK-X 5-dataset batch output:

```text
outputs/svg_contract_trial_20260603_execute_batch_sparkx_100/
```

Batch command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/run_svg_contract_trial.py \
  --mode execute-batch \
  --asset-root data/derived/svg_trial_assets \
  --out-dir outputs/svg_contract_trial_20260603_execute_batch_sparkx_100 \
  --datasets 01_10x_Visium_mouse_brain 21_slide_seqv2_Mouse_Olfactory_Bulb 32_10x_Xenium_Human_Colon_Cancer 34_MERFISH_Human_cortex 49_STARmap_Wang2018_2D_zstep10_0 \
  --tools sparkx \
  --truth-methods SPARK-X \
  --max-genes 100 \
  --seed 13 \
  --per-run-timeout-seconds 900
```

SPARK-X adapter note: the package documentation describes `count_in` as `n x p`, but the function implementation treats rows as genes and columns as cells. The adapter therefore writes a genes-by-spots count matrix. Scoring joins adapter `feature_name` to benchmark `Row.names`; joining on base `gene` would be invalid because simulated feature variants share the same base gene.

Batch result:

| method | mean auPRC | mean Kendall | n | failed |
|---|---:|---:|---:|---:|
| `sparkx` | 0.997347 | 0.709031 | 5 | 0 |

Per-dataset SPARK-X metrics:

| dataset | auPRC | Kendall | joined rows |
|---|---:|---:|---:|
| `01_10x_Visium_mouse_brain` | 0.996472 | 0.600321 | 100 |
| `21_slide_seqv2_Mouse_Olfactory_Bulb` | 0.997997 | 0.685084 | 100 |
| `32_10x_Xenium_Human_Colon_Cancer` | 0.998231 | 0.748029 | 100 |
| `34_MERFISH_Human_cortex` | 0.996431 | 0.674897 | 100 |
| `49_STARmap_Wang2018_2D_zstep10_0` | 0.997603 | 0.836823 | 100 |

Execution-only comparison across currently connected adapters:

| rank by mean auPRC | method | mean auPRC | mean Kendall | evidence |
|---:|---|---:|---:|---|
| 1 | `sparkx` | 0.997347 | 0.709031 | 5 datasets, max 100 genes |
| 2 | `moran_i` | 0.988432 | 0.647213 | 5 datasets, max 300 genes |
| 3 | `nnsvg` | 0.987698 | 0.661717 | 5 datasets, max 100 genes, higher runtime cost |
| 4 | `spanve` | 0.972446 | 0.400891 | 5 datasets, max 300 genes |

In this bounded execution run, `sparkx` is currently strongest by both mean auPRC and mean Kendall. These are execution metrics only; do not mix them with replay leaderboard scores.

Original SPARK partial batch output:

```text
outputs/svg_contract_trial_20260603_execute_batch_spark_60/
```

Result:

| method | mean auPRC | mean Kendall | completed | failed |
|---|---:|---:|---:|---:|
| `spark` | 0.942797 | 0.256340 | 2 | 3 |

Per-dataset SPARK status:

| dataset | status | auPRC | Kendall | note |
|---|---|---:|---:|---|
| `01_10x_Visium_mouse_brain` | completed | 0.982456 | 0.308261 | 60 joined genes |
| `21_slide_seqv2_Mouse_Olfactory_Bulb` | failed | | | timed out after 900 seconds |
| `32_10x_Xenium_Human_Colon_Cancer` | failed | | | timed out after 900 seconds |
| `34_MERFISH_Human_cortex` | failed | | | timed out after 900 seconds |
| `49_STARmap_Wang2018_2D_zstep10_0` | completed | 0.903139 | 0.204420 | 60 joined genes |

Original SPARK is therefore connected but not suitable as a default automatic SVG candidate under the current bounded runtime policy.

## Tool Selection Report

Deterministic first-pass SVG selector:

```text
src/spatial_explorer/core5/svg_tool_selection.py
```

Generated report:

```text
outputs/svg_contract_trial_20260603_execute/svg_tool_selection_report.v1.json
```

Current candidates:

| rank | tool | reason |
|---:|---|---|
| 1 | `moran_i` | available, fast baseline, benchmark-compatible, feature-name truth join supported |
| 2 | `sparkx` | available through host R SPARK, validated on five SVG contract datasets, best current execution means, feature-name to Row.names truth join supported |
| 3 | `spanve` | available, validated on five SVG contract datasets, benchmark `ent` score compatible, feature-name truth join supported |
| 4 | `nnsvg` | available through Core5 R Docker, validated on five SVG contract datasets, strong Kendall, higher runtime cost |
| 5 | `spark` | available through host R SPARK, partial 2/5 batch, high timeout rate under bounded contract trial |

Blocked for this contract stage:

```text
SpatialDE2, SpatialDE, SOMDE, scGCO,
SpaGCN, SpaGFT, GPcounts, Sepal, BOOST-GP
```

These tools are collected in the SVG resource pool, but their adapters are not yet connected to `svg_contract_trial`.

## Validation

Current SVG tests:

```bash
/home/indulge/envs/spatial-explorer/bin/python -m pytest \
  tests/test_svg_contract_trial.py \
  tests/test_svg_metrics.py \
  tests/test_svg_trial_manifest.py \
  tests/test_svg_trial_extraction.py \
  -q
```

Latest result:

```text
31 passed
```

## Next Gates

1. Add the next executable SVG adapter only after import/runtime verification.
2. Compare adapter-generated metrics against replay leaderboard without mixing replay and execution evidence.
3. Only after SVG adapter metrics are stable, connect SVG selector output to planner/agent integration.
