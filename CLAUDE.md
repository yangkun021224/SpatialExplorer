# SpatialExplorer — Claude Code Project Context

> **新对话必读**：先读本文件，再读 `PROJECT_STATUS.md` 了解完整项目状态、bug fix 历史和架构决策。

## Claude Code 工作规则

- **Claude Code 的职责**: 改代码、git commit、报告 diff stat 和 commit hash
- **Claude Code 不做的事**:
  - 不跑 `python run_agent.py` 或任何端到端测试
  - 不跑需要 GPU/长耗时的脚本
  - 不动 vendored/cellvoyager/ 目录
  - 不改 outputs/ 目录（.gitignore 管着）
  - 用户会在 PowerShell 里跑所有验证和完整 run

## 改动前必读

1. `PROJECT_STATUS.md` — 了解当前状态和历史
2. 相关文件的**当前**内容（Read 工具读），不要靠记忆

## 改动原则

1. **最小改动**: 只改用户要求的文件，不顺手重构其他地方
2. **保留现有 Fix**: Fix A/B/C1/C2 是经过验证的关键修复，不要碰
3. **commit message 格式**: `<type>(<scope>): <description>` 如
   `feat(prompt): ...`, `fix(accuracy): ...`, `fix(loader): ...`
4. **汇报格式**: 每次改完给 user `git diff --stat` + commit hash + 简述

## 禁区

- 不要重写 execute_step_direct 的 kernel 生命周期
- 不要在 Accuracy verification 阶段加 subprocess 或 sleep
- 不要尝试用 GMM/KMeans 替代 Leiden（已证明对 DLPFC 是负效果）
- 不要把 `except Exception` 改回裸 except（已收紧成显式异常列表）

## 代码风格

- 遵循现有文件里的风格（缩进、注释风格、print 格式）
- 新加的 print 语句用 `[module_name] message` 格式（如 `[_load_data] ...`）
- 不要随便 import 新库，除非确实需要

## 当前不要做

- 不要回退任何 Fix
- 不要自作主张提 "refactor" 或 "cleanup" 的 commit
- 不要改 DATASETS 字典的已有字段（除非用户明确要求）

---

## What this project is

SpatialExplorer is a **tissue-aware spatial transcriptomics autonomous analysis agent**.
It extends CellVoyager's AnalysisAgentV2 with multi-agent orchestration:
PlannerAgent → AnalystAgent (direct code gen) → IdeaExecutor (Jupyter) → InterpreterAgent → KnowledgeValidator.

Target journal: Nature Methods.

## Key Results (2026-04-18, Phase 4 functional core complete)

详细 commit timeline / 模块清单 / 端到端验证报告 在 `PROJECT_STATUS.md`。

Phase 3 baseline（Task 4.1-d-4 端到端 ARI 回归前）:

| Dataset | ARI | NMI | Method | Scout Top-1 | Aligned? |
|---------|------|------|--------|-------------|----------|
| mouse_brain | **0.7197** | 0.8223 | banksy_domains (scout-selected) | BANKSY | ✅ |
| dlpfc 151673 | **0.2945** | 0.4181 | graphst_domains (scout-selected) | GraphST | ✅ |
| breast_cancer | N/A | N/A | novae_domains (scout-selected) | Novae | ✅ |

**Phase 4 端到端验证（mouse_brain 2026-04-18 night）**:
- ARI = **0.6306**, NMI = 0.7849（vs Phase 3 baseline 0.4798, **+31%**）
- Moderator R1=4.0 force_revise → R2=8.0 → R3=9.0 early_stop（rubric 真在工作）
- VLM 触发 1 次 confidence=0.88（cross-modal 落地）
- Replan 静默（plan 经 Moderator 加固后无 step 失败，按设计不打扰）

