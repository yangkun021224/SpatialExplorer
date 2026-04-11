# SpatialExplorer — Claude Code Project Context

## What this project is

SpatialExplorer is a hypothesis-driven autonomous spatial transcriptomics analysis agent.
It extends CellVoyager's AnalysisAgentV2 to add spatial biology capabilities (squidpy, Moran's I,
ligand-receptor analysis, spatial autocorrelation, tissue priors, etc.).

Target journal: Nature Methods.

## Architecture in one sentence

`SpatialAnalysisAgent` inherits `AnalysisAgentV2` (vendored CellVoyager), uses `HypothesisGenerator`
(instructor + litellm) for hypothesis planning and `IdeaExecutor` (jupyter_client kernel) for
code execution, with all LLM calls routed through `LiteLLMOpenAIClient` → litellm → Anthropic API.

## Key directories

- `src/spatial_explorer/` — core agent code (agent.py, scomni_wrapper.py, tissue_priors.py, verification.py)
- `src/spatial_explorer/prompts/` — 11 prompt templates (.txt), used by HypothesisGenerator and IdeaExecutor
- `src/spatial_explorer/benchmark/` — SpatialBench evaluation pipeline (finding-level + method-level)
- `vendored/cellvoyager/` — vendored CellVoyager with 2 patches (setup cell path injection, next_step error handling)
- `vendored/geneagent_apis/` — g:Profiler, Enrichr, PubMed API wrappers (no auth required)
- `scripts/run_spatial_analysis.py` — main entry point
- `tests/` — 9 test files, some need API access

## Important conventions

- All API calls go through litellm; never import anthropic or openai directly in new code
- `.env.local` holds secrets (ANTHROPIC_AUTH_TOKEN, ANTHROPIC_BASE_URL, ANTHROPIC_MODEL); never commit it
- ANTHROPIC_AUTH_TOKEN is mapped to ANTHROPIC_API_KEY at startup (multiple entry points do this)
- Use `PYTHONUTF8=1` when running on Windows to avoid GBK encoding errors with emoji
- prompt templates are `.txt` files with `{variable}` placeholders, loaded via `open().read().format()`
- CellVoyager code lives in `vendored/`; do NOT modify unless patching a specific bug
- `instructor.from_litellm(litellm.completion)` is used for structured output (AnalysisPlan pydantic model)

## Running

```bash
# Main agent
python scripts/run_spatial_analysis.py --h5ad data/my.h5ad --paper data/summary.txt --name test --num-analyses 1 --max-iterations 3

# Tests
PYTHONUTF8=1 pytest tests/ -v

# Evaluation
python -m spatial_explorer.benchmark.run_finding_judge --bench data/spatialbench/spatialbench.csv --results results/agent.json --findings-dir data/spatialbench/papers/ --output results/judge.json
```

## Gotchas

- `response_format={"type":"json_object"}` does NOT work with Anthropic proxy; `_extract_json_from_response()` handles this
- `LiteLLMOpenAIClient` intercepts hardcoded `gpt-4o` model names from CellVoyager legacy code
- Setup cell in legacy.py injects src/ and vendored/ into the Jupyter kernel's sys.path at runtime
- `instructor + litellm` occasionally fails JSON parsing; Patch 2 in legacy.py catches this gracefully
- B-class SpatialToolkit methods (spatial_domain_identify, stlearn_spatial_trajectory, impute_method_run) raise NotImplementedError
