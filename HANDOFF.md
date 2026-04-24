# HANDOFF — SpatialExplorer

> The first file a new session should read. For rules, go to `CLAUDE.md`. For the full architecture, go to `PROJECT_STATUS.md`.

## Current state

- **Tag**: `milestone-dlpfc-0.54` @ `eb5d656`
- **HEAD**: `eb5d656` — `docs(milestone-dlpfc-0.54): update CLAUDE/PROJECT_STATUS/HANDOFF/README`
- **Best numbers**: DLPFC ARI **0.5356** (`graphst_domains`), Mouse Brain ARI **0.7946** (`spatial_leiden_novae_fallback`)
- **API**: single provider — `claude-sonnet-4-6` via flashapi proxy
- **Variance**: DLPFC same-commit re-runs land in **0.40–0.55**. LLM plan sampling + clustering seeds vary. The `milestone-dlpfc-0.54` parallel-tool strategy is an ARI floor-raiser, not a ceiling lock.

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

| Tag | Dataset | ARI | Path |
|---|---|---|---|
| `milestone-dlpfc-0.54` | DLPFC | **0.5356** | `outputs/dlpfc_20260423_232808/` |
| `phase5-regression-2026-04-20` | Mouse Brain | 0.7946 | `outputs/mouse_brain_20260420_104351/` |
| `phase5-regression-2026-04-20` | DLPFC | 0.4425 | `outputs/dlpfc_20260420_105548/` |
| `phase5-regression-2026-04-20` | Breast Cancer | — | `outputs/breast_cancer_20260420_104412/` |

## Workflow (three actors)

- **User** (human): runs `run_agent.py` in PowerShell, pastes results back
- **Claude Code** (VSCode-integrated agent): edits code, `git commit`, reports diff + hash
- **Conversational Claude**: reads artifacts, writes instruction blocks for Claude Code, interprets results

The user's PowerShell setup:
```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"
python -u run_agent.py --dataset <name> --max-steps 4 --fast-mode --direct-mode
```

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

1. **Read** `CLAUDE.md` (rules) → `PROJECT_STATUS.md` (architecture)
2. **Verify** git state: `git log --oneline -3` (HEAD should be `eb5d656`); `git tag -l | grep milestone` (should see `milestone-dlpfc-0.54`)
3. **Ask** the user what they want to improve. Likely candidates:
   - **DLPFC floor raise**: fix STAGATE/GraphST random seeds and confirm with 3–5 re-runs that the ARI distribution tightens
   - **Plan stability**: widen the Analyst review_plan Python override so Round 1 doesn't reject on single-criterion < 7 (this is what cost the 0.54 follow-up run 0.22 ARI)
   - **Parallel-step best-of voting**: when planner spawns 2–3 parallel tools, compute per-column ARI against a proxy and pick automatically
   - **Novae API drift (D24)**: `num_workers` kwarg dropped upstream — unpin next Novae bump
   - **BANKSY naming honesty**: code template still emits `banksy_labels` instead of `banksy_domains`; tighten prompt
4. **Do NOT** run `run_agent.py` yourself — the user owns that.

## Production API notes

- Single provider: `claude-sonnet-4-6` via flashapi. GPT-5 / dual-provider dispatch removed 2026-04-20.
- `.env.local` supports either prefixed form (`FLASHAPI_*`) or flat (`ANTHROPIC_*`). `run_agent._apply_api_config` materializes prefixed → flat at startup.
- `ANTHROPIC_AUTH_TOKEN` → `ANTHROPIC_API_KEY` mapping happens at multiple entry points.
- `.env.local` is git-ignored. Do not commit credentials.