**Phase 4 已合入模块** (HEAD `8a28158`):
- code_template 注入：4 个 verified 工具 (GraphST/STAGATE/Novae/BANKSY)
- VLMInterpreter（cross-modal defense）
- ModeratorAgent（rubric scoring + 早停/强制 revise）
- inject_fix_step（增量 replan，max 2 次 / run）

**待办**: Task 4.4-c/d/e morphology 注入流水线 → Phase 4 收尾打 tag。

## Architecture (Direct Mode, Phase 4 完成版)

```
DataScoutAgent.scout (Profiler + TopologyClassifier + ToolMatcher)
    ↓ scout_report
debate loop (≤ 3 rounds):
    PlannerAgent.generate_plan_llm   → plan
    AnalystAgent.review_plan         → review
    ★ ModeratorAgent.score_round    → rubric verdict
       (≥9.0 early_stop / ≤4.0 force_revise / else continue)
    ↓ approved plan
For each step in plan:
    AnalystAgent.execute_step_direct() → IdeaExecutor (Jupyter, auto-fix ≤3)
    InterpreterAgent.interpret_results (text)
    ★ if step.skill_category ∈ _VLM_SKILL_CATEGORIES:
        VLMInterpreter.interpret_figures(new_pngs) → [VLM_*] blocks
    KnowledgeValidator.validate_findings → status + consistency_issues
    ★ if _should_inject_fix_step(sr) and fix_count < MAX_FIX_STEPS_PER_RUN(=2)
        and not step.is_fix_step:
        fix_step = PlannerAgent.inject_fix_step(...) → Optional[AnalysisStep]
        plan.insert(idx+1, fix_step) + report.replan_events.append(...)
    ↓
Orchestrator embeds images, builds main_notebook.ipynb,
    computes ARI/NMI, writes result.json
    (含 moderator_verdicts / replan_events / scout_report_summary)
```

★ = Phase 4 新增节点（详见 PROJECT_STATUS.md §3）

All LLM calls go through `_completion_with_retry()` in `llm_utils.py` (2x retry on transient errors).
VLM / Moderator are **lazy-initialized** in `Orchestrator.__init__` and degrade gracefully if litellm/API fails — main pipeline never blocks on them.

## Key directories

- `src/spatial_explorer/agents/` — multi-agent system (orchestrator, planner, analyst, interpreter, validator, llm_utils, notebook_builder)
- `src/spatial_explorer/skills/templates/` — skill guidance markdown per analysis category
- `src/spatial_explorer/tissue_aware/` — morphology_analyzer, spatial_planner, spatial_validator, region_mapper
- `src/spatial_explorer/prompts/` — 11 prompt templates (.txt) + 2 tissue-aware prompts
- `src/spatial_explorer/benchmark/` — SpatialBench evaluation pipeline
- `vendored/cellvoyager/` — vendored CellVoyager with 3 modified files
- `vendored/geneagent_apis/` — g:Profiler, Enrichr, PubMed API wrappers
- `evaluation/` — `dlpfc_ground_truth.json` (for future DLPFC ARI)
- `run_agent.py` — main CLI entry point (orchestrator-based)
- `tests/` — 11 test files, **131 unit tests** total (all mock LLM, all tmp_path-isolated):
  - Phase 3: `test_data_profiler.py` (17), `test_topology_classifier.py` (16), `test_tool_matcher.py` (21), `test_data_scout_agent.py` (11)
  - Phase 4: `test_vlm_interpreter.py` (12), `test_moderator_agent.py` (13), `test_planner_inject_fix.py` (14), `test_orchestrator_replan.py` (12)
  - Misc: `test_direct_prompt_injection.py` (4), `test_notebook_builder.py` (11)
  - e2e (PowerShell): `test_orchestrator_real.py` (用户跑，非 pytest)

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
- `dlpfc` — Human DLPFC 151673 (Maynard et al. 2021), GT from barcode_level_layer_map.tsv (7 layers)
- `breast_cancer` — Human IDC (10x Genomics)

## Output structure

