# CLAUDE.md — SpatialExplorer project rules for Claude Code

> Read this file first. Then `HANDOFF.md` for current tag / golden runs, and `PROJECT_STATUS.md` for the full architecture + module detail.

## Project positioning (updated 2026-05-27 — READ THIS FIRST)

SpatialExplorer is an **autonomous multi-platform spatial-transcriptomics analysis agent**. Its job:

1. **Input**: data in any of the **three supported platform formats** — Visium (10x), Xenium (single-cell), Stereo-seq (MOSTA).
2. **Auto-select**: the agent profiles the data and loads the appropriate tools for that platform.
3. **Output**: a complete analysis report (Jupyter notebook + figures + `result.json` with ARI/NMI).

**Success bar (lowered deliberately):** we do **NOT** need to beat SOTA / best-published numbers. We only need to show the agent's autonomous analysis is **competitive with an average/typical tool** — i.e. it produces a credible, non-degenerate result that demonstrates real analysis capability. Beating-the-baseline is no longer a goal.

**This supersedes** any older language about "超过所有论文基线 / beat all published baselines / Nature Methods headline ARI". Earlier docs (HANDOFF / PROJECT_STATUS / README, and the auto-memory `project-baseline-fidelity-audit`) framed the goal as out-performing published numbers — treat those as historical. The current goal is **breadth + autonomy**, not peak metric.

**P1 status:** the **three-platform end-to-end run is complete** — representative Visium DLPFC + **Xenium MS1** + Stereo-seq **MOSTA E11.5** all produced clean metrics. Next priority is small baseline comparison on Xenium/MOSTA, then planner/tool-selection cleanup for very large SDD runs. Do **NOT** sink time into single-platform metric optimization until those comparisons are in place.

> This project is fully independent of `/mnt/f/MetricImprover`. They are separate projects. Work here does not touch MetricImprover and vice-versa.

## Current best (2026-05-30)

Tag `milestone-dlpfc-0.54` @ `eb5d656`; latest code stabilization commits: `cd144ee` (direct execution + honest metrics) and `73b7eba` (verified Novae override for large SDD runs). Code/data baseline before cleanup commits: `e0dc5c4` — 4 new SDD tools integrated, 5 new datasets registered, Xenium GT upgraded to Salas Allen Brain Atlas. Single-provider `claude-sonnet-4-6` via `https://9527code.com` (configured in `.env.local`; do not hard-code the provider in code — only the env file knows).

| Dataset | ARI | Best column | Output |
|---|---|---|---|
| DLPFC 151673 P1 | **0.6465** / NMI 0.7445 | `graphst_domains` | `outputs/p1_three_platform_20260530/dlpfc_151673/` |
| Xenium MS1 P1 | **0.1989** / NMI 0.3717 | `novae_domains_17` / `novae_domains` | `outputs/p1_three_platform_20260530/xenium_v1_mouse_brain_section_1_novae_override/` |
| MOSTA E11.5 P1 | **0.3251** / NMI 0.4180 | `novae_domains_19` / `novae_domains` | `outputs/p1_three_platform_20260530/mosta_e11_5_novae_override/` |
| DLPFC 151673 (best agent run) | **0.5356** | `graphst_domains` | `outputs/dlpfc_20260423_232808/` |
| Mouse Brain (legacy) | **0.7946** | `spatial_leiden_novae_fallback` | `outputs/mouse_brain_20260420_104351/` |
| DLPFC bless v3 (seeded golden) | **0.5240** / NMI 0.6189 | `graphst_domains` | `outputs/golden/dlpfc/` (replay strict-pass × 3) |

Re-running the same commit yields ARI in a window (DLPFC 0.40–0.55) due to LLM plan sampling + clustering seed variance. The parallel-tool strategy raises the floor; `bless` + seed injection narrows the spread.

### Datasets — current FINAL roster (3 platforms × 17 slices, all SI-verified)

| Platform | run_agent key | Slices | GT | Paper match |
|---|---|:---:|---|---|
| Visium | `dlpfc_151507`..`dlpfc_151676` | 12 | `layer_guess_reordered` (L1-L6+WM) | NAR2025 + Hu2024 + iMeta2025 ✅ |
| Xenium | `xenium_v1_mouse_brain_section_1/2/3` | 3 | **Salas Allen Brain Atlas P56** (17 regions, ~24.5k labeled per slice) | Salas2025 NM Fig 5h ✅ |
| Stereo-seq | `mosta_e11.5` / `mosta_e12.5` | 2 | `annotation` (19/23 organs) | Hu2024 GB Dataset 6 ✅ |

