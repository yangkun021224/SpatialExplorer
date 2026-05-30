# HANDOFF — SpatialExplorer

> The first file a new session should read. For a concise Chinese snapshot of the live project state and next plan, read `docs/CURRENT_PROJECT_STATUS.md` first. For rules, go to `CLAUDE.md`. For the full architecture, go to `PROJECT_STATUS.md`. For complete dataset + baseline leaderboards, go to `SpatialExplorer_FINAL_Datasets_and_Baselines.md`.

## Positioning (updated 2026-05-30 — P1 validated)

SpatialExplorer is an **autonomous multi-platform spatial-transcriptomics analysis agent**: input data in one of three platform formats (Visium / Xenium / Stereo-seq) → auto-select tools → output an analysis report. The success bar is **competitive with an average/typical tool**, demonstrating real autonomous-analysis capability — **NOT** beating SOTA or published-paper numbers.

**P1 status:** the representative **three-platform end-to-end validation is complete** (DLPFC + Xenium MS1 + MOSTA E11.5). **P1.1 small-baseline comparison is also complete** for Xenium MS1 and MOSTA E11.5. The next priority is planner/tool-selection cleanup for very large SDD runs, using those baseline results as the reference.

Independent of `/mnt/f/MetricImprover` (separate project — do not touch it from here).

## Current state (2026-05-30)

- **Tag**: `milestone-dlpfc-0.54` @ `eb5d656`
- **Latest code stabilization commits**:
  - `cd144ee` — `fix(fidelity): stabilize direct execution and honest metrics`
  - `73b7eba` — `fix(analyst): use verified novae override for large SDD runs`
- **Code/data baseline before cleanup commits**: `e0dc5c4` — `fix(tools): correct SPACEL DLPFC benchmark` (4 new SDD tools integrated, 5 new datasets registered, Xenium GT upgraded to Salas Allen Brain Atlas)
- **Current P1 validation numbers**: DLPFC 151673 ARI **0.6465** (`graphst_domains`), Xenium MS1 ARI **0.1989** (`novae_domains`), MOSTA E11.5 ARI **0.3251** (`novae_domains`)
- **P1.1 small baselines** (`outputs/p1_1_small_baselines_20260530/`): Xenium MS1 BANKSY **0.6123** / Novae **0.2218**; MOSTA E11.5 ADEPT **0.4296** / SPACEL **0.4090** / Novae **0.2560**. GraphST/STAGATE were hard-gated on these large slices. Xenium SPACEL failed at load time (`openai` missing). MOSTA BANKSY full-gene run was stopped for memory risk before result. Agent is close to the direct Novae baseline, but not yet close to the stronger typical baselines on Xenium/MOSTA.
- **Bless golden** (2026-05-22): DLPFC `outputs/golden/dlpfc/` — ARI **0.5240** / NMI 0.6189, replay strict-pass × 3
- **API**: single provider — `claude-sonnet-4-6` via `https://9527code.com` (configured in `.env.local`; key is local-only and git-ignored)

### Datasets — current FINAL roster (3 platforms × 17 slices, all SI-verified)

| Platform | Dataset (run_agent key) | Slices | Size | GT | Paper match |
|---|---|:---:|---|---|---|
| Visium | `dlpfc_151507`..`dlpfc_151676` | 12 | 47,329 spots × 33,538 genes | `layer_guess_reordered` (L1-L6+WM) | NAR2025 + Hu2024 + iMeta2025 ✅ |
| Xenium | `xenium_v1_mouse_brain_section_1/2/3` | 3 | 162033/154654/158047 cells × 248 genes | **Salas Allen Brain Atlas P56 manual** (17 regions, ~24.5k labeled per slice) | Salas2025 NM Fig 5h ✅ |
| Stereo-seq | `mosta_e11.5` / `mosta_e12.5` | 2 | 30124+51365 bins × 26854/27810 genes | `annotation` (19/23 organs) | Hu2024 GB Dataset 6 ✅ |

Old datasets retained but **deprioritized**: Janesick Xenium (no paper GT), MOSTA E9.5/14.5/16.5 (use E11.5/E12.5 for Hu match). See `data/datasets/DATASETS.md`.

### Tools — current state (139 tools, 21 SDD)

`baselines/` apparatus: 6 conda envs + Docker images, providing **average/typical-tool reference numbers** for comparison.

**21 spatial_domain_detection tools** (17 + 4 newly added 2026-05-29):

| Tool | Env | DLPFC 151673 ARI (smoke verified) | Paper |
|---|---|:---:|---|
| GraphST / STAGATE / BANKSY / Novae | spatial-explorer venv | (paper-faithful via main runners) | NAR/Hu/iMeta |
| **ADEPT** ⭐NEW | legacy_pyg | **0.5845** | Hu top-3 ~0.55 ✓ |
| **BASS** ⭐NEW | r_spatial | **0.5457** | Li & Zhou 2022 ✓ |
| **Spatial-MGCN** ⭐NEW | legacy_pyg | **0.4109** | NAR S11 ~0.42 ✓ |
| **SPACEL** ⭐NEW (Splane + KMeans pseudo-composition) | legacy_pyg | **0.3668** | Salas Rank 4 |
| CellCharter | cellcharter_env | (existing) | iMeta |
| DeepST / SEDR / STAligner | modern_pyg | (existing) | — |
| CCST / conST / SpaceFlow | legacy_pyg | (existing) | — |
| MENDER | mender_env | (existing) | — |
| Nicheformer | nicheformer_env | (existing) | — |
| BayesSpace / PRECAST / SpatialPCA | r_spatial | (existing) | — |

