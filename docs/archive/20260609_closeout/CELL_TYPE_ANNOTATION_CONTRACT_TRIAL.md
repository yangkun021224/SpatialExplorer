# Cell Type Annotation Contract Trial

更新时间：2026-06-06

## Scope

This document records the Cell Type Annotation single-function contract trial
setup and retained Agent direct-template evidence. It is not a full Core8
leaderboard claim.

## Assets

Controlled extraction output:

```text
data/derived/cell_type_annotation_trial_assets/
```

Selected benchmark datasets:

| dataset | reference | spatial trial | truth column | paper baseline |
|---|---|---|---|---|
| `MERFISH_hypothalamic` | `hypothalamic_sc.h5ad` | `MERFISH_hypothalamic_1.h5ad` | `celltype` | STAMapper Accuracy `0.863` |
| `MERFISH_retina` | `mouse_LD_P60.h5ad` | `DV1.h5ad` | `celltype` | STAMapper median Accuracy approx `0.90` |

Truth CSVs:

```text
data/derived/cell_type_annotation_trials/truth/
```

Trial manifest:

```text
data/derived/cell_type_annotation_trials/cell_type_annotation_trial_manifest.json
```

## Metrics

Implemented metric helper:

```text
src/spatial_explorer/core5/cell_type_metrics.py
```

Metrics:

| metric | direction |
|---|---:|
| Accuracy | up |
| Macro F1 | up |
| Weighted F1 | up |

## Adapter Smoke

Adapter:

```text
src/spatial_explorer/core5/cell_type_adapters.py
```

Current connected adapters/routes:

| adapter | route | status |
|---|---|---|
| `celltypist` | local Python, train bounded reference model then annotate spatial h5ad | passed retina DV1 smoke |
| `rctd` | Rscript + spacexr/RCTD, dominant `first_type` as annotation proxy | passed bounded retina DV1 interface smoke |
| `scanvi` | local Python scVI pretrain + scANVI semi-supervised label transfer | passed bounded retina DV1 interface smoke |
| `stamapper` | isolated `.venvs/stamapper` Python, STAMapper `pipeline.training` then `obs.csv` normalization | passed bounded retina DV1 interface smoke |
| `singler` | Rscript + SingleR on bounded reference/spatial matrices | passed retina DV1 smoke |
| `tangram` | local Python Tangram cluster-mode mapping + projected annotation probabilities | passed bounded retina DV1 interface smoke |
| `scanpy` | local Python `scanpy.tl.ingest` reference label transfer | retained Agent direct-template evidence |
| `seurat` | Rscript + Seurat `FindTransferAnchors`/`TransferData` reference label transfer | retained Agent direct-template evidence |
| `sctype` | Rscript + scType marker database scoring | retained Agent direct-template evidence; not reference-atlas transfer |

Example smoke command:

```text
outputs/cell_type_annotation_trial_20260603_celltypist_retina_dv1_smoke/
```

Command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/run_cell_type_annotation_trial.py \
  --tool celltypist \
  --reference-h5ad data/derived/cell_type_annotation_trial_assets/MERFISH_retina/scRNA/mouse_LD_P60.h5ad \
  --spatial-h5ad data/derived/cell_type_annotation_trial_assets/MERFISH_retina/spatial/DV1.h5ad \
  --truth-csv data/derived/cell_type_annotation_trials/truth/MERFISH_retina_DV1_truth.csv \
  --out-dir outputs/cell_type_annotation_trial_20260603_celltypist_retina_dv1_smoke \
  --label-column celltype \
  --max-genes 300 \
  --max-reference-cells 3000
