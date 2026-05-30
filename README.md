# SpatialExplorer

> Autonomous, tissue-aware analysis agent for spatial transcriptomics across **three platforms** — Visium (10x), Xenium (single-cell), and Stereo-seq (MOSTA). Input: data in any supported platform format; the agent auto-selects the appropriate tools, runs the analysis, and outputs an evidence-grounded Jupyter notebook + `result.json` with ARI/NMI. No human in the loop.

## Positioning (updated 2026-05-27)

The goal is **autonomous multi-platform analysis capability**, not topping a leaderboard. We aim to show the agent is **competitive with an average/typical tool** on each platform — proof that the autonomous pipeline produces credible results — **not** to beat SOTA or published-paper headline numbers. Earlier "beat all published baselines / Nature Methods headline ARI" framing in this repo is historical; the `baselines/` apparatus now serves as **average-tool reference points** for comparison.

**P1 status:** the representative **three-platform end-to-end validation is complete** (DLPFC / Xenium MS1 / MOSTA E11.5). **P1.1 small-baseline comparison is complete** for Xenium MS1 and MOSTA E11.5. Current priority is planner/tool-selection cleanup for very large SDD runs before any single-platform metric optimization.

This project is independent of `/mnt/f/MetricImprover` (a separate project).

For the clearest current-state summary and next execution plan, read `docs/CURRENT_PROJECT_STATUS.md`.

## Current best (tag `milestone-dlpfc-0.54` @ `eb5d656`; latest code stabilization `73b7eba`; code/data baseline `e0dc5c4`)

| Dataset / Build | ARI | NMI | Best column | Output |
|---|---|---|---|---|
| Human DLPFC 151673 (P1 Visium) | **0.6465** | 0.7445 | `graphst_domains` | `outputs/p1_three_platform_20260530/dlpfc_151673/` |
| Xenium MS1 mouse brain (P1 Xenium) | **0.1989** | 0.3717 | `novae_domains_17` / `novae_domains` | `outputs/p1_three_platform_20260530/xenium_v1_mouse_brain_section_1_novae_override/` |
| MOSTA E11.5 embryo (P1 Stereo-seq) | **0.3251** | 0.4180 | `novae_domains_19` / `novae_domains` | `outputs/p1_three_platform_20260530/mosta_e11_5_novae_override/` |
| Human DLPFC 151673 (agent best) | **0.5356** | 0.6445 | `graphst_domains` (n=7) | `outputs/dlpfc_20260423_232808/` |
| Human DLPFC 151673 (seeded bless v3) | **0.5240** | 0.6189 | `graphst_domains` | `outputs/golden/dlpfc/` (replay strict-pass × 3) |
| Mouse Brain (legacy Visium H&E) | **0.7946** | 0.8223 | `spatial_leiden_novae_fallback` | `outputs/mouse_brain_20260420_104351/` |
| Human Breast Cancer | N/A (no GT) | N/A | `novae_domains` | `outputs/breast_cancer_20260420_104412/` |

P1.1 baseline note: Xenium MS1 now has a strong direct BANKSY reference (**ARI 0.6123 / NMI 0.7367**) and a direct Novae reference (**0.2218 / 0.3734**). MOSTA E11.5 has stronger direct SPACEL/ADEPT references (**0.4090 / 0.6251**, **0.4296 / 0.6239**) than the current Novae-only agent route. The next engineering target is therefore tool selection, not generic metric chasing.

Variance note: same commit re-runs land in a window (DLPFC 0.40–0.55) because LLM plan sampling + STAGATE/GraphST random seeds both vary. The parallel-tool strategy (run scout top-2/3 side by side, let ARI pick) raises the floor; the **`bless` subcommand** + deterministic seed injection give a reproducible golden notebook for paper submission.

## How it works (one picture)

```
h5ad → _load_data → DataScoutAgent
                    │   profile + topology + scout_report (top-k tools per category)
                    │
                    ▼
            PlannerAgent ──┐
                           ├─ debate (max 3 rounds)
            AnalystAgent ──┤
                           ├─ ModeratorAgent (rubric, early stop / force revise)
                           ▼
                   approved plan
                           │
               ┌───────────┴───────────┐
               ▼                       │
    for step in plan.steps:            │
       AnalystAgent.execute_step_direct      # one LLM call → code → Jupyter kernel
       InterpreterAgent                      # text findings
       VLMInterpreter (if figure-bearing)    # independent H&E / PNG read
       KnowledgeValidator                    # [CONFIRMED] / [EVIDENCE_MISSING]
       if step failed or evidence missing:   # up to 2× per run
           PlannerAgent.inject_fix_step → plan.insert(idx+1, fix)
               │
               ▼
     NotebookBuilder → main_notebook.ipynb + result.json (ARI/NMI)
```

