# HANDOFF — SpatialExplorer

> The first file a new session should read. For rules, go to `CLAUDE.md`. For the full architecture, go to `PROJECT_STATUS.md`.

## Current state

- **Tag**: `milestone-dlpfc-0.54` @ `eb5d656`
- **HEAD**: `29a2a0a` — `feat(data_io): HardwareBudget` (5 untagged commits ahead of tag: DataAnalystAgent, slide-seq subsample, platform_context wiring)
- **Best numbers**: DLPFC ARI **0.5356** (`graphst_domains`), Mouse Brain ARI **0.7946** (`spatial_leiden_novae_fallback`)
- **Bless golden** (2026-05-22): DLPFC `outputs/golden/dlpfc/` — candidate_02 winner, ARI **0.5240** / NMI 0.6189, score 0.6108, replay strict-pass × 3. Seeded notebook (`add_setup_cell` injects PYTHONHASHSEED + CUBLAS_WORKSPACE_CONFIG + torch seeds).
- **18-slice GT dataset roster** (2026-05-22, ~32 GB): DLPFC×12 LIBD + Xenium Janesick Rep1/Rep2/paired CytAssist + MOSTA E9.5/E14.5/E16.5_E1S1. All registered in `run_agent.py::DATASETS`. GT injection auto via `cell_type_csv` block in `_load_data`.
- **135-tool baselines apparatus** (`baselines/`): 6 conda envs + 10 Docker images, **132/135 effectively configured (2026-05-26)**, **16/16 mainstream PASS**. Host smoke `SMOKE_NO_GEOBLOCK_SKIP=1`: 113/135 PASS, 19 FAIL, 3 SKIP. All 16 R host FAILs PASS in `spatialexplorer/baselines-r-tools-full:snapshot-20260526-final-v2` (24/24 R tools including spacedeconv chain). 3 isolated Docker images: `celloracle` / `scenicplus` / `deepcell`. `baysor` binary PASS (Julia artifacts recovered from pkg.julialang.org, symlinked to PATH). Remaining 3 FAILs are upstream API SSL/timeouts (`api_pubchem` / `api_tabula` / `api_tcia`) — code is correctly configured, likely PASS from US/EU networks.
- **API**: single provider — `claude-sonnet-4-6` via the proxy configured in `.env.local` (`ANTHROPIC_BASE_URL` / `ANTHROPIC_AUTH_TOKEN`). Provider has rotated (timicc → mzlone → micuapi → timicc → micuapi); treat `.env.local` as ground truth, not this file.
- **Variance**: DLPFC same-commit re-runs land in **0.40–0.55**. LLM plan sampling + clustering seeds vary. The `milestone-dlpfc-0.54` parallel-tool strategy is an ARI floor-raiser, not a ceiling lock; `bless` + seed injection narrows the spread further.

## What the system does

Feed in an `.h5ad` → the agent runs a full autonomous analysis (spatial domains, differential expression, pathway enrichment, neighborhood analysis, …) and produces a Jupyter notebook with inline figures plus `result.json` with ARI/NMI. Six agents debate a plan, execute it step-by-step in a Jupyter kernel, and self-heal failing steps via `[FIX]` replan.

## Pipeline

```
run_agent.py::main
  ├─ _load_data(dataset)                              # adata + ground truth + adata_summary
  ├─ DataScoutAgent.scout(adata, …)                   # DataProfile → topology → tool_recommendations
  │    └─ scout_report.json saved to outputs/<run>/
  └─ Orchestrator.run(scout_report, morphology_summary)
       ├─ _debate_plan()                              # Planner ⇄ Analyst ⇄ Moderator, ≤3 rounds
       │    └─ rubric score (align/coverage/risk/logic) → early_stop / continue / force_revise
       └─ for step in plan.steps:
             AnalystAgent.execute_step_direct()       # LLM → code → Jupyter kernel → auto-fix ≤3
             InterpreterAgent.interpret_results()     # plain-text findings
             VLMInterpreter.interpret_figures()       # if step.skill_category ∈ _VLM_SKILL_CATEGORIES
             KnowledgeValidator.validate_findings()   # [CONFIRMED] / [EVIDENCE_MISSING]
             if failed or under-delivered:            # ≤2× per run
                 plan.insert(idx+1, PlannerAgent.inject_fix_step(...))
          NotebookBuilder.build()                     # main_notebook.ipynb with embedded PNGs
          _find_accuracy()                            # scan adata for agent columns → ARI/NMI per column
```

Moderator / VLM / inject_fix_step / morphology all share the same **never-raise contract**: on LLM or parse failure they return a safe default and the pipeline keeps moving.