```

Result:

| tool | dataset | Accuracy | Macro F1 | Weighted F1 | joined cells |
|---|---|---:|---:|---:|---:|
| `celltypist` | `MERFISH_retina/DV1` | 0.553588 | 0.295877 | 0.530036 | 10842 |
| `singler` | `MERFISH_retina/DV1` | 0.709371 | 0.354024 | 0.738253 | 10842 |
| `stamapper` | `MERFISH_retina/DV1` bounded interface smoke | 0.242000 | 0.055760 | 0.094458 | 500 |
| `scanvi` | `MERFISH_retina/DV1` bounded interface smoke | 0.258000 | 0.112558 | 0.160980 | 500 |
| `rctd` | `MERFISH_retina/DV1` bounded interface smoke | 0.750000 | 0.383617 | 0.770508 | 200 |
| `tangram` | `MERFISH_retina/DV1` bounded interface smoke | 0.272000 | 0.162736 | 0.323840 | 500 |

These are smoke results with bounded local/reference-based runs. The STAMapper row used `epochs=2`, `max_reference_cells=500`, `max_spatial_cells=500`, and `max_genes=80`; the scANVI row used `scvi_epochs=1`, `scanvi_epochs=1`, `max_reference_cells=500`, `max_spatial_cells=500`, and `max_genes=80`; the RCTD row used `max_reference_cells=300`, `max_spatial_cells=200`, and `max_genes=300`; the Tangram row used `epochs=10`, `max_reference_cells=500`, `max_spatial_cells=500`, and `max_genes=80`. These bounded rows validate the execution contract only and should not be compared as final optimized benchmark runs.

## Bounded Batch Runner

Batch runner:

```text
src/spatial_explorer/core5/cell_type_trial.py
scripts/run_cell_type_annotation_trial.py --mode batch
```

Recommended bounded two-trial command:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/run_cell_type_annotation_trial.py \
  --mode batch \
  --manifest data/derived/cell_type_annotation_trials/cell_type_annotation_trial_manifest.json \
  --out-dir outputs/cell_type_annotation_trial_<date>_bounded_core6 \
  --tools celltypist singler stamapper scanvi rctd tangram scanpy seurat sctype \
  --max-genes 300 \
  --max-reference-cells 3000 \
  --budget-preset bounded_core6 \
  --per-run-timeout-seconds 3000
```

`bounded_core6` keeps the batch runner tool-aware:

| tool | budget behavior |
|---|---|
| `celltypist`, `singler` | capped at `max_genes<=300`, `max_reference_cells<=3000` |
| `stamapper` | `max_genes=80`, `max_reference_cells=500`, `epochs=2`, `max_spatial_cells=500` |
| `scanvi` | `max_genes=80`, `max_reference_cells=500`, `scVI/scANVI epochs=1`, `max_spatial_cells=500` |
| `tangram` | `max_genes=80`, `max_reference_cells=500`, `epochs=10`, `max_spatial_cells=500` |
| `rctd` | at least `max_genes=2000`, `max_reference_cells=5000`, `max_spatial_cells=200` |
| `scanpy`, `seurat`, `sctype` | bounded Agent route evidence exists; use conservative caps matching the single-function contract |

Recommended evidence-backed command after the budget ladder:

```bash
/home/indulge/envs/spatial-explorer/bin/python scripts/run_cell_type_annotation_trial.py \
  --mode batch \
  --manifest data/derived/cell_type_annotation_trials/cell_type_annotation_trial_manifest.json \
  --out-dir outputs/cell_type_annotation_trial_<date>_recommended_v1 \
  --tools celltypist singler stamapper scanvi rctd tangram scanpy seurat sctype \
  --max-genes 300 \
  --max-reference-cells 3000 \
  --budget-preset recommended_v1 \
  --per-run-timeout-seconds 6000
```

`recommended_v1` uses the current ladder evidence:

| tool | recommended behavior |
|---|---|
| `celltypist`, `singler` | bounded reference transfer with up to 300 genes and 3000 reference cells |
| `rctd` | DE-safe RCTD policy: at least 2000 genes, 5000 reference cells, 200 spatial cells |
| `scanvi` | high ladder: 300 genes, 3000 reference cells, 2000 spatial cells, 10+10 epochs |
| `tangram` | medium ladder: 150 genes, 1000 reference cells, 1000 spatial cells, 50 epochs |
| `stamapper` | medium ladder: 150 genes, 1000 reference cells, 1000 spatial cells, 5 epochs |
| `scanpy`, `seurat` | retained single-function Agent direct-template reference-transfer evidence on bounded retina DV1 |
| `sctype` | retained single-function Agent direct-template marker-database evidence; its 0.0 retina DV1 metrics are not reference-transfer performance evidence |

Current bounded batch evidence:

```text
outputs/cell_type_annotation_trial_20260603_bounded_core6_clean/
outputs/cell_type_annotation_trial_20260603_medium_ladder_stamapper_scanvi_tangram/
outputs/cell_type_annotation_trial_20260603_high_ladder_stamapper_scanvi_tangram/
```

This clean batch used `--budget-preset bounded_core6` and completed all 12 tool x trial runs with 0 failures and 0 timeouts in 329.92 seconds.

Current best bounded/interface evidence by trial:

