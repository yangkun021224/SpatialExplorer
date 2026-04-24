# CLAUDE.md — SpatialExplorer project rules for Claude Code

> Read this file first. Then `HANDOFF.md` for current tag / golden runs, and `PROJECT_STATUS.md` for the full architecture + module detail.

## Current best

Tag `milestone-dlpfc-0.54` @ `eb5d656`. Single-provider `claude-sonnet-4-6` via flashapi.

| Dataset | ARI | Best column | Output |
|---|---|---|---|
| DLPFC 151673 | **0.5356** | `graphst_domains` | `outputs/dlpfc_20260423_232808/` |
| Mouse Brain | **0.7946** | `spatial_leiden_novae_fallback` | `outputs/mouse_brain_20260420_104351/` |

Re-running the same commit yields ARI in a window (DLPFC 0.40–0.55) due to LLM plan sampling + clustering seed variance. The parallel-tool strategy raises the floor, not the ceiling.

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
- **Do NOT** run `run_agent.py` or any end-to-end test — the user runs everything in PowerShell, then pastes results back
- **Do NOT** run GPU / long-running scripts
- **Do NOT** touch `vendored/cellvoyager/` (forked with 3 modified files + .bak backups)
- **Do NOT** touch `outputs/` (it's `.gitignore`d)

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

## Running (user in PowerShell, not Claude Code)

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"
python -u run_agent.py --dataset <mouse_brain|dlpfc|breast_cancer|...> --max-steps 4 --fast-mode --direct-mode
```

Datasets in `run_agent.py::DATASETS`. API config via `.env.local` (prefixed `FLASHAPI_*` or flat `ANTHROPIC_*`); `run_agent._apply_api_config` materializes the former onto the latter at startup.

## Tests

```bash
# Unit only (fast, ~30s)
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -m "not integration" -v

# Full (unit + integration, ~3 min)
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -v
```

All unit tests mock the LLM. Integration layer (`tests/integration/`) uses the real `ToolSelector`, real `nbformat`, real `DataProfiler`, but still mocks the LLM. Don't add real-LLM tests — that's the user's PowerShell job via `run_agent.py`.

## Gotchas

- `response_format={"type":"json_object"}` does NOT work with the Anthropic proxy — `_extract_json()` handles this
- `instructor + litellm` occasionally fails JSON parsing — Patch 2 in `vendored/cellvoyager/execution/legacy.py` catches it
- `_completion_with_retry` retries 2× on 524/timeout/overloaded with 30s/60s backoff
- `load_dotenv(..., override=True)`: parent shell's `ANTHROPIC_MODEL` will override `.env.local` — clear it first if switching
- DLPFC `.h5` is actually `.h5ad` format; `sc.read_h5ad()` works, `sc.read_visium()` would fail
- Breast cancer `.h5` is real 10x format; `sc.read_h5ad()` raises, fallback to `sc.read_visium()`
- `ANTHROPIC_AUTH_TOKEN` is mapped to `ANTHROPIC_API_KEY` at startup (multiple entry points do this)
- Skill templates are loaded via `open().read()` + `.format()` — use `{{` to escape a literal `{`
- `_LiteLLMClientShim` intercepts hardcoded `gpt-4o` references still left in vendored CellVoyager legacy code