## Directory cheat sheet

```
run_agent.py                                   CLI entry, DATASETS dict, _load_data, _apply_api_config
src/spatial_explorer/
  agents/        orchestrator, planner, analyst, moderator, vlm_interpreter, interpreter,
                 knowledge_validator, column_normalizer, column_naming, tool_fidelity,
                 notebook_builder, llm_utils
  data_scout/    data_profiler, topology_classifier, scout_report, data_scout_agent
  tissue_aware/  summary (get_morphology_summary), morphology_analyzer, image_accessors/
  tool_registry/ tools.json (~200 verified tools), tool_selector, tool_match
  skills/        templates/*.md (20 skill guidance files)
  prompts/       *.txt templates loaded via open().read().format()
  benchmark/     Offline ARI/NMI harness + judge runners
  bridges/       R / Python bridges for non-Python tools
  config.py      CONFIG singleton from config/runtime.yaml

config/runtime.yaml                            CONFIG.retry / moderator / fidelity thresholds
tests/                                         17 unit + 4 integration files; all mock LLM
vendored/cellvoyager/                          Forked CellVoyager (IdeaExecutor, HypothesisGenerator)
data/datasets/<platform>/<name>/               Inputs (visium/, visium_hd/, ...)
outputs/<dataset>_<timestamp>/                 Per-run artifacts
evaluation/                                    Ground-truth JSON (e.g. dlpfc_ground_truth.json)
docs/                                          Migration + audit reports
scripts/                                       Long-lived validation helpers (not throwaway)
```

## Golden runs

| Tag / Build | Dataset | ARI | NMI | Path |
|---|---|---|---|---|
| `bless-v3-seeded-2026-05-22` | DLPFC 151673 | **0.5240** | 0.6189 | `outputs/golden/dlpfc/` (strict-pass × 3) |
| `milestone-dlpfc-0.54` | DLPFC | **0.5356** | 0.6445 | `outputs/dlpfc_20260423_232808/` |
| `phase5-regression-2026-04-20` | Mouse Brain | 0.7946 | 0.8223 | `outputs/mouse_brain_20260420_104351/` |
| `phase5-regression-2026-04-20` | DLPFC | 0.4425 | — | `outputs/dlpfc_20260420_105548/` |
| `phase5-regression-2026-04-20` | Breast Cancer | — | — | `outputs/breast_cancer_20260420_104412/` |

The **bless v3** golden is the canonical replay target — generated by `python run_agent.py bless --dataset dlpfc --k 2`, verified by 3 successful strict replays, contains a self-contained `main_notebook.ipynb` (load cell injected + deterministic seeds set in `add_setup_cell`).

## Baselines apparatus (`baselines/`)

Independent of the agent code. 135 tools across 10 Docker images, used to (a) prove the agent matches/exceeds raw-paper baselines per dataset, (b) defend against reviewer concerns that agent layers degrade tool performance.

- `baselines/envs/` — 6 conda env yamls + R postinstall (with TUNA mirror + wget for slow GH downloads)
- `baselines/docker/` — 10 Dockerfiles + docker-compose.yml (CN mirror strategy baked in)
- `baselines/runners/` — per-tool Python entrypoints + `r_tool_runner.py` for R-side
- `baselines/tools_src/` — vendored upstream source for tools without PyPI release (CCST/conST/DeepST/MENDER/STAligner/SpaceFlow/SEDR/Nicheformer)
- `baselines/envs/gh_tarball_cache/` — 17 user-fetched GH tarballs (771 MB) consumed via `cached_tarball()` in R postinstall
- `baselines/envs/bioc_data_cache/` — Bioc data tarballs (curl-shim intercepts `installBiocDataPackage.sh`)
- `scripts/smoke_test_all_tools.py` — connectivity harness with retry×3; `scripts/functional_smoke.py` — toy-AnnData calls on top-tier tools
- `scripts/run_baseline_unified.py` — 16-tool dispatcher routing each tool to its env via `conda run`

See `REPRODUCING.md` for the connectivity gate and `docs/history/` for full project history.

## User-assisted download protocol (verbatim user directive)

> "如果你遇到下载很慢的包或者资源很大的，下载需要超过 2 分钟的，你直接告诉我下载链接和放置的路径，我直接去下载即可！严格禁止一直等待下载，这样会耽误我很多时间！！"

