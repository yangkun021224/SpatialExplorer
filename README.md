# SpatialExplorer

> Tissue-aware, autonomous analysis agent for 10x Visium spatial transcriptomics. Input: an `.h5ad` (or `.h5`); output: an evidence-grounded Jupyter notebook + `result.json` with ARI/NMI. No human in the loop.

Target journal: **Nature Methods**.

## Current best (tag `milestone-dlpfc-0.54` @ `eb5d656`)

| Dataset | ARI | NMI | Best column | Output |
|---|---|---|---|---|
| Human DLPFC 151673 | **0.5356** | 0.6445 | `graphst_domains` (n=7) | `outputs/dlpfc_20260423_232808/` |
| Mouse Brain (Visium H&E) | **0.7946** | 0.8223 | `spatial_leiden_novae_fallback` | `outputs/mouse_brain_20260420_104351/` |
| Human Breast Cancer | N/A (no GT) | N/A | `novae_domains` | `outputs/breast_cancer_20260420_104412/` |

Variance note: same commit re-runs land in a window (DLPFC 0.40–0.55) because LLM plan sampling + STAGATE/GraphST random seeds both vary. The parallel-tool strategy (run scout top-2/3 side by side, let ARI pick) raises the floor, not the ceiling.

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

Six agents, all LLM-mediated through `litellm` → flashapi proxy → `claude-sonnet-4-6`. VLM and Moderator are lazy-initialized and degrade to no-op on failure; the main pipeline never blocks on them.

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
evaluation/                        # Ground truth labels (dlpfc_ground_truth.json)
docs/                              # Migration notes, audit reports
```

## Quick start

```powershell
cd F:\Resource\SpatialExplorer_Standalone
cp .env.local.example .env.local     # edit to set flashapi credentials

$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"
python -u run_agent.py --dataset dlpfc --max-steps 4 --fast-mode --direct-mode
```

Supported datasets (see `run_agent.py::DATASETS`):

| Name | Platform | Ground truth |
|---|---|---|
| `mouse_brain` | squidpy Visium H&E | 15 manual annotations |
| `mouse_brain_anterior` / `mouse_brain_posterior` | 10x Visium | — |
| `dlpfc` | 10x Visium | 7 cortical layers (Maynard barcode map) |
| `breast_cancer` | 10x Visium | — |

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

## Citation

If you use this work, please cite:
- This project (paper in preparation)
- CellVoyager: Alber et al., Nature Methods 2026
- spatialLIBD: Maynard et al., Nature Neuroscience 2021
