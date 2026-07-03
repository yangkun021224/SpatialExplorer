# SpatialExplorer

A blind, autonomous LLM-agent framework that runs the **8 core spatial-transcriptomics
functions** end-to-end (`run_agent.py --core8-pipeline`) on novel data **with no ground
truth**. The agent selects tools, runs them, and self-assesses — without peeking at
answers or leaderboards.

**Positioning (honest):** the innovation is *blind capability* — selecting the right tool,
adapting its configuration to the data (zero-downside self-acceptance), and calibrating
confidence — all without ground truth. Benchmarks are a **capability certificate**, not the goal.
**Official run19 (19/19 on frozen code `freeze-run19-20260625`):** 9-benchmark verdict =
**5 beat-or-match · 3 defensible lags · 1 deferred** — SDD DLPFC-12 blind mean ARI 0.5814 > 0.557,
SVG beats HVG 17/18, cell_type retina 0.874 / hypothalamic 0.8578, honest deconv JSD 0.1476,
CCI-MOSTA 0.4638. Full results: `docs/tier2/run19_final_results.md`; innovation: `docs/tier2/innovation_statement.md`.
The defensible claim: **"blind selection matches SOTA, beats where information allows, safely reverts where it can't."**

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

Minimal reproduce = code + **2 + 3 + 4** (+5 recommended). Own data = code + **2 + 4** (no #3).
Prereqs: Linux/WSL + NVIDIA GPU + your own LLM API keys (`.env.local` from `.env.local.example`).

## Where to start (read in order)

1. **`docs/tier2/HANDOFF.md`** — the single resume doc (current phase, design, runtime).
2. `docs/tier2/benchmark_9_datasets.md` — authoritative 9-metric verdict.
3. `docs/tier2/` — Phase-24 evidence (P1 audit / P2.5 optimizer / P3 results / scorecard / calibration).
4. `task_plan.md` — forward plan (R3–R5).
5. `data/datasets/targets/` — the same-protocol leaderboard truth source.

## Boundaries

- `data/`, `outputs/`, `.venv/`, `.venvs/`, and vendored caches are **not** part of the
  portable source tree (`outputs/` is gitignored and regenerable).
- **`data/` is replaceable / deletable for tool use** — verified by an actual run with `data/`
  hidden (6/8 functions ran on external input; cell_type & deconvolution need a user
  `--reference-h5ad`). Tools resolve resources from the package + `vendor/`. See
  `docs/ARCHITECTURE_DATA_SEPARATION.md`.
- Runtime interpreter: `/home/indulge/envs/spatial-explorer/bin/python3` (`PYTHONPATH=src`).
- Environment reproduction package: `SpatialExplorer_Core8_Reproducible_Package_20260621/`
  (16 GB, kept outside this tree); freeze notes under `docs/environment_freeze/`.
- Discipline: ≤2 parallel GPU tasks, `nohup` long runs, commit per stage; never break
  blind selection, peek at ground truth, or swap datasets to inflate metrics.
