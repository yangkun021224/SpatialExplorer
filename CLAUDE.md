# SpatialExplorer — Claude Code Project Context

## What this project is

SpatialExplorer is a **tissue-aware spatial transcriptomics autonomous analysis agent**.
It extends CellVoyager's AnalysisAgentV2 with three innovations:
1. VLM H&E morphology analysis → morphology-guided hypothesis generation
2. 4-layer multi-scale spatial planning (domain discovery → characterization → inter-domain → integration)
3. Moran's I spatial validation + H&E cross-validation

Target journal: Nature Methods.

## Architecture

```
VLM analyzes H&E → tissue regions + hypothesis seeds
    ↓
Multi-scale planner generates 4-layer analysis plan
    ↓
For each scale: LLM generates hypothesis → writes code → Jupyter executes → VLM interprets → next step
    ↓
Spatial validation (Moran's I + region consistency check)
```

`SpatialAnalysisAgent` inherits `AnalysisAgentV2` (vendored CellVoyager), uses `HypothesisGenerator`
(instructor + litellm) for hypothesis planning and `IdeaExecutor` (jupyter_client kernel) for
code execution, with all LLM calls routed through `_LiteLLMClientShim` → litellm → Anthropic API.

## Key directories

- `src/spatial_explorer/tissue_aware/` — ★ core new module (860 lines): morphology_analyzer, spatial_planner, spatial_validator, region_mapper
- `src/spatial_explorer/prompts/` — 11 prompt templates (.txt) + 2 tissue-aware prompts
- `src/spatial_explorer/benchmark/` — SpatialBench evaluation pipeline
- `vendored/cellvoyager/` — vendored CellVoyager with 3 modified files (agent.py, hypothesis.py, execution/legacy.py)
- `vendored/geneagent_apis/` — g:Profiler, Enrichr, PubMed API wrappers
- `evaluation/` — ★ evaluation framework (compare, validate, closed-loop)
- `run_tissue_aware_agent.py` — ★ main CLI entry point
- `tests/` — 13 test files, most need API access

## Modified vendored files

| File | Lines | Backup | Changes |
|------|:-----:|:------:|---------|
| `vendored/cellvoyager/agent.py` | 541 | `.bak` | tissue-aware params + _run_multiscale()/_run_flat() dual path |
| `vendored/cellvoyager/hypothesis.py` | 375 | `.bak` | morphology context injection + spatial_context param |
| `vendored/cellvoyager/execution/legacy.py` | 1091 | none | _LiteLLMClientShim + _fix_json_placeholders + _extract_json + 5x retry |

## Important conventions

- All API calls go through litellm; never import anthropic or openai directly in new code
- `.env.local` holds secrets (ANTHROPIC_AUTH_TOKEN, ANTHROPIC_BASE_URL, ANTHROPIC_MODEL); never commit it
- ANTHROPIC_AUTH_TOKEN is mapped to ANTHROPIC_API_KEY at startup (multiple entry points do this)
- Use `PYTHONUTF8=1` when running on Windows to avoid GBK encoding errors with emoji
- prompt templates are `.txt` files with `{variable}` placeholders, loaded via `open().read().format()`
- CellVoyager code lives in `vendored/`; do NOT modify unless patching a specific bug
- `instructor.from_litellm(litellm.completion)` is used for structured output (AnalysisPlan pydantic model)

## Running

### Experiments (>2min, run in PowerShell terminal, NOT in Claude Code)

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"

# Full Agent
python -u run_tissue_aware_agent.py --dataset dlpfc --model claude-sonnet-4-6 --max-iterations 3 --output-dir outputs/experiment_name

# No H&E ablation
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --output-dir outputs/exp_no_he

# Baseline ablation (≈CellVoyager)
python -u run_tissue_aware_agent.py --dataset dlpfc --no-tissue-awareness --flat-planning --output-dir outputs/exp_baseline
```

### Analysis scripts (<2min, OK to run in Claude Code)

```bash
PYTHONUTF8=1 PYTHONPATH="src;vendored" python evaluation/compare_experiments.py
PYTHONUTF8=1 PYTHONPATH="src;vendored" python evaluation/validate_findings.py
PYTHONUTF8=1 PYTHONPATH="src;vendored" python evaluation/closed_loop_eval.py
```

### Available datasets
- `dlpfc` — Human DLPFC (Maynard et al. 2021)
- `breast_cancer` — Human IDC (10x Genomics)
- `mouse_brain_anterior` — Mouse Brain Sagittal (10x Genomics, not yet used)

## Gotchas

- `response_format={"type":"json_object"}` does NOT work with Anthropic proxy; `_extract_json()` handles this
- `_LiteLLMClientShim` intercepts hardcoded `gpt-4o` model names from CellVoyager legacy code
- Setup cell in legacy.py injects src/ and vendored/ into the Jupyter kernel's sys.path at runtime
- `instructor + litellm` occasionally fails JSON parsing; Patch 2 in legacy.py catches this gracefully
- B-class SpatialToolkit methods (spatial_domain_identify, stlearn_spatial_trajectory, impute_method_run) raise NotImplementedError
- Bedrock proxy has 5MB base64 limit → images auto-scaled to 1400px JPEG

## Current state (2026-04-13, Phase 10 complete)

### Experiments completed
- 7 experiments total (A, A2, B, C, D, E, F) across 2 datasets
- 24 Jupyter notebooks generated in `outputs/`
- Note: experiment_A_full was deleted during Phase 6 cleanup (data preserved in summary)

### Key results
| Metric | Full Agent | Baseline |
|--------|:---------:|:--------:|
| DLPFC spatial validation | 63-76% | 43% |
| DLPFC genes selected | 54-58 | 118 |
| Ground-truth recovery (12 findings) | 92% | 100% |
| Scale completion (post-fix) | 100% | 100% |

### JSON fix impact
- Pre-fix (DLPFC): 50% scale completion
- Post-fix (DLPFC + BC): 100% scale completion (zero failures across 48 steps)

### Closed-loop evaluation
- A2 (Full Agent): 11/12 (92%) Maynard 2021 findings recovered
- B (No H&E): 11/12 (92%)
- C (Baseline): 12/12 (100%)
- Only miss: F1 (SNAP25) — pan-neuronal housekeeping gene, agent correctly prioritizes layer-specific markers

### Git history
```
1a1e2bd  Phase 10: documentation update
5730a00  Phase 9: closed-loop evaluation + A2
cd52e36  Phase 8: cross-dataset analysis
72ae61a  Phase 6: robustness fixes + cleanup
f47902f  Phase 5: comparison + validation
2f90099  Phase 4: pre-experiment fixes
945d393  Phase 3: validator + prompt + dry-run
de03188  Phase 2: multi-scale planner + agent
f2e3b09  Phase 1: tissue_aware module
258d70b  Phase 0: VLM validation
```

### Next steps
- **Paper writing** (high priority — data is sufficient)
- Mouse Brain dataset (3rd tissue type validation, optional)
- Re-run DLPFC B/C with fixes (low priority, closed-loop data sufficient)

### Detailed handoff
See `CLAUDE_CODE_HANDOFF.md` for exhaustive project state including vendored file diffs,
experiment details, biological findings, and technical decision records.
