# Core5 Smoke Tests

更新时间：2026-06-03 13:10 CST

This document records the first real smoke-test layer for the five core functions beyond SDD.

## Scope

These are environment/interface smoke tests, not paper benchmark reproductions.

| function | smoke tool/path | input | output |
|---|---|---|---|
| QC | manual Scanpy-compatible QC metrics | DLPFC 151673 h5ad | `qc_result.v1.json` |
| SVG | Squidpy Moran's I | DLPFC 151673 h5ad, 500 HVGs | `svg_result.v1.csv/json` |
| Pathway | GSEApy prerank | SVG ranked genes + local Hallmark GMT | `pathway_result.v1.csv/json` |
| Deconvolution | Tangram | BenchmarkST human breast cancer scRNA + spatial subset | `deconvolution_result.v1.csv/json` |
| Cell Communication | COMMOT import + LR coexpression smoke | IPMN_LG1 expression CSV | `cci_result.v1.csv/json` |

Latest Docker representative output:

```text
outputs/core5_smoke_20260603_docker_representative/
```

Summary:

| function | status | key metric |
|---|---|---|
| QC | passed | median genes/spot `2113` |
| SVG | passed | 500 genes ranked; top gene `SCGB2A2` |
| Pathway | passed | 32 Hallmark pathways returned |
| Deconvolution | passed | Tangram matrix `40 x 120`, 300 genes requested |
| Cell Communication | passed | 8 LR candidates, 19377 genes scanned |

Validation summary:

```text
core5_smoke_summary.v1.json statuses: 5/5 passed
core5_result_contract.v1.json status: passed, results: 5
output size: 216K
execution route: Docker, `spatialexplorer/core5-python:latest`
```

Reproduction check:

```text
outputs/core5_smoke_20260603_docker_runner_full/
core5_smoke_summary.v1.json statuses: 5/5 passed
```

## Reproduce

```bash
cd /mnt/f/resource/spatialexplorer_standalone

docker run -i --rm \
  -e MPLBACKEND=Agg \
  -e QT_QPA_PLATFORM=offscreen \
  -e OMP_NUM_THREADS=8 \
  -e OPENBLAS_NUM_THREADS=8 \
  -e MKL_NUM_THREADS=8 \
  -v /mnt/f/resource/spatialexplorer_standalone:/workspace \
  -w /workspace \
  spatialexplorer/core5-python:latest \
  python scripts/run_core5_smoke.py \
    --out-root outputs/core5_smoke_20260603_docker_representative \
    --functions qc svg pathway deconvolution cell_communication
```

`scripts/run_core5_smoke.py` now loads `src/spatial_explorer/core5/smoke.py` by
file path to avoid importing the top-level agent package and its LLM dependencies
inside the smoke container.

Build the lightweight result contract from retained smoke outputs:

```bash
cd /mnt/f/resource/spatialexplorer_standalone
/home/indulge/envs/spatial-explorer/bin/python \
  scripts/build_core5_result_contract.py \
  outputs/core5_smoke_20260603_docker_representative
```

The contract builder also uses file-path loading, so it can parse existing JSON
outputs without importing the top-level agent package, LiteLLM, or GUI-linked
scientific packages.

The smoke environment sets:

```text
MPLBACKEND=Agg
QT_QPA_PLATFORM=offscreen
```

This is required in headless WSL sessions because Squidpy's import chain can initialize Qt.

## Important Limits

- Deconvolution uses a tiny Tangram subset; it proves execution, not benchmark accuracy.
- Cell Communication verifies COMMOT import and a real LR coexpression smoke; full COMMOT optimal-transport CCI is still a follow-up.
- Pathway uses local GMT evidence from extracted GSEApy resources, avoiding network dependency.
- `core5_result_contract.v1` makes these outputs agent-readable, but it is not yet a full per-function runtime selector or result arbiter.
- These outputs are the base layer for Phase 2 agent tool-selection trials.

## Environment Follow-Up

After Docker environment cleanup on 2026-06-03:

- `spatialexplorer/core5-python:latest` is the active route for this representative smoke.
- `spatialexplorer/core5-python-legacy-svg:latest` is ready for legacy SVG tools (`SpatialDE`, `somde`, `scGCO`, `pygco`).
- `spatialexplorer/core5-r-apt:latest` is ready for R/Bioconductor/CARD tools (`GSVA`, `SpatialExperiment`, `nnSVG`, `CARD`).
- `spatialexplorer/core5-r-giotto:latest` is ready for local Giotto suite smoke/imports. The available main Giotto archive is `Giotto 1.1.2`.
- Host-level probes are advisory only; tool execution should use the Docker routes recorded in `docs/CORE5_ENVIRONMENT_STATUS.md`.
