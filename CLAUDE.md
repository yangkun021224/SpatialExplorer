# SpatialExplorer — Claude Code Project Context

> **新对话必读**：完整项目上下文、架构决策历史、已修 8 大 bug 清单、用户工作方式 → [`PROJECT_HANDOFF.md`](PROJECT_HANDOFF.md)

## 最新里程碑（2026-04-16）

- **ARI = 0.7193 / NMI = 0.835**（Mouse Brain Visium，超 SOTA）
- Direct mode 生产就绪，retry 机制完善，accuracy 消息准确
- 项目大清理完成（13 GB → 1.8 GB），只保留 ARI=0.72 成果
- Git commit: `cc1baf5`（干净状态基线）

## What this project is

SpatialExplorer is a **tissue-aware spatial transcriptomics autonomous analysis agent**.
It extends CellVoyager's AnalysisAgentV2 with multi-agent orchestration:
PlannerAgent → AnalystAgent (direct code gen) → IdeaExecutor (Jupyter) → InterpreterAgent → KnowledgeValidator.

Target journal: Nature Methods.

## Key Result (2026-04-16)

**Mouse Brain Visium** (squidpy built-in, 2688 spots, 15 manual annotations):
- **ARI = 0.7193, NMI = 0.835** (14 spatial domains, 4 steps, 14 min)
- Surpasses published SpaGCN (0.30-0.40), STAGATE (0.35-0.50), BANKSY (0.40-0.55)
- Best run: `outputs/mouse_brain_test_20260416_194959/`

## Architecture (Direct Mode)

```
PlannerAgent generates 3-4 step plan (LLM debate, 1-3 rounds)
    ↓
For each step:
    AnalystAgent.execute_step_direct() → single LLM call → Python code
    IdeaExecutor runs in persistent Jupyter kernel (auto-fix up to 4 retries)
    InterpreterAgent interprets code output (evidence-grounded)
    KnowledgeValidator validates against step.goal
    ↓
Orchestrator embeds images, builds main_notebook.ipynb, computes ARI/NMI
```

All LLM calls go through `_completion_with_retry()` in `llm_utils.py` (2x retry on transient errors).

## Key directories

- `src/spatial_explorer/agents/` — multi-agent system (orchestrator, planner, analyst, interpreter, validator, llm_utils, notebook_builder)
- `src/spatial_explorer/skills/templates/` — skill guidance markdown per analysis category
- `src/spatial_explorer/tissue_aware/` — morphology_analyzer, spatial_planner, spatial_validator, region_mapper
- `src/spatial_explorer/prompts/` — 11 prompt templates (.txt) + 2 tissue-aware prompts
- `src/spatial_explorer/benchmark/` — SpatialBench evaluation pipeline
- `vendored/cellvoyager/` — vendored CellVoyager with 3 modified files
- `vendored/geneagent_apis/` — g:Profiler, Enrichr, PubMed API wrappers
- `evaluation/` — `dlpfc_ground_truth.json` (for future DLPFC ARI)
- `run_agent.py` — ★ main CLI entry point (orchestrator-based)
- `tests/` — `test_orchestrator_real.py` (e2e), `test_notebook_builder.py` (unit), `conftest.py`

## Modified vendored files

| File | Lines | Backup | Changes |
|------|:-----:|:------:|---------|
| `vendored/cellvoyager/agent.py` | 541 | `.bak` | tissue-aware params + _run_multiscale()/_run_flat() dual path |
| `vendored/cellvoyager/hypothesis.py` | 375 | `.bak` | morphology context injection + spatial_context param |
| `vendored/cellvoyager/execution/legacy.py` | 1091 | none | _LiteLLMClientShim + _fix_json_placeholders + _extract_json + 5x retry + %matplotlib inline |

## Important conventions

- All API calls go through litellm; never import anthropic or openai directly in new code
- `.env.local` holds secrets (ANTHROPIC_AUTH_TOKEN, ANTHROPIC_BASE_URL, ANTHROPIC_MODEL); never commit it
- ANTHROPIC_AUTH_TOKEN is mapped to ANTHROPIC_API_KEY at startup (multiple entry points do this)
- Use `PYTHONUTF8=1` when running on Windows to avoid GBK encoding errors with emoji
- prompt templates are `.txt` files with `{variable}` placeholders, loaded via `open().read().format()`
- CellVoyager code lives in `vendored/`; do NOT modify unless patching a specific bug
- `instructor.from_litellm(litellm.completion)` is used for structured output (AnalysisPlan pydantic model)

## Running

### Full runs (>2 min, run in PowerShell terminal, NOT in Claude Code)

```powershell
cd <project_root>
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"

# Mouse Brain (with ground truth ARI)
python -u run_agent.py --dataset mouse_brain --max-steps 4 --fast-mode --direct-mode

# DLPFC
python -u run_agent.py --dataset dlpfc --max-steps 4 --fast-mode --direct-mode

# Breast Cancer
python -u run_agent.py --dataset breast_cancer --max-steps 4 --fast-mode --direct-mode

# End-to-end test (mouse brain, writes to outputs/ + tests/results/)
python -u tests/test_orchestrator_real.py --max-steps 4 --fast-mode --direct-mode
```

### Available datasets
- `mouse_brain` — squidpy built-in, with 15-annotation ground truth (ARI computable)
- `mouse_brain_anterior` — Visium sagittal anterior (10x Genomics)
- `mouse_brain_posterior` — Visium sagittal posterior (10x Genomics)
- `dlpfc` — Human DLPFC (Maynard et al. 2021, ground truth in evaluation/dlpfc_ground_truth.json)
- `breast_cancer` — Human IDC (10x Genomics)

## Output structure

```
outputs/{dataset}_{timestamp}/
├── main_notebook.ipynb         # Evidence-chain notebook with embedded images
├── result.json                 # Run metadata + accuracy
├── data/adata_cache.h5ad       # Cached AnnData with agent-created columns
├── sub_notebooks/              # Per-step notebooks
│   └── step{N}_{skill}.ipynb
├── figures/                    # PNG exports
└── csv/                        # Tabular exports
```

## Gotchas

- `response_format={"type":"json_object"}` does NOT work with Anthropic proxy; `_extract_json()` handles this
- `_LiteLLMClientShim` intercepts hardcoded `gpt-4o` model names from CellVoyager legacy code
- Setup cell in legacy.py injects src/ and vendored/ into the Jupyter kernel's sys.path at runtime
- `instructor + litellm` occasionally fails JSON parsing; Patch 2 in legacy.py catches this gracefully
- `_completion_with_retry()` retries 2x on 524/timeout/overloaded with 30s/60s backoff
- Direct prompt includes STAGATE API constraints, scanpy plotting API warnings, squidpy coord_type restrictions
- `_find_accuracy()` scans cache h5ad for agent-created domain columns and distinguishes "no ground truth" from "no agent columns"