Old datasets (Janesick Xenium, MOSTA E9.5/E14.5/E16.5) still registered but **deprioritized**.

Authoritative dataset/baseline doc: `SpatialExplorer_FINAL_Datasets_and_Baselines.md`.

## Reproducibility milestone (2026-05-22)

The `bless` / `replay` / `eval` subcommands are **production**. Architecture lives in `src/spatial_explorer/reproducibility/`:

- `bless.py` — K parallel candidates, adaptive parallelism (`K_actual = max(1, min(K_target, K_by_gpu, K_by_ram))`), best-score → `outputs/golden/<ds>/` with `environment_snapshot` + `data_fingerprint` + `scoring_breakdown`
- `replay.py` — six-dim gate (data SHA / packages / python minor / cli args / age / prior failures) + nbclient strict execution
- `repair_agent.py` — three-layer defense (L1 prompt `prompts/repair_agent.txt` + L2 `ast_diff.validate_diff()` whitelist + L3 reviewer LLM `prompts/repair_reviewer.txt`)
- `scoring.py` — **pre-registered** formula `0.5·ARI + 0.2·NMI + 0.15·real_tool_ratio + 0.10·(1−min(fix,9)/9) + 0.05·step_completion`; weights pinned in `CONFIG.reproducibility`
- `eval_harness.py` — K_eval=30 batch with checkpoint resume + aggregate.csv

`REAL_TOOL_TOKENS = {graphst, stagate, banksy, novae, spagcn, bayesspace}` and `PROTECTED_KWARGS = {n_clusters, n_top_genes, n_pcs, n_neighbors, resolution}` are gospel; the Repair Agent rejects any patch that deletes a real tool or mutates a protected kwarg. 161/161 reproducibility tests pass.

## Baselines apparatus (`baselines/`) — 139 tools, 21 SDD

`baselines/` is a separate reproducibility stack — independent of `src/spatial_explorer/` (the agent code). Under the updated positioning its role is to provide **average/typical-tool reference numbers** to compare the agent against (showing the agent is competitive), **not** to chase or beat SOTA.

- **139 tools** in `src/spatial_explorer/tool_registry/tools.json` (135 → 139 after adding ADEPT/BASS/Spatial-MGCN/SPACEL on 2026-05-29; backups: `tools.json.bak_pre_*`)
- **21 spatial_domain_detection tools** (17 original + 4 newly integrated)
- **6 conda envs** at `/home/indulge/miniforge3/envs/`:
  - `cellcharter_env` (py3.12, scvi-tools)
  - `modern_pyg` (torch 2.1, PyG 2.4, GPU)
  - `legacy_pyg` (torch 1.11 cu102, PyG 2.0, **CPU-forced** — sm_89 unsupported)
  - `mender_env` (py3.9 CPU)
  - `nicheformer_env` (torch 2.5.1)
  - `r_spatial` (R 4.3 + Bioc 3.18)
- **17-slice FINAL dataset roster**: DLPFC×12 + Xenium MS1/2/3 (Salas Allen Brain Atlas P56 GT) + MOSTA E11.5/E12.5, plus supplementary legacy datasets (Janesick + E9.5/E14.5/E16.5)
- **Unified runner**: `scripts/run_baseline_unified.py --tool <id> --dataset <key>` routes via `conda run`

### Smoke-verified DLPFC 151673 baseline (independent, no agent)

| Tool | Env | ARI | Paper match |
|---|---|:---:|---|
| **ADEPT** ⭐NEW | legacy_pyg | **0.5845** | Hu top-3 ~0.55 ✓ |
| DeepST | modern_pyg | 0.5644 | — |
| **BASS** ⭐NEW | r_spatial | **0.5457** | Li & Zhou 2022 ✓ |
| SEDR | modern_pyg | 0.5344 | — |
| SpatialPCA | r_spatial | 0.4859 | — |
| BayesSpace | r_spatial | 0.4592 | — |
| CellCharter | cellcharter_env | 0.4417 | iMeta ✓ |
| PRECAST | r_spatial | 0.4341 | — |
| **Spatial-MGCN** ⭐NEW | legacy_pyg | **0.4109** | NAR S11 ~0.42 ✓ |
| conST | legacy_pyg | 0.3795 | — |
| **SPACEL** ⭐NEW (Splane + KMeans pseudo-composition) | legacy_pyg | **0.3668** | Salas Rank 4 |
| STAligner | modern_pyg | 0.3375 | — |
| SpaceFlow | legacy_pyg | 0.3165 | — |
| CCST | legacy_pyg | 0.2997 | — |
| Nicheformer | nicheformer_env | 0.2005 | — |
| MENDER | mender_env | 0.1669 | — |

