# SpatialExplorer

SpatialExplorer is an **autonomous LLM-agent for spatial-transcriptomics analysis that works without ground
truth**. Given a dataset it plans the analysis, **selects the tools for each step blind** — without seeing the
answers for that dataset — runs them across R / Python / GPU environments, combines their outputs where they
complement each other, and reports each result with a ground-truth-free confidence
(`run_agent.py --core8-pipeline`).

It covers eight analysis functions — quality control, spatial-domain detection, spatially variable genes,
cell-type annotation, deconvolution, cell–cell communication, pathway enrichment and gene-regulatory networks —
and the same *plan → select → run → assess* loop drives an open tool catalog.

## What is new

- **Blind selection, learned by cross-validation.** The selection knowledge (which tool, and how many to merge,
  per platform) is learned by leave-one-out cross-validation on the other datasets of each benchmark and ships
  as plans under `src/spatial_explorer/resources/`.
- **Orchestration for complementarity.** Where tools complement each other, the agent merges them instead of
  picking one:
  - platform-aware rank merging for SVGs;
  - an equal-weight proportion ensemble for deconvolution;
  - a co-association consensus of every tool, restart and granularity rung, plus spatial smoothing, for spatial
    domains;
  - majority voting across members for cell types.
- **Safe end-to-end execution.**
  - The tools are aligned to each benchmark's own configuration.
  - Gates refuse to run when a prerequisite is missing, instead of inventing data.
  - A rank veto annotates each delivered partition with a calibration-free false-pass rate.

## Architecture and workflow

![SpatialExplorer profiles the input, selects and runs tools, combines their outputs by consensus, and generates reports.](docs/images/spatialexplorer-architecture.png)

## Running it

Linux or WSL, an NVIDIA GPU, and your own LLM API keys (`.env.local`, from `.env.local.example`; never commit it).

```bash
export PYTHONPATH=src
PY=~/envs/spatial-explorer/bin/python3

# one dataset from the registry, all functions it supports
$PY run_agent.py --dataset dlpfc151673_visium --core8-pipeline --benchmark --output-dir outputs/demo

# the 19-dataset run19 baseline (serial, resumable through <dataset>.DONE markers)
RUN19_OUT=outputs/run19_mine $PY -u scripts/run19_driver.py
```

- **Environments**: `docs/env/` has the exact package lists of every environment the code uses (`docs/env/README.md`).
  Their locations default to paths under `$HOME` and can be overridden (`src/spatial_explorer/env_paths.py`).
- **Data**: benchmark data live under `data/` (not in git). `REPRODUCE.md` lists the data archives; each benchmark's
  own release has the originals. For your own data `data/` is not needed. Cell-type annotation and deconvolution need
  a reference (`--reference-h5ad`).
- **Large datasets**: the spatial-domain step sets its own kernel time limit from the tools it admits.
  `SE_KERNEL_CELL_TIMEOUT_SEC` raises the executor's floor (default 7200 s).
- **Tests**: `$PY -m pytest tests` (all pass at this release; 35 are skipped without optional data or envs).

## Reproducing this release

`REPRODUCE.md` explains how to check every reported number from the saved results (minutes, no GPU) and how to rerun
the 19-dataset baseline. The archives are in the release's Google Drive folder, with `SHA256SUMS.txt`. They hold the
code at tag `freeze-release-20260930-p1`, the tool sources that are not in git, `data/` (129 GB), the results, and every
environment the code uses: 15 archives, 101.5 GB, listed with sizes and SHA-256 in
`docs/release/RELEASE_20260930.md`. Download the whole folder, then run `sha256sum -c SHA256SUMS.txt`.

Google Drive folder: <https://drive.google.com/drive/folders/1sb3jmiHYd35vaaA5VM_f5vMWsWG4c0uU?usp=drive_link> (public: anyone with the link can view and download)

