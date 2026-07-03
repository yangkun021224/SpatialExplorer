# SpatialExplorer

SpatialExplorer is an **autonomous, extensible LLM-agent framework for spatial-transcriptomics
analysis**. Given a dataset — with no ground truth and no leaderboard — the agent plans the
analysis, selects an appropriate tool for each step, runs it, adapts the configuration to the
data, and produces a result with a calibrated confidence, end to end (`run_agent.py --core8-pipeline`).

**Extensible by design.** The framework ships with **8 built-in analysis functions** — quality
control, spatial-domain detection, spatially-variable-gene detection, cell-type annotation,
deconvolution, cell–cell communication, pathway enrichment, and gene-regulatory-network inference
— but is **not limited to them**. The same *plan → select → run → assess* mechanism drives an open
tool catalog: register a new tool or a new analysis function, and the agent can select and
orchestrate it automatically. The eight functions are a starting set, not a boundary.

## Capabilities

- **Autonomous tool selection** — for each step the agent selects a method from its catalog using
  data-driven, ground-truth-free signals, then executes it.
- **Adaptive configuration with self-acceptance** — it tunes a method to the data, evaluates the
  change without ground truth, keeps only validated improvements, and otherwise reverts to a safe default.
- **Calibrated confidence** — every result carries a confidence derived from ground-truth-free
  quality signals, so the report states how far it can be trusted.

The framework has been evaluated on a 19-dataset benchmark across 9 analysis tasks; the
quantitative results and the methodological contribution are presented in the accompanying paper.

## Reproduction

**Full step-by-step guide: [`docs/REPRODUCE_run19.md`](docs/REPRODUCE_run19.md)** (prerequisites, archive
placement, environment restore, config, run, verify). Quick version below.

Code is in this repo (archive 1); the large artifacts are on Google Drive:

| # | Archive (`.tar.gz`) | Size | Extract to | Link |
|---|---|---|---|---|
| 1 | `SpatialExplorer_1_code_6019ff3.tar.gz` | 3.3M | (use this git repo — same code) | this repo |
| 2 | `SpatialExplorer_2_env.tar.gz` | 16G | → `SpatialExplorer_Core8_Reproducible_Package_20260621/` (restore env) | [Drive](https://drive.google.com/file/d/1tArCeVZEvQ8aRfY9gRHZldsQNFFKsA49/view?usp=sharing) |
| 3 | `SpatialExplorer_3_data.tar.gz` | 111G | project root → `data/` | [Drive](https://drive.google.com/file/d/12g3tGRdFPPD-zarCd9tVUI9WVJtngg-c/view?usp=sharing) |
| 4 | `SpatialExplorer_4_vendor.tar.gz` | 2.8G | project root → `vendor/` | [Drive](https://drive.google.com/file/d/1v3tPjJilWH_9rEUWC7C0FMazXxNCC6zp/view?usp=sharing) |
| 5 | `SpatialExplorer_5_tools.tar.gz` | 21G | project root → `tools/` | [Drive](https://drive.google.com/file/d/1FUGQm49fbNpXE3wt12USxwm9d9priZ8C/view?usp=sharing) |
| 6 | `SpatialExplorer_6_baselines.tar.gz` | 1.1G | project root → `baselines/` | [Drive](https://drive.google.com/file/d/1AevZZYCcTqkO4IV9pNvwCM4-8Ls4jLe6/view?usp=sharing) |
| 7 | `SpatialExplorer_7_results.tar.gz` | 4.2G | `outputs/` → `outputs/final_19_benchmark/` | [Drive](https://drive.google.com/file/d/1I9v7oN9g8P76WxUmVWgBBETbwsrmLh6m/view?usp=sharing) |

**Which archives to download** (details + gdown block in the [guide](docs/REPRODUCE_run19.md)):
- **Reproduce the run19 paper benchmark** → `2` (env) + `3` (data) + `4` (vendor) [+ `5` tools]
- **Run the tool on your own data** (no paper reproduction) → `2` (env) + `4` (vendor) [+ `5`] — **skip `3`**
- **Just view the results** → nothing (numbers in `docs/tier2/run19_final_results.md`); or `7` for the reference output files
- **Run competitor baselines yourself** → add `6`

```bash
# Quick start (environment restore details in the guide, §5)
git clone https://github.com/yangkun021224/SpatialExplorer.git && cd SpatialExplorer
git checkout freeze-run19-20260625
tar xzf SpatialExplorer_3_data.tar.gz   -C .          # -> data/
tar xzf SpatialExplorer_4_vendor.tar.gz -C .          # -> vendor/
tar xzf SpatialExplorer_5_tools.tar.gz  -C .          # -> tools/
tar xzf SpatialExplorer_2_env.tar.gz                  # then restore env -> ~/envs/spatial-explorer (guide §5)
cp .env.local.example .env.local                      # add your own LLM API keys + model
export PYTHONPATH=src
~/envs/spatial-explorer/bin/python3 scripts/run19_driver.py
```

Prerequisites: Linux/WSL + NVIDIA GPU + your own LLM API keys (`.env.local` from `.env.local.example`).

## Documentation

- **[`docs/REPRODUCE_run19.md`](docs/REPRODUCE_run19.md)** — full reproduction & usage guide: which
  archives to download for each use case, environment restore, configuration, and running the
  benchmark or your own data.
- **[`docs/ARCHITECTURE_DATA_SEPARATION.md`](docs/ARCHITECTURE_DATA_SEPARATION.md)** — how code, data,
  tools, and environment are separated (and why `data/` is optional for running on your own data).

## Notes

- `data/`, `outputs/`, and vendored caches are **not** part of the portable source tree
  (`outputs/` is gitignored and regenerable).
- **`data/` is optional for running on your own data** — the tools resolve their resources from the
  environment package and `vendor/`, so the benchmark `data/` archive is only needed to reproduce the
  benchmark. (Cell-type annotation and deconvolution require a user-provided `--reference-h5ad`.)
  See `docs/ARCHITECTURE_DATA_SEPARATION.md`.
- Runtime interpreter: `~/envs/spatial-explorer/bin/python3` (`PYTHONPATH=src`).
- Environment package: `SpatialExplorer_Core8_Reproducible_Package_20260621/` (16 GB, hosted
  externally); freeze notes under `docs/environment_freeze/`.