See `REPRODUCING.md` for connectivity gate, `docs/history/` for project history. (Note: old `baselines/docs/CONNECTIVITY_STATUS.md` and other status snapshots deleted 2026-05-29 — they were stale Docker-rebuild logs.)

## What this project is

Tissue-aware, autonomous Visium analysis agent. Six agents (orchestrator, planner, analyst, moderator, VLM, interpreter + validator) orchestrated over a LLM-debate → per-step code-gen → replan → notebook loop. Direct mode is the production path — `execute_step_direct` generates code from the step goal in a single LLM call and runs it in a persistent Jupyter kernel with an auto-fix retry loop.

## Pipeline at a glance

```
_load_data → DataScoutAgent (profile + topology + scout_report)
           → PlannerAgent ⇄ AnalystAgent ⇄ ModeratorAgent   (debate, ≤3 rounds)
           → for step in plan:
                AnalystAgent.execute_step_direct            (LLM → code → Jupyter)
                InterpreterAgent + VLMInterpreter (gated)   (text + image)
                KnowledgeValidator                          (evidence grounding)
                if failed or under-delivered (≤2× per run):
                    PlannerAgent.inject_fix_step            (single-step replan)
           → NotebookBuilder + ARI/NMI in result.json
```

Everything except Jupyter runs through `litellm` → `_completion_with_retry` in `agents/llm_utils.py`. Moderator / VLM / inject_fix_step / morphology share a **never-raise contract**: any LLM or parse failure returns a safe default (no verdict / empty evidence / None fix) and the main pipeline keeps going.

## Claude Code's job