Six agents, all LLM-mediated through `litellm` → the proxy configured in `.env.local` (`ANTHROPIC_BASE_URL`) → `claude-sonnet-4-6`. VLM and Moderator are lazy-initialized and degrade to no-op on failure; the main pipeline never blocks on them.

## Repository layout

```
run_agent.py                       CLI entry: python -u run_agent.py --dataset <name>

src/spatial_explorer/
  agents/                          # The six agents + supporting machinery
    orchestrator.py                # pipeline coordinator, replan logic, report building
    planner_agent.py               # LLM plan generation + inject_fix_step
    analyst_agent.py               # execute_step_direct: code gen + Jupyter kernel
    moderator_agent.py             # third-party rubric scorer (break Planner-Analyst collusion)
    vlm_interpreter.py             # cross-modal PNG reader (H&E / spatial plots)
    interpreter_agent.py           # text-findings interpreter
    knowledge_validator.py         # evidence grounding check
    column_normalizer.py           # rename <tool>_labels → <tool>_domains; detect silent leiden fallback
    column_naming.py               # AGENT_COLUMN_TOKENS — single source of truth for tool names
    tool_fidelity.py               # detect silent tool failures + retry hint
    notebook_builder.py            # assemble main_notebook.ipynb with embedded figures
    llm_utils.py                   # _completion_with_retry / llm_call / llm_call_json

  data_scout/                      # Algorithmic pre-planner (runs before LLM debate)
    data_profiler.py               # 23-field DataProfile from adata (Moran's I, sparsity, ...)
    topology_classifier.py         # layered / discrete_patches / mixed / ...
    scout_report.py                # DataScoutReport persistence
    data_scout_agent.py            # scout() orchestration; top_k_per_category=5
    tool_match.py / topology_result.py / data_profile.py

  tissue_aware/                    # H&E morphology pipeline
    summary.py                     # get_morphology_summary — never-raise contract
    morphology_analyzer.py         # TissueMorphologyAnalyzer (VLM-backed)
    image_accessors/               # Platform-specific H&E extraction (VisiumAccessor today)
    spatial_planner.py / spatial_validator.py / region_mapper.py / utils.py

  tool_registry/
    tools.json                     # ~200+ WSL2 linux-verified tools with code_template
    tool_selector.py               # hybrid rule + LLM selection
    tool_match.py                  # match_by_data_features + tie-breakers

  skills/                          # Skill templates injected into analyst prompt
    templates/spatial_domain_detection.md
    templates/deconvolution.md
    templates/cell_type_annotation.md  ... (20 skills total)

  prompts/                         # Prompt templates (.txt, loaded with .format())
    moderator.txt / vlm_interpreter.txt / inject_fix_step.txt
    coding_guidelines.txt / coding_system_prompt.txt / ...

  benchmark/                       # Offline evaluation harness
  bridges/                         # R/Python bridges for non-Python tools
  config.py                        # CONFIG singleton read from config/runtime.yaml
  knowledge/                       # Reserved for Phase 6 RAG

config/runtime.yaml                # Tunable thresholds: retry / moderator / fidelity

tests/                             # 17 unit + 4 integration files
  integration/                     # real ToolSelector / nbformat; still mock LLM
  test_orchestrator_real.py        # e2e harness (NOT pytest; runs a full pipeline)

vendored/cellvoyager/              # Forked CellVoyager (IdeaExecutor + HypothesisGenerator)

data/datasets/<platform>/<name>/   # Input data (WSL2 layout: visium/, visium_hd/, ...)
outputs/<dataset>_<timestamp>/     # Per-run artifacts (main_notebook.ipynb, result.json, ...)
docs/                              # Migration notes, audit reports
```

## Quick start (WSL Linux)

