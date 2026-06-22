# SpatialExplorer

A blind, autonomous LLM-agent framework that runs the **8 core spatial-transcriptomics
functions** end-to-end (`run_agent.py --core8-pipeline`) on novel data **with no ground
truth**. The agent selects tools, runs them, and self-assesses — without peeking at
answers or leaderboards.

**Positioning (honest, 2026-06-22):** the innovation is *blind capability* — selecting the
right tool, adapting its configuration to the data, and calibrating confidence — all without
ground truth. Benchmarks are a **capability certificate**, not the goal. Verdict on the 9
benchmark metrics: **8/9 match-or-beat-or-close** (cell_type-hypothalamic beats STAMapper
0.8837>0.863; CCI-MOSTA improved 0.21→0.392 via a species-bug fix). The defensible claim is
**"blind selection matches SOTA, beats where information allows, safely reverts where it can't."**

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
