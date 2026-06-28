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

## Reproduction archives (download · ★ fill in links)

Code is in this repo; large artifacts are hosted externally. Full guide: **`docs/REPRODUCE_run19.md`**.

| # | Archive (`.tar.gz`) | Contents | Size | Link |
|---|---|---|---|---|
| 1 | `SpatialExplorer_run19_1_code_fe5d25c.tar.gz` | Frozen code (= this repo, tag `freeze-run19-20260625`) | 3.2M | this repo / ★ `____` |
| 2 | `SpatialExplorer_run19_2_env.tar.gz` | Tool environments (Python/R/conda + Docker/lock) | 16G | ★ `____` |
| 3 | `SpatialExplorer_run19_3_data.tar.gz` | Benchmark data (12 DLPFC + 7 + 3 refs) | 104G | ★ `____` |
| 4 | `SpatialExplorer_run19_4_vendor.tar.gz` | Tool resources/source | 2.8G | ★ `____` |
| 5 | `SpatialExplorer_run19_5_tools.tar.gz` | Extended tool ecosystem | 21G | ★ `____` |
| 6 | `SpatialExplorer_run19_6_baselines.tar.gz` | Competitor baselines | 1.1G | ★ `____` |
| 7 | `SpatialExplorer_run19_7_results.tar.gz` | run19 official results (for comparison) | 2.7G | ★ `____` |

Minimal reproduce = **1+2+3+4** (+5 recommended). Run on **your own data** = **1+2+4** + your h5ad (no #3). Prereqs: Linux/WSL + NVIDIA GPU + your own LLM API keys (`.env.local` from `.env.local.example`).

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