```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
# create .env.local with ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN

export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg

PY=/home/indulge/envs/spatial-explorer/bin/python   # project venv

# default run (back-compat — no subcommand)
$PY -u run_agent.py --dataset dlpfc --max-steps 4 --fast-mode --direct-mode

# reproducibility subcommands
$PY -u run_agent.py bless   --dataset dlpfc --k 4    # parallel candidates → outputs/golden/<ds>/
$PY -u run_agent.py replay  --dataset dlpfc --strict # bit-exact golden replay
$PY -u run_agent.py eval    --dataset dlpfc --k 30   # distribution sweep (resumable)
```

> **WSL Linux only.** No PowerShell / cmd / Windows Python. `PYTHONPATH` uses colon (`src:vendored`), paths are `/mnt/f/...`, credentials live in `.env.local` (never edit `~/.bashrc` or `~/.claude/`).

Supported datasets (see `run_agent.py::DATASETS`):

| Name | Platform | Ground truth |
|---|---|---|
| `mouse_brain` | squidpy Visium H&E | 15 manual annotations |
| `mouse_brain_anterior` / `mouse_brain_posterior` | 10x Visium | — |
| `dlpfc` / `dlpfc_151507` … `dlpfc_151676` | 10x Visium (LIBD 12 slices) | 7 cortical layers (Maynard barcode map; Br5595 group has 5) |
| `xenium_v1_mouse_brain_section_1/2/3` | 10x Xenium (single-cell) | Salas Allen Brain Atlas P56 manual regions; ARI/NMI on labeled cells |
| `mosta_e11.5` / `mosta_e12.5` | Stereo-seq (MOSTA bin50) | `obs['annotation']` organ labels |
| `breast_cancer` | 10x Visium | — |

**FINAL 17-slice main roster** (DLPFC×12 + Xenium V1 Mouse Brain MS1/2/3 + MOSTA E11.5/E12.5) spans all three supported platforms. Janesick Xenium and MOSTA E9.5/E14.5/E16.5 remain registered as supplementary legacy datasets, but they are not the main paper-faithful comparison set. See `data/datasets/DATASETS.md` and `SpatialExplorer_FINAL_Datasets_and_Baselines.md`.

## Reproducibility & average-tool comparison

Three production subcommands implement bless / replay / eval:

```bash
$PY -u run_agent.py bless   --dataset dlpfc --k 4    # K candidates → outputs/golden/<ds>/
$PY -u run_agent.py replay  --dataset dlpfc --strict # nbclient bit-exact replay against golden
$PY -u run_agent.py eval    --dataset dlpfc --k 30   # distribution sweep, resumable
```

A 139-tool independent baseline apparatus lives in `baselines/` (6 host conda envs, Dockerfiles, smoke harness, and per-tool runners). It includes 21 spatial-domain-detection tools after adding ADEPT / BASS / Spatial-MGCN / SPACEL on 2026-05-29. Its role is to provide **average/typical-tool reference numbers** per dataset so the agent's output can be shown to be competitive — not to chase SOTA. See `REPRODUCING.md` for the connectivity gate and `docs/history/` for the full project history.

## Output layout

```
outputs/{dataset}_{timestamp}/
├── main_notebook.ipynb          # evidence-chain notebook with embedded figures
├── result.json                  # metadata + accuracy (ARI/NMI per agent column)
├── run_log.txt                  # teed stdout/stderr from the run
├── scout_report.json            # DataScout artifact
├── data/adata_cache.h5ad        # adata after the agent wrote its columns
├── sub_notebooks/stepN_*.ipynb
├── figures/*.png
└── csv/*.csv
```

## Reading order for a new session

1. [`HANDOFF.md`](HANDOFF.md) — current tag, workflow, what to read next
2. [`CLAUDE.md`](CLAUDE.md) — Claude Code working rules + Key Results
3. [`PROJECT_STATUS.md`](PROJECT_STATUS.md) — full architecture, stable modules, runtime details
4. [`docs/history/README.md`](docs/history/README.md) — project history archive (timeline / decisions / gotchas / sessions) — read this if you're a new Claude Code session inheriting the project
5. [`REPRODUCING.md`](REPRODUCING.md) — 139-tool connectivity gate + 21-tool baseline runner notes

## Citation

If you use this work, please cite:
- This project (paper in preparation)
- CellVoyager: Alber et al., Nature Methods 2026
- spatialLIBD: Maynard et al., Nature Neuroscience 2021