| File | Size | Google Drive |
|---|---:|---|
| `REPRODUCE.md` | 8 KB | [download](https://drive.google.com/file/d/1ptE0G9On4E6QdA3lMbH4v5XRhanfTyWF/view?usp=drive_link) |
| `RELEASE_MANIFEST.md` | 6 KB | [download](https://drive.google.com/file/d/1iekr8yXk0_IqHTyiVZURMNRzaOnJpUKK/view?usp=drive_link) |
| `SHA256SUMS.txt` | 1 KB | [download](https://drive.google.com/file/d/1TD_BFGhXzPqY6BlM3MU7DpEreLxifqwb/view?usp=drive_link) |
| `SE_code_freeze-release-20260930-p1.tar.gz` | 5.0 MB | [download](https://drive.google.com/file/d/1OnXINbL4IwcaVcNROeGelDN4JNJLaOM-/view?usp=drive_link) |
| `SE_code_history_freeze-release-20260930-p1.bundle` | 20.6 MB | [download](https://drive.google.com/file/d/1poYTWOBC9SsZOoJYLk1Hnt6nxwIaKC3b/view?usp=drive_link) |
| `SE_repo_data_benchmarks.tar.zst` | 14.90 GB | [download](https://drive.google.com/file/d/19yIgzXUXfVEfUXxJY6t46qVM_njsM42E/view?usp=drive_link) |
| `SE_repo_data_functions.tar.zst` | 31.24 GB | [download](https://drive.google.com/file/d/18wzjLXNHqPs7J-Gp2t8sV6hDEP66LWgE/view?usp=drive_link) |
| `SE_repo_data_misc.tar.zst` | 832.9 MB | [download](https://drive.google.com/file/d/1DwozCmv5YuZSTDd3UTBkDwKegS_jew2B/view?usp=drive_link) |
| `SE_repo_env_venvs.tar.zst` | 2.63 GB | [download](https://drive.google.com/file/d/10CeyLPUbGrXvdx_7p7YGrhfdGefFHa_N/view?usp=drive_link) |
| `SE_repo_results_evidence.tar.zst` | 12.93 GB | [download](https://drive.google.com/file/d/1ZjnPU9TXJ3b8LvZzvKoBvxRJirhO4kzM/view?usp=drive_link) |
| `SE_repo_results_final19.tar.zst` | 6.97 GB | [download](https://drive.google.com/file/d/1f_RWUiljHxGow2TrFnrg44dU8vVko2JH/view?usp=drive_link) |
| `SE_repo_toolsrc.tar.zst` | 3.99 GB | [download](https://drive.google.com/file/d/19jYZWITbnm6l0uymVHiA-3f3u758pmi5/view?usp=drive_link) |
| `SE_home_env_R.tar.zst` | 6.99 GB | [download](https://drive.google.com/file/d/1DuQN-9PrLJK5tObgNXTFafwPmdLhXabs/view?usp=drive_link) |
| `SE_home_env_conda.tar.zst` | 11.73 GB | [download](https://drive.google.com/file/d/1bd6V96efyu1Igtg7XZ8T-lOOYsAI7Upy/view?usp=drive_link) |
| `SE_home_env_julia.tar.zst` | 1.56 GB | [download](https://drive.google.com/file/d/1ZDntpWLvHyBO-QEnRWdPGH6OrsZ7fGZT/view?usp=drive_link) |
| `SE_home_env_main.tar.zst` | 6.03 GB | [download](https://drive.google.com/file/d/18MCSOUOJrneolSZQYGg-JQbY0v0A7xKx/view?usp=drive_link) |
| `SE_home_env_uvtools.tar.zst` | 1.42 GB | [download](https://drive.google.com/file/d/1P8irE8pIaq84vKTgk5lyZ-tZUdhafwaS/view?usp=drive_link) |
| `SE_home_models.tar.zst` | 298.4 MB | [download](https://drive.google.com/file/d/1j9pHASF0BptT1oA7o4PJ2-felsAtz6L0/view?usp=drive_link) |

## Previous release

The June 2026 release is tag `freeze-run19-20260625`. Its archives (code `6019ff3`, environment, data, vendor,
tools, baselines, results) are on Google Drive:
[env](https://drive.google.com/file/d/1tArCeVZEvQ8aRfY9gRHZldsQNFFKsA49/view?usp=sharing),
[data](https://drive.google.com/file/d/12g3tGRdFPPD-zarCd9tVUI9WVJtngg-c/view?usp=sharing),
[vendor](https://drive.google.com/file/d/1v3tPjJilWH_9rEUWC7C0FMazXxNCC6zp/view?usp=sharing),
[tools](https://drive.google.com/file/d/1FUGQm49fbNpXE3wt12USxwm9d9priZ8C/view?usp=sharing),
[baselines](https://drive.google.com/file/d/1AevZZYCcTqkO4IV9pNvwCM4-8Ls4jLe6/view?usp=sharing),
[results](https://drive.google.com/file/d/1I9v7oN9g8P76WxUmVWgBBETbwsrmLh6m/view?usp=sharing).
They describe that release, not this one.

## License

MIT for the code of this project (`LICENSE`). Third-party code under `vendored/` keeps its own license
(`THIRD_PARTY_NOTICES.md`). The tools the agent runs are installed separately under their own licenses.
