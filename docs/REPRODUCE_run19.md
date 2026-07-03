# Reproducing SpatialExplorer (run19)

This guide walks through a **full reproduction** of the official 19-dataset benchmark:
get the code, download and place the data/environment archives, configure your keys, and run.

> Expected results: [`docs/tier2/run19_final_results.md`](tier2/run19_final_results.md).
> Honest verdict over the 9 competition metrics: **5 beat-or-match · 3 defensible lags · 1 deferred**.

> **Note on code version.** `main` is now the **v2** snapshot (run19 + a cell_type consensus lift + the evolution
> campaign + SDD confidence calibration). The run19 benchmark **numbers stand** (v2 only changed the cell_type/
> deconv adapters — cell_type is now *better* — and added a confidence-label-only SDD calibration; all other
> benchmark code paths are byte-identical). For an **exact frozen-code** run19 reproduction, check out the tag:
> `git checkout freeze-run19-20260625`. Otherwise the current `main` reproduces run19-or-better.

---

## 1. Prerequisites

| Requirement | Notes |
|---|---|
| OS | Linux or **WSL2** (developed on Ubuntu 22.04) |
| GPU | **NVIDIA GPU with CUDA** (torch 2.3.1 + cu121); ~24 GB VRAM recommended |
| Disk | ~**210 GB** free (data 111 GB + tools 21 GB + env 16 GB + the rest) |
| Python | 3.11 (the main runtime env is a venv at `~/envs/spatial-explorer`) |
| conda/mamba | `micromamba` or `conda` (to restore satellite tool environments) |
| LLM API keys | **your own** keys for the orchestrator LLM (the author's keys are NOT distributed) |

---

## 2. Download the archives

Code is in this git repo. Everything large is hosted externally as 6 `.tar.gz` archives on Google Drive
(archive 1 = code = this repo; links + a `gdown` block are below the table).

| # | Archive | Size | Extract to → result | Needed for |
|---|---|---|---|---|
| 1 | `SpatialExplorer_1_code_6019ff3.tar.gz` | 3.3M | (use the git repo instead — same code) | code |
| 2 | `SpatialExplorer_2_env.tar.gz` | 16G | anywhere → `SpatialExplorer_Core8_Reproducible_Package_20260621/` | **required** |
| 3 | `SpatialExplorer_3_data.tar.gz` | 111G | **project root** → `data/` | required (skip if using your own data) |
| 4 | `SpatialExplorer_4_vendor.tar.gz` | 2.8G | **project root** → `vendor/` | **required** |
| 5 | `SpatialExplorer_5_tools.tar.gz` | 21G | **project root** → `tools/` | recommended |
| 6 | `SpatialExplorer_6_baselines.tar.gz` | 1.1G | **project root** → `baselines/` | optional (competitor baselines) |
| 7 | `SpatialExplorer_7_results.tar.gz` | 4.2G | `outputs/` → `outputs/final_19_benchmark/` | optional (reference results, full incl. adata caches) |

Download links (Google Drive) — archive 1 (code) is this git repo, no download needed:
- Archive 2 (env, 16G): https://drive.google.com/file/d/1tArCeVZEvQ8aRfY9gRHZldsQNFFKsA49/view?usp=sharing
- Archive 3 (data, 111G): https://drive.google.com/file/d/12g3tGRdFPPD-zarCd9tVUI9WVJtngg-c/view?usp=sharing
- Archive 4 (vendor, 2.8G): https://drive.google.com/file/d/1v3tPjJilWH_9rEUWC7C0FMazXxNCC6zp/view?usp=sharing
- Archive 5 (tools, 21G): https://drive.google.com/file/d/1FUGQm49fbNpXE3wt12USxwm9d9priZ8C/view?usp=sharing
- Archive 6 (baselines, 1.1G): https://drive.google.com/file/d/1AevZZYCcTqkO4IV9pNvwCM4-8Ls4jLe6/view?usp=sharing
- Archive 7 (results, 4.2G): https://drive.google.com/file/d/1I9v7oN9g8P76WxUmVWgBBETbwsrmLh6m/view?usp=sharing

These are large files — download with `gdown` (handles Google Drive's large-file confirm token):

```bash
pip install gdown
gdown 1tArCeVZEvQ8aRfY9gRHZldsQNFFKsA49 -O SpatialExplorer_2_env.tar.gz       # env       16G  (required)
gdown 12g3tGRdFPPD-zarCd9tVUI9WVJtngg-c -O SpatialExplorer_3_data.tar.gz      # data     111G  (required, skip if using your own data)
gdown 1v3tPjJilWH_9rEUWC7C0FMazXxNCC6zp -O SpatialExplorer_4_vendor.tar.gz    # vendor   2.8G  (required)
gdown 1FUGQm49fbNpXE3wt12USxwm9d9priZ8C -O SpatialExplorer_5_tools.tar.gz     # tools     21G  (recommended)
gdown 1AevZZYCcTqkO4IV9pNvwCM4-8Ls4jLe6 -O SpatialExplorer_6_baselines.tar.gz # baselines 1.1G (optional)
gdown 1I9v7oN9g8P76WxUmVWgBBETbwsrmLh6m -O SpatialExplorer_7_results.tar.gz   # results   4.2G (optional, reference)
```

### Which archives do I need? (pick by what you want to do)

Archive **1 (code)** = this git repo, always needed (not a download). The rest depend on your goal:

| Your goal | Download | Notes |
|---|---|---|
| **Just read the paper numbers** | *nothing* | all metrics are in `docs/tier2/run19_final_results.md` (already in this repo) |
| **Get the reference result files** (figures / reports to compare against) | **7** | archive 7 = `outputs/final_19_benchmark/` (the run19 outputs) |
| ⭐ **Reproduce the run19 paper benchmark** (re-run the 19 datasets) | **2 + 3 + 4** (+ **5** recommended) | 2=env, 3=benchmark data, 4=vendor tool-resources; 5=extended tools (some functions need it). Optionally +7 to diff. |
| ⭐ **Run the tool on YOUR OWN data** (no paper reproduction) | **2 + 4** (+ **5** recommended) | **skip 3** (you bring your own `.h5ad`) and skip 6/7. See §7. |
| **Also run the competitor baselines yourself** | **+ 6** | archive 6 = competitor methods; optional (their numbers are already reported) |

What each archive is: **2 env** (the Python runtime + tool environments — required to run anything) · **3 data**
(the benchmark datasets — only for reproducing run19) · **4 vendor** (resources/source the agent's tools call —
required to run the tools) · **5 tools** (extended ecosystem, e.g. baysor — recommended) · **6 baselines**
(competitor methods — optional) · **7 results** (reference outputs — optional, for comparison/viewing).

---

## 3. Get the code

```bash
git clone https://github.com/yangkun021224/SpatialExplorer.git SpatialExplorer_Standalone
cd SpatialExplorer_Standalone
git checkout freeze-run19-20260625      # the frozen run19 tag
```

From here on, `<project>` = this `SpatialExplorer_Standalone/` directory.

---

## 4. Place and extract the data archives

The data/vendor/tools/baselines archives already contain their correct top-level folder name, so
extract them **at the project root**:

```bash
cd <project>

tar xzf /path/to/SpatialExplorer_3_data.tar.gz      -C .          # -> <project>/data/
tar xzf /path/to/SpatialExplorer_4_vendor.tar.gz    -C .          # -> <project>/vendor/
tar xzf /path/to/SpatialExplorer_5_tools.tar.gz     -C .          # -> <project>/tools/
tar xzf /path/to/SpatialExplorer_6_baselines.tar.gz -C .          # -> <project>/baselines/  (full data; overwrites the light tracked copy)

mkdir -p outputs
tar xzf /path/to/SpatialExplorer_7_results.tar.gz   -C outputs/   # -> <project>/outputs/final_19_benchmark/  (reference)
```

Resulting layout:

```
SpatialExplorer_Standalone/
├── src/  run_agent.py  scripts/  config/  docs/   (from git)
├── data/        (archive 3 — benchmark datasets)
├── vendor/      (archive 4 — tool resources/source the agent calls)
├── tools/       (archive 5 — extended tool ecosystem, e.g. baysor)
├── baselines/   (archive 6 — competitor baselines)
└── outputs/
    └── final_19_benchmark/   (archive 7 — reference results to compare against)
```

---

## 5. Restore the runtime environment (archive 2)

```bash
tar xzf /path/to/SpatialExplorer_2_env.tar.gz       # -> SpatialExplorer_Core8_Reproducible_Package_20260621/
```

The main runtime interpreter is a **Python 3.11.15 venv at `~/envs/spatial-explorer`**. Two ways:

**Option A — restore the prebuilt environments (fastest).**
Follow `SpatialExplorer_Core8_Reproducible_Package_20260621/01_environment_specs/README.md`. It
restores the main env to `~/envs/spatial-explorer` and the satellite tool envs to their paths
(e.g. STAMapper to `<project>/.venvs/stamapper`). Verify with the package's `sha256` checks.

**Option B — rebuild from specs (clean / cross-machine).**
```bash
python3.11 -m venv ~/envs/spatial-explorer
~/envs/spatial-explorer/bin/pip install -r docs/tier2/run19_pip_freeze_full.txt   # 754 pkgs, torch 2.3.1+cu121
```
Satellite tool envs come from the conda lists / dockerfiles in the package's `01_environment_specs/`
and `baselines/envs/main_requirements.txt`. See also `docs/ENVIRONMENT_AND_REPRODUCING.md`.

> The prebuilt env embeds absolute paths; on a different machine prefer Option B.
> A **CUDA-capable NVIDIA GPU is required**.

---

## 6. Configure keys and run

```bash
cd <project>
cp .env.local.example .env.local
# Edit .env.local: set your own LLM API keys + model.
#   keys : SE_API_1_BASE/_KEY ... SE_API_5_BASE/_KEY
#   model: ANTHROPIC_MODEL=claude-sonnet-4-6
# (config/runtime.yaml is the app runtime config — paths/model — usually no change needed.)

export PYTHONPATH=src

# Full 19-dataset benchmark (serial; ~10–20 h; writes outputs/final_19_benchmark/<key>/;
# a *.DONE checkpoint per dataset means re-running resumes where it stopped):
setsid nohup ~/envs/spatial-explorer/bin/python3 scripts/run19_driver.py \
  > outputs/final_19_benchmark/driver.log 2>&1 &

# Or run a single dataset:
~/envs/spatial-explorer/bin/python3 run_agent.py --dataset dlpfc_151673 --core8-pipeline --benchmark
```

---

## 7. Run on your own data (archive 3 not needed)

- Reference scRNA (for cell_type / deconvolution): pass
  `--reference-h5ad <your.h5ad> --reference-label-column <cell-type-column>` (any path).
- Main spatial dataset: add one entry to the `DATASETS` registry in `run_agent.py`:
  ```python
  "my_data": {"h5ad_path": "data/.../mine.h5ad", "loader_kind": "h5ad_direct",
              "platform": "visium", "tissue_context": "...", "ground_truth_col": None},
  ```
  then: `~/envs/spatial-explorer/bin/python3 run_agent.py --dataset my_data --core8-pipeline`
  (no ground truth → fully blind: blind tool selection, blind K estimate, no scoring).

---

## 8. Verify

Compare your `outputs/final_19_benchmark/` against the reference results (archive 7) and the numbers
in [`docs/tier2/run19_final_results.md`](tier2/run19_final_results.md). STAMapper and CCI have
run-to-run randomness; matching within noise counts as a successful reproduction.

---

**Summary:** code (git) + archive 2 (env) + 3 (data) + 4 (vendor) [+ 5 tools] → set `.env.local` →
`PYTHONPATH=src python scripts/run19_driver.py`. Prerequisites: Linux/WSL + NVIDIA GPU + your own LLM keys.