```
outputs/{dataset}_{timestamp}/
├── main_notebook.ipynb         # Evidence-chain notebook with embedded images
├── result.json                 # Run metadata + accuracy
├── _PAPER_BASELINE.md          # Paper role tag (if baseline run)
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
- DLPFC .h5 file is actually h5ad format; `sc.read_h5ad()` succeeds, `sc.read_visium()` would fail
- breast_cancer .h5 is real 10x format; `sc.read_h5ad()` raises TypeError, fallback to `sc.read_visium()`

## Phase 3 追加约束 (2026-04-17)

### Phase 3 模块已稳定 — 不要动

以下模块已验证完成，除非明确任务要求不要修改：
- `src/spatial_explorer/data_scout/data_profile.py`
- `src/spatial_explorer/data_scout/data_profiler.py`
- `src/spatial_explorer/data_scout/topology_result.py`
- `src/spatial_explorer/data_scout/topology_classifier.py`
- `src/spatial_explorer/data_scout/scout_report.py`
- `src/spatial_explorer/data_scout/data_scout_agent.py`
- `src/spatial_explorer/tool_registry/tool_match.py`
- `src/spatial_explorer/tool_registry/tool_selector.py` 里的 match_by_data_features
  + tie-breaker helpers

### Phase 2 模块永远不要动

- `run_agent.py` (DATASETS, _load_data)
- `src/spatial_explorer/agents/orchestrator.py`
- `src/spatial_explorer/agents/planner_agent.py`
- `src/spatial_explorer/agents/analyst_agent.py` (包括 _build_direct_prompt)
- `src/spatial_explorer/agents/llm_utils.py`
- `src/spatial_explorer/tool_registry/tools.json`

除非 Task 3.5 明确要求改这些文件（Orchestrator 接入 DataScoutAgent），否则一律不动。

### Phase 4 模块已稳定 — 不要动 (2026-04-18)

以下 Phase 4 模块已 e2e 验证完成 (mouse_brain ARI 0.6306)，除非 Task 4.4-c/d/e 明确要求否则一律不动：

- `src/spatial_explorer/agents/vlm_interpreter.py` (280 行)
- `src/spatial_explorer/agents/moderator_agent.py` (245 行)
- `src/spatial_explorer/agents/planner_agent.py::inject_fix_step` (L462-559)
- `src/spatial_explorer/agents/orchestrator.py` 里:
  - `MAX_FIX_STEPS_PER_RUN = 2` (L142) — 不要改阈值
  - `_VLM_SKILL_CATEGORIES` frozenset (L145) — 不要扩白名单
  - replan 分支 (L691-718) — 不要改触发条件
  - `_should_inject_fix_step` / `_fix_reason_from_result` (L789-803)
  - VLM/Moderator lazy init (L148-181) — 不要改成 fail-fast
- `src/spatial_explorer/prompts/{vlm_interpreter,moderator,inject_fix_step}.txt` — 不要改 rubric / 输出 schema

**Phase 4 永不抛异常契约**：`VLMInterpreter.interpret_figures` / `ModeratorAgent.score_round` / `PlannerAgent.inject_fix_step` 三者任意失败必须返回安全默认值 (空 evidence / continue_debate verdict / None)，主 pipeline 永远不被它们打断——这是 Phase 4 的核心鲁棒性设计，不要回退。

### 测试规则

- 新测试用 mock / synthetic fixture (tmp_path + 合成 tools registry)
- 不跑真 LLM（那是 validate_*.py 的工作，用户在 PowerShell 执行）
- 不读真 tools.json（除非 sanity check 验证加载成功）
- pytest 运行命令（napari 插件冲突需要禁用）:
```bash
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -v
```

### 验证脚本规则

- 长期保留 (不是一次性 migration)
- 位于 `scripts/`
- 用户在 PowerShell 运行，不是 Claude Code
- 复用 `run_agent.DATASETS + _load_data`（不重新实现 loader）
