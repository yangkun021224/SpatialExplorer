# Reproducing SpatialExplorer run19 — Reproduction / New-data Setup Guide

> Code lives in this git repository; large artifacts (environment/data/tools/results) are hosted on cloud storage, see the table below (★ links to be filled in).
> Expected results: [`docs/tier2/run19_final_results.md`](tier2/run19_final_results.md). Honest verdict: **5 beat/match · 3 defensible lags · 1 deferred**.

## 0. Download manifest (7 archives · ★ fill in your links)
| # | Archive (.tar.gz) | Contents | Size | Download link | Reproduce | New data |
|---|---|---|---|---|---|---|
| 1 | `SpatialExplorer_1_code_fe5d25c.tar.gz` | Frozen code (= this git repository, tag `freeze-run19-20260625`) | 3.2M | git / `★____` | Required | Required |
| 2 | `SpatialExplorer_2_env.tar.gz` | Tool environments (Python/R/conda env tar + Docker/lock) | 16G | `★____` | Required | Required |
| 3 | `SpatialExplorer_3_data.tar.gz` | Benchmark data (12 DLPFC + 7 functional + 3 reference) | 104G | `★____` | Required | No (use your own) |
| 4 | `SpatialExplorer_4_vendor.tar.gz` | Tool resources/source (agent-invoked) | 2.8G | `★____` | Required | Required |
| 5 | `SpatialExplorer_5_tools.tar.gz` | Tool ecosystem (extensions) | 21G | `★____` | Recommended | Recommended |
| 6 | `SpatialExplorer_6_baselines.tar.gz` | Competitor baselines | 1.1G | `★____` | Optional | Optional |
| 7 | `SpatialExplorer_7_results.tar.gz` | run19 official results (for comparison) | 2.7G | `★____` | Comparison | No |

**Minimal reproduction = 1+2+3+4** (+ 5 recommended). **Run your own data = 1+2+4** (+ your own h5ad, archive 3 not needed).

## 1. Code
`git clone <★repo-URL>` then `git checkout freeze-run19-20260625`; **or** extract archive 1 (already the frozen code, use directly).

## 2. Environment (archive 2, choose one)
- **A. Same-path extraction (easiest)**: extract archive 2 → `archives/envs/*.tar.gz`, extracting each per the live_path in `MANIFEST.tsv` + verify with `sha256sum -c` (main→`~/envs/spatial-explorer`, stamapper→`<project>/.venvs/stamapper`, etc.).
- **B. Clean cross-machine rebuild**: use `01_environment_specs/dockerfiles/` or `env_specs/locks/*.conda-explicit.txt` inside archive 2; the main env can also be built with `pip install -r docs/tier2/run19_pip_freeze_full.txt` (754 packages, Python 3.11.15 / torch 2.3.1+cu121).
⚠️ The env contains absolute paths; if paths differ on another machine → use B. Requires an **NVIDIA GPU (CUDA)**.

## 3. Data (archive 3)
Extract to `<project>/data/`. The 3 reference h5ad paths are listed in `run19_final_results.md`. **This archive is not needed if you run your own data.**

## 4. Tool resources (archive 4 required, archive 5 recommended)
Extract vendor (archive 4) and tools (archive 5) into `<project>/`; or run `python scripts/extract_core5_tool_archives.py`.

## 5. Keys
`cp .env.local.example .env.local` → fill in your own 5× LLM keys + `ANTHROPIC_MODEL=claude-sonnet-4-6`. (The original author's keys are **not** distributed.)

## 6. Run
```bash
PYTHONPATH=src setsid nohup ~/envs/spatial-explorer/bin/python3 \
  scripts/run19_driver.py > outputs/final_19_benchmark/driver.log 2>&1 &
```
Serial + `.DONE` resume; ~10–20h. Expected numbers are in archive 7 / `run19_final_results.md` (STAMapper/CCI have run-to-run randomness; within ±noise counts as success).

## 7. Run your own new data (archive 3 not needed)
- Reference scRNA: `--reference-h5ad <your.h5ad> --reference-label-column <column-name>` (any path).
- Main spatial data: add an entry to `DATASETS` in `run_agent.py`:
  ```python
  "my_data": {"h5ad_path": "data/.../mine.h5ad", "loader_kind": "h5ad_direct",
              "platform": "visium", "tissue_context": "...", "ground_truth_col": None},
  ```
  Then `run_agent.py --dataset my_data --core8-pipeline` (no GT → blind run, blind K estimation, no scoring).

---
**Reproduction = archive 1 (code/or git) + 2 (environment) + 3 (data) + 4 (resources); run new data = 1+2+4 + your data. Prerequisites: Linux/WSL + NVIDIA GPU + your own LLM key.**