All 4 new tools dispatched via `scripts/run_baseline_unified.py` (TOOL_ROUTES). See `baselines/runners/{adept,bass,spacel,spatialmgcn}_runner.py` + `bass.R`.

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
  tool_registry/ tools.json (139 tools, 21 SDD), tool_selector, tool_match
  skills/        templates/*.md (20 skill guidance files)
  prompts/       *.txt templates loaded via open().read().format()
  benchmark/     Offline ARI/NMI harness + judge runners
  bridges/       R / Python bridges for non-Python tools
  config.py      CONFIG singleton from config/runtime.yaml

baselines/
  envs/          6 conda env yamls + R postinstall + gh_tarball_cache/ + bioc_data_cache/
  runners/       Per-tool runners (graphst/stagate/banksy/novae + 16 conda-isolated)
  tools_src/     Vendored upstream source (CCST/conST/DeepST/SEDR/SpaceFlow/MENDER/STAligner/
                 Nicheformer/SpatialPCA/PRECAST/cellcharter/BayesSpace + ADEPT/BASS/SPACEL/Spatial-MGCN ⭐NEW)
  docker/        Dockerfiles + docker-compose.yml (CN mirror strategy)
  protocols.yaml Per-method paper-default protocol (HVG / n_pcs / K / refinement)

config/runtime.yaml                            CONFIG.retry / moderator / fidelity thresholds
tests/                                         17 unit + 4 integration files; all mock LLM
vendored/cellvoyager/                          Forked CellVoyager (IdeaExecutor, HypothesisGenerator)
data/datasets/<platform>/<name>/               Inputs + GT joins (visium/ / xenium/ / stereo_seq/)
outputs/<dataset>_<timestamp>/                 Per-run artifacts
docs/                                          Migration + audit + paper PDFs + history
  papers/benchmark/                            4 benchmark paper PDFs + supplementary/
  audit/                                       literature_baselines.csv (leakage-free) + fidelity audit
  history/                                     Frozen project history (timeline/decisions/gotchas/sessions)
scripts/                                       Long-lived validation helpers (not throwaway)

SpatialExplorer_FINAL_Datasets_and_Baselines.md   ⭐ Authoritative datasets + leakage-free baseline matrix
SpatialExplorer_Baseline_Leaderboards_FINAL.docx  ⭐ Landscape docx version of the same
```

## Golden runs

| Tag / Build | Dataset | ARI | NMI | Path |
|---|---|---|---|---|
| `bless-v3-seeded-2026-05-22` | DLPFC 151673 | **0.5240** | 0.6189 | `outputs/golden/dlpfc/` (strict-pass × 3) |
| `milestone-dlpfc-0.54` | DLPFC | **0.5356** | 0.6445 | `outputs/dlpfc_20260423_232808/` |
| `phase5-regression-2026-04-20` | Mouse Brain (legacy) | 0.7946 | 0.8223 | `outputs/mouse_brain_20260420_104351/` |

The **bless v3** golden is the canonical replay target. P1 three-platform proof (single-step `--fast-mode --direct-mode`) is now:

| Platform | Dataset | Best column | ARI | NMI | n_gt_evaluated | Output |
|---|---|---|---:|---:|---:|---|
| Visium | `dlpfc_151673` | `graphst_domains` | **0.6465** | 0.7445 | 3,611 | `outputs/p1_three_platform_20260530/dlpfc_151673/` |
| Xenium | `xenium_v1_mouse_brain_section_1` | `novae_domains_17` / `novae_domains` | **0.1989** | 0.3717 | 24,626 | `outputs/p1_three_platform_20260530/xenium_v1_mouse_brain_section_1_novae_override/` |
| Stereo-seq | `mosta_e11.5` | `novae_domains_19` / `novae_domains` | **0.3251** | 0.4180 | 30,124 | `outputs/p1_three_platform_20260530/mosta_e11_5_novae_override/` |

All three runs completed one planned SDD step with zero failed steps and no column-persistence warnings. DLPFC used the verified GraphST local override; Xenium/MOSTA used the verified Novae zero-shot local override to avoid long LLM-generated BANKSY+Novae code on large datasets.

## Baselines apparatus (`baselines/`) — 21 SDD tools

Provides **average/typical-tool reference numbers** per dataset. Independent of agent code. Each tool runs in its own conda env, dispatched via `scripts/run_baseline_unified.py`.

```bash
PY=/home/indulge/envs/spatial-explorer/bin/python
# Run a single tool/dataset
$PY scripts/run_baseline_unified.py --tool adept --dataset dlpfc_151673 --seed 42 --out outputs/baselines/dlpfc_151673/adept

# Available tools (TOOL_ROUTES in scripts/run_baseline_unified.py):
#   spatial-explorer venv: graphst, stagate, banksy, novae
#   cellcharter_env:       cellcharter
#   modern_pyg:            deepst, sedr, staligner
#   legacy_pyg (CPU only): ccst, const, spaceflow, adept ⭐, spacel ⭐, spatialmgcn ⭐
#   mender_env:            mender
#   nicheformer_env:       nicheformer
#   r_spatial:             bayesspace, precast, spatialpca, bass ⭐
```

⚠️ `legacy_pyg` tools force CPU (`CUDA_VISIBLE_DEVICES=""` set in runners): torch 1.11 cu102 wheels lack kernels for sm_89 (RTX 4090).

See `REPRODUCING.md` for the connectivity gate and `docs/history/` for full project history.

## User-assisted download protocol (verbatim user directive)

> "如果你遇到下载很慢的包或者资源很大的，下载需要超过 2 分钟的，你直接告诉我下载链接和放置的路径，我直接去下载即可！严格禁止一直等待下载，这样会耽误我很多时间！！"

When a download exceeds 2 minutes, STOP and surface URL + target path to the user (table form). Don't silently wait. The user has a faster host connection; they drop the file into the cache dir and the build picks it up automatically. Caches: `baselines/envs/gh_tarball_cache/` (GitHub HEAD tarballs) and `baselines/envs/bioc_data_cache/` (Bioconductor data packages). For GitHub: `https://gh-proxy.com/<URL>` works at ~9 MB/s from WSL.

## Workflow (two actors, post-2026-05)

- **Claude Code** (this WSL session): edits code, **runs** `run_agent.py` / baselines / pytest directly via the `Bash` tool, reports back. Long jobs go to background tasks. GPU memory is the only shared resource (cap concurrent runs at `K_by_gpu` ≈ 2 on a 24 GB 4090 for DLPFC).
- **User** (human): supervises, picks priorities, may take over a specific run by saying "我自己跑" — otherwise Claude Code drives.

Claude Code's WSL run setup:
```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg
/home/indulge/envs/spatial-explorer/bin/python -u run_agent.py --dataset <name> --max-steps 4 --fast-mode --direct-mode
```

Forbidden: any execution from Windows-side (PowerShell, cmd, Windows Python). WSL Linux only.

## Soft guardrails (prefer to leave, override with reason)

- `planner_agent.py`: scout top-2/3 within 0.5 score → parallel
- `data_scout_agent.py`: `top_k_per_category=5`
- `skills/templates/spatial_domain_detection.md`: `<tool>_leiden_fallback` naming contract
- `skills/templates/deconvolution.md`: `dominant_cell_type` must derive from scores
- `tool_fidelity.py` silent-failure detection + retry loop
- Never-raise contracts on VLM / Moderator / inject_fix_step / morphology
- CONFIG thresholds in `config/runtime.yaml`

Full list of stable modules + defaults: see `CLAUDE.md` "Soft guardrails" and `PROJECT_STATUS.md` §"Stable modules".

## What a new Claude should do first

1. **Read** `CLAUDE.md` (rules + positioning) → `PROJECT_STATUS.md` (architecture) → `SpatialExplorer_FINAL_Datasets_and_Baselines.md` (datasets + baseline matrix)
2. **Verify** git state: `git log --oneline -5`; `git tag -l | grep milestone`
3. **Current priority — post-P1.1 planner/tool-selection cleanup**:
   - Keep `outputs/p1_1_small_baselines_20260530/` as the Xenium/MOSTA small-baseline reference.
   - Xenium MS1: planner should expose verified BANKSY when runtime budget allows; Novae-only is a low-cost but weaker route.
   - MOSTA E11.5: planner should consider verified SPACEL/ADEPT for Stereo-seq instead of defaulting to Novae-only.
   - Avoid full-gene MOSTA BANKSY until it has HVG/downsample/memory control; the attempted full run hit memory-risk territory before producing a result.

4. **Run** experiments yourself in WSL (`Bash` tool, background OK). Don't wait on the user unless they say "我自己跑". Slow downloads >2 min: surface URL + target path immediately — never silently wait.

5. Guard the honest-metrics contract while tuning:
   - `<tool>_domains` only when the real tool ran.
   - fallback columns must stay fallback-named, e.g. `spatial_leiden_<tool>_fallback`.
   - never rename a fallback result into a canonical `<tool>_domains` result.

## Production API notes

- Single provider: `claude-sonnet-4-6` via `https://9527code.com` (configured in `.env.local`). GPT-5 / dual-provider dispatch removed 2026-04-20.
- `.env.local` supports either prefixed (`FLASHAPI_*`) or flat (`ANTHROPIC_*`). `run_agent._apply_api_config` materializes prefixed → flat at startup.
- `ANTHROPIC_AUTH_TOKEN` → `ANTHROPIC_API_KEY` mapping happens at multiple entry points.
- `.env.local` is git-ignored. Do not commit credentials. **Never** touch `~/.bashrc` or `~/.claude/` SECRETS — those belong to the Claude Code CLI account and are separately billed; only edit `.env.local` inside this repo.
</content>