- Edit code, `git commit`, report `git diff --stat` + commit hash
- **Run things yourself**: Claude Code runs in WSL Linux (this very session). Open a WSL terminal via the `Bash` tool to run `run_agent.py`, baseline scripts, pytest, bless / replay / eval — the user no longer pastes results back from PowerShell. Long jobs go in the background (`run_in_background=true`) so you can keep working in parallel; short jobs run inline. Always report what you launched, where output is written, and whether it succeeded.
- The user may take over (\"I'll run it\" / \"我自己跑\"). When they say so, drop into edit-only mode for that command — but the default is now \"Claude runs it.\"
- **Do NOT** touch `vendored/cellvoyager/` (forked with 3 modified files + .bak backups)
- **Do NOT** touch `outputs/` (it's `.gitignore`d)
- **Never** run the agent / tests from Windows (PowerShell, cmd, Windows Python). WSL Linux only — `/mnt/f/...` paths, colon `PYTHONPATH=src:vendored`, venv at `/home/indulge/envs/spatial-explorer/bin/python`.

## Before making changes

1. Read `HANDOFF.md` (current tag, golden runs)
2. Read `PROJECT_STATUS.md` (architecture + stable modules)
3. Read the **current** content of the files you're about to edit — don't rely on memory

## Change principles

1. **Minimal**: edit only what the user asked. No drive-by refactors.
2. **Commit format**: `<type>(<scope>): <description>`. Examples: `fix(accuracy): ...`, `feat(planner): ...`, `docs(handoff): ...`
3. **Report back**: after every change, give `git diff --stat` + the new commit hash + a one-sentence summary
4. **Style**: match the file's existing style (indent, comment tone, print prefix `[module_name] message`)
5. **Imports**: don't add new third-party libs unless needed

## Soft guardrails (default on — override with explicit reason)

These modules / decisions are load-bearing for the current best result. **Prefer to leave them alone**. If you think there's a better way, first explain the alternative, the risk, and what you'd test to validate — then the user decides.

**Try not to touch**:
- Orchestrator lifecycle (`agents/orchestrator.py::run`, step loop, kernel start/stop, replan branch)
- `AnalystAgent.execute_step_direct` kernel sequencing (setup cell → user code → persist cell)
- `planner_agent.py` "scout top-2/3 within 0.5 score → parallel" rule — this is the ARI floor-raiser
- `data_scout_agent.py::top_k_per_category=5` — planner needs the full Pareto front
- `<tool>_leiden_fallback` naming contract in `skills/templates/spatial_domain_detection.md` — `tool_fidelity` depends on it
- `dominant_cell_type` contract in `skills/templates/deconvolution.md` — must derive from per-cell-type scores, never copy clustering
- Never-raise contracts on `VLMInterpreter.interpret_figures` / `ModeratorAgent.score_round` / `PlannerAgent.inject_fix_step` / `tissue_aware.get_morphology_summary`
- `except Exception` narrowed to explicit exception lists (already tightened — don't open them back up)

**Stable module defaults** (change only when the task needs it):
- `MAX_FIX_STEPS_PER_RUN = 2`
- `_VLM_SKILL_CATEGORIES` whitelist
- `MODERATOR_EARLY_STOP_THRESHOLD = 9.0`, `MODERATOR_FORCE_REVISE_THRESHOLD = 4.0`
- `VLM_CONFLICT_CONFIDENCE_THRESHOLD = 0.70`
- `CONFIG.retry.*` / `CONFIG.moderator.*` thresholds — the `config.py` singleton is the single source; leave the class-level hardcoded constants as fallbacks

If you must touch any of the above, say so in the commit message (`patch(scope): <what> — reason: <why>`) and flag it in your report.

## Running (WSL Linux — Claude Code runs this directly)

```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg
PY=/home/indulge/envs/spatial-explorer/bin/python

# default run (back-compat — no subcommand)
$PY -u run_agent.py --dataset <dlpfc|mouse_brain|breast_cancer|...> --max-steps 4 --fast-mode --direct-mode

# reproducibility subcommands (implemented; see src/spatial_explorer/reproducibility/)
$PY -u run_agent.py bless   --dataset dlpfc --k 4         # K parallel candidates → pick best → outputs/golden/<ds>/
$PY -u run_agent.py replay  --dataset dlpfc --strict      # bit-exact replay against golden notebook
$PY -u run_agent.py replay  --dataset dlpfc --allow-regenerate   # Repair-Agent path for minor drift
$PY -u run_agent.py eval    --dataset dlpfc --k 30        # K_eval distribution sweep, resumable
```

Multiple datasets in parallel: launch each as a separate `Bash` background task (`run_in_background=true`). The agent + Jupyter kernels are isolated per-process; the only shared resource is the GPU, so cap concurrent runs at `K_by_gpu` (≈2 on a 24 GB 4090 for DLPFC). Background tasks emit a path you can `Read` for stdout/stderr; the runtime notifies on completion.

Datasets in `run_agent.py::DATASETS` (key is `dlpfc`, not `dlpfc_151673`; tool-selection mode is `rule|llm|hybrid`). API config via `.env.local` (`ANTHROPIC_*` direct, or any `FLASHAPI_*`/legacy keys still materialized onto `ANTHROPIC_*` by `run_agent._apply_api_config` at startup). **Do not edit `~/.bashrc` or `~/.claude/` SECRETS — only `.env.local` in the repo.**

## Tests

```bash
# Unit only (fast, ~30s)
cd /mnt/f/Resource/SpatialExplorer_Standalone
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:vendored \
  /home/indulge/envs/spatial-explorer/bin/python -m pytest tests/ -m "not integration" -v

# Full (unit + integration, ~3 min)
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:vendored \
  /home/indulge/envs/spatial-explorer/bin/python -m pytest tests/ -v
```

All unit tests mock the LLM. Integration layer (`tests/integration/`) uses the real `ToolSelector`, real `nbformat`, real `DataProfiler`, but still mocks the LLM. Real-LLM end-to-end validation goes through `run_agent.py` (Claude Code runs it directly in WSL — see "Running" above); long jobs use `Bash` background tasks so unit tests and end-to-end can proceed in parallel.

## Gotchas

- `response_format={"type":"json_object"}` does NOT work with the Anthropic proxy — `_extract_json()` handles this
- `instructor + litellm` occasionally fails JSON parsing — Patch 2 in `vendored/cellvoyager/execution/legacy.py` catches it
- `_completion_with_retry` retries 4× on 524/timeout/overloaded/5xx/connection_error with 30/60/90/120s backoff (extended 2026-05-21 — see `agents/llm_utils.py`)
- `load_dotenv(..., override=True)`: parent shell's `ANTHROPIC_MODEL` will override `.env.local` — clear it first if switching
- DLPFC `.h5` is actually `.h5ad` format; `sc.read_h5ad()` works, `sc.read_visium()` would fail
- Breast cancer `.h5` is real 10x format; `sc.read_h5ad()` raises, fallback to `sc.read_visium()`
- `ANTHROPIC_AUTH_TOKEN` is mapped to `ANTHROPIC_API_KEY` at startup (multiple entry points do this)
- Skill templates are loaded via `open().read()` + `.format()` — use `{{` to escape a literal `{`
- `_LiteLLMClientShim` intercepts hardcoded `gpt-4o` references still left in vendored CellVoyager legacy code
- **WSL drvfs cache poisoning** on dotfile paths: after `rm -rf outputs/.bless/...`, subsequent `mkdir` may `FileExistsError` even though `ls`/`stat` say the dir is gone. Use `_safe_mkdir` + `SE_OUTPUTS_BLESS_DIR=outputs/bless_v2` env var to bypass. See `docs/history/gotchas.md#G1`.
- **Orchestrator `consistency_issues` assignment trap**: must use `.extend()`, NEVER `=`. Assignment silently overwrites hard-validator messages from `validate_spatial_domain_step`, breaking Stage-2 hard gate → `inject_fix_step` chain. Fixed 2026-05-23 in `orchestrator.py:849`. See `docs/history/gotchas.md#G2`.
- **R 4.6 user lib vs conda R 4.3 ABI clash**: `~/.Renviron` sets `R_LIBS_USER` to `/home/indulge/R/library` (R 4.6); conda r_spatial env (R 4.3) loads ABI-incompatible Rcpp/Biobase from there. Bypass with `R_ENVIRON_USER=/dev/null` + explicit `R_LIBS_USER=/home/indulge/miniforge3/envs/r_spatial/lib/R/library`. See `baselines/runners/r_tool_runner.py::_R_ENV_OVERRIDE`.
- **torch 1.11 cu102 wheels lack kernels for sm_86+ (RTX 4090 = sm_89)**: ALL `legacy_pyg` env runners (CCST/conST/SpaceFlow/**ADEPT**/**SPACEL**/**Spatial-MGCN**) MUST set `os.environ["CUDA_VISIBLE_DEVICES"] = ""` at module top — before `import torch`. SPACEL also has a torch≤1.13 hard pin (one more reason CPU-only).
- **BASS R deps require `conda run` for compiler PATH**: when installing BASS (or any R package with C++ compilation) into `r_spatial`, use `conda run -n r_spatial R CMD INSTALL ...` so `x86_64-conda-linux-gnu-cc` is in PATH. Direct `Rscript`/`R` calls fail with "Error 127" (compiler not found).
- **SPACEL Splane needs cell-type composition input**: Splane is the 2nd stage of Spoint→Splane. For standalone domain detection, build pseudo-composition from KMeans on PCA (NOT Leiden — leidenalg in legacy_pyg has a "weight vector size != edge count" bug). Then `Splane.utils.add_cell_type_composition(adata, celltype_anno=...)`.
- **ADEPT internal rpy2 mclust crashes** (dimnames mismatch). Wrap `GAAE.train_ADEPT` in try/except — embedding is set to `adata.obsm['ade']` BEFORE the crash; recover it and use `mclust_via_subprocess` instead.
- **User-assisted download protocol**: If any download exceeds 2 minutes, STOP and surface URL + target path to the user. They will fetch from host browser (host has faster access than WSL container) and drop into the cache dir. Caches: `baselines/envs/gh_tarball_cache/`, `baselines/envs/bioc_data_cache/`. Strict rule from user — never silently wait. See `docs/history/decisions.md#D8`.
- **CN network mirrors** baked into Dockerfiles: apt → TUNA, conda → BFSU, pip → TUNA, CRAN → TUNA, Bioconductor → TUNA, DockerHub → daocloud/163/Tencent/1panel.live (in `/etc/docker/daemon.json`).