When a download exceeds 2 minutes, STOP and surface URL + target path to the user (table form). Don't silently wait. The user has a faster host connection; they drop the file into the cache dir and the build picks it up automatically (R via `cached_tarball()`, Docker via curl-shim). Caches: `baselines/envs/gh_tarball_cache/` (GitHub HEAD tarballs) and `baselines/envs/bioc_data_cache/` (Bioconductor data packages).

## Workflow (two actors, post-2026-05)

- **Claude Code** (this WSL session): edits code, **runs** `run_agent.py` / baselines / pytest / bless / replay / eval directly via the `Bash` tool, reports back. Long jobs go to background tasks so multiple datasets / tools can run in parallel. The agent + Jupyter kernels are per-process isolated; only GPU memory is shared (cap concurrent runs at `K_by_gpu` ≈ 2 on a 24 GB 4090 for DLPFC).
- **User** (human): supervises, picks priorities, may take over a specific run by saying "我自己跑" — otherwise Claude Code drives. User pays for proxy API calls separately from Claude Code CLI calls, so prefer running tests / agent end-to-end inside this session (counts against project proxy budget, not the CLI subscription).

Claude Code's WSL run setup:
```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg
/home/indulge/envs/spatial-explorer/bin/python -u run_agent.py --dataset <name> --max-steps 4 --fast-mode --direct-mode
# parallel: launch each dataset as a Bash background task with run_in_background=true
```

Forbidden: any execution from Windows-side (PowerShell, cmd, Windows Python). WSL Linux only.

## Soft guardrails (prefer to leave, override with reason)

The ARI 0.54 milestone depends on these being in place. You may touch them if you have a better idea — but say so explicitly and explain the risk in your commit message.

- `planner_agent.py`: scout top-2/3 within 0.5 score → parallel
- `data_scout_agent.py`: `top_k_per_category=5`
- `skills/templates/spatial_domain_detection.md`: `<tool>_leiden_fallback` naming contract
- `skills/templates/deconvolution.md`: `dominant_cell_type` must derive from scores
- `tool_fidelity.py` silent-failure detection + retry loop
- Never-raise contracts on VLM / Moderator / inject_fix_step / morphology
- CONFIG thresholds in `config/runtime.yaml` (class-level hardcoded constants kept as fallbacks)

Full list of stable modules + defaults: see `CLAUDE.md` "Soft guardrails" and `PROJECT_STATUS.md` §"Stable modules".

## What a new Claude should do first

1. **Read** `CLAUDE.md` (rules) → `PROJECT_STATUS.md` (architecture) → **`docs/history/README.md`** (full project history index, 5 files covering timeline / decisions / gotchas / sessions)
2. **Verify** git state: `git log --oneline -3` (HEAD should be `29a2a0a`, tag at `eb5d656`); `git tag -l | grep milestone` (should see `milestone-dlpfc-0.54`)
3. **Ask** the user what they want to improve. Likely candidates:
   - **DLPFC floor raise**: fix STAGATE/GraphST random seeds and confirm with 3–5 re-runs that the ARI distribution tightens
   - **Plan stability**: widen the Analyst review_plan Python override so Round 1 doesn't reject on single-criterion < 7 (this is what cost the 0.54 follow-up run 0.22 ARI)
   - **Parallel-step best-of voting**: when planner spawns 2–3 parallel tools, compute per-column ARI against a proxy and pick automatically
   - **Novae API drift (D24)**: `num_workers` kwarg dropped upstream — unpin next Novae bump
   - **BANKSY naming honesty**: code template still emits `banksy_labels` instead of `banksy_domains`; tighten prompt
4. **Run** end-to-end yourself in WSL (`Bash` tool, background OK). Don't wait on the user — they no longer copy-paste from PowerShell. Only step back if they explicitly say "我自己跑". Slow downloads >2 min: surface the URL + target path immediately per [[feedback-user-assisted-download]] — never silently wait.

## Production API notes

- Single provider: `claude-sonnet-4-6` via the proxy configured in `.env.local`. The exact proxy host has rotated; check `ANTHROPIC_BASE_URL` in `.env.local` for the current target. GPT-5 / dual-provider dispatch removed 2026-04-20.
- `.env.local` supports either prefixed form (`FLASHAPI_*`, legacy) or flat (`ANTHROPIC_*`). `run_agent._apply_api_config` materializes prefixed → flat at startup, so both keep working.
- `ANTHROPIC_AUTH_TOKEN` → `ANTHROPIC_API_KEY` mapping happens at multiple entry points.
- `.env.local` is git-ignored. Do not commit credentials. **Never** touch `~/.bashrc` or `~/.claude/` SECRETS — those belong to the Claude Code CLI account and are separately billed; only edit `.env.local` inside this repo.