| trial | tool | Accuracy | Macro F1 | Weighted F1 | joined cells | note |
|---|---|---:|---:|---:|---:|---|
| hypothalamic slice 1 | `singler` | 0.850760 | 0.579800 | 0.854362 | 64373 | bounded reference, full spatial join |
| hypothalamic slice 1 | `rctd` | 0.745000 | 0.595680 | 0.746687 | 200 | required `max_genes=2000`, `max_reference_cells=5000`, `max_spatial_cells=200` |
| hypothalamic slice 1 | `celltypist` | 0.732170 | 0.485564 | 0.735503 | 64373 | small-sample SGD fallback |
| hypothalamic slice 1 | `scanvi` | 0.292000 | 0.096246 | 0.232790 | 500 | bounded interface smoke |
| hypothalamic slice 1 | `tangram` | 0.264000 | 0.189570 | 0.307050 | 500 | bounded interface smoke |
| hypothalamic slice 1 | `stamapper` | 0.106000 | 0.021298 | 0.020318 | 500 | bounded interface smoke; needs higher-budget check |
| retina DV1 | `rctd` | 0.825000 | 0.582256 | 0.833986 | 200 | bounded interface smoke |
| retina DV1 | `singler` | 0.709371 | 0.354024 | 0.738253 | 10842 | bounded reference, full spatial join |
| retina DV1 | `celltypist` | 0.537078 | 0.244175 | 0.487031 | 10842 | bounded reference, full spatial join |
| retina DV1 | `stamapper` | 0.448000 | 0.175587 | 0.309649 | 500 | bounded interface smoke |
| retina DV1 | `scanvi` | 0.322000 | 0.123773 | 0.178090 | 500 | bounded interface smoke |
| retina DV1 | `tangram` | 0.272000 | 0.162736 | 0.323840 | 500 | bounded interface smoke |

Interpretation:

- These rows prove that the original six Cell Type Annotation adapters can be batch-orchestrated with timeout/failure recording.
- Additional retained Agent routes now exist for `scanpy`, `seurat`, and
  `sctype`. scType is marker database scoring, not reference-atlas transfer.
- They are not final optimized benchmark numbers. STAMapper, scANVI, Tangram, and RCTD rows are intentionally bounded to keep representative contract trials short.
- RCTD is budget-sensitive on hypothalamic data: `max_genes=80` and `max_genes=300` with `max_reference_cells=500` failed because fewer than 10 regression DE genes were found; increasing reference cells and genes resolved it.
- CellTypist now handles small bounded reference sets by disabling mini-batch SGD when fewer than 1000 reference cells are used.

## Budget Ladder Evidence

The first clean batch proves execution coverage. A follow-up ladder tested whether the lower-performing deep-learning adapters improve when the per-tool budget is increased.

| ladder | tools | budget | run status |
|---|---|---|---|
| `clean bounded_core6` | original six batch-orchestrated tools | mixed tool-specific bounded preset | 12/12 completed, 0 failed, 0 timeout |
| `medium` | `stamapper`, `scanvi`, `tangram` | `max_genes=150`, `max_reference_cells=1000`, `max_spatial_cells=1000`; STAMapper 5 epochs, scANVI 5+5 epochs, Tangram 50 epochs | 6/6 completed, 0 failed, 0 timeout |
| `high` | `stamapper`, `scanvi`, `tangram` | `max_genes=300`, `max_reference_cells=3000`, `max_spatial_cells=2000`; STAMapper 10 epochs, scANVI 10+10 epochs, Tangram 100 epochs | 6/6 completed, 0 failed, 0 timeout |

Accuracy by budget:

| trial | tool | clean | medium | high | current interpretation |
|---|---|---:|---:|---:|---|
| hypothalamic slice 1 | `scanvi` | 0.292000 | 0.517000 | 0.833500 | strong budget response; high is useful |
| hypothalamic slice 1 | `tangram` | 0.264000 | 0.629000 | 0.646000 | medium/high useful; high only small extra gain |
| hypothalamic slice 1 | `stamapper` | 0.106000 | 0.404000 | 0.415000 | improves but still below SingleR/scANVI/RCTD |
| retina DV1 | `scanvi` | 0.322000 | 0.683000 | 0.798000 | strong budget response; high is useful |
| retina DV1 | `tangram` | 0.272000 | 0.614000 | 0.605500 | medium appears enough; high did not improve Accuracy |
| retina DV1 | `stamapper` | 0.448000 | 0.530000 | 0.548000 | modest gain; needs adapter-specific investigation before larger runs |

Practical current policy:

- Use `bounded_core6` for fast execution coverage and failure detection.
- Prefer high-budget `scanvi` when runtime allows; it is the strongest budget-sensitive deep adapter in this trial.
- Prefer medium-budget `tangram` as the next efficient setting; high did not improve retina DV1.
- Do not scale STAMapper further blindly. Its metrics remain below SingleR/scANVI/RCTD on these two trials, so the next STAMapper work should inspect preprocessing/source expectations rather than only increasing epochs.

## Next Gates

1. Add Cell Type Annotation adapter evidence into tool selection and Planner/agent routing using the current policy above.
2. Thread Cell Type Annotation evidence into tool selection and Planner/agent routing.
3. Keep RCTD on a separate budget policy because it needs enough DE genes for `create.RCTD`.
