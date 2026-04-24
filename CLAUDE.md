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

## Key Results (2026-04-23, `milestone-dlpfc-0.54` @ `9304cb1`) — **current best**

单 provider flashapi / claude-sonnet-4-6，pre-session 设计债合入之上的一次 DLPFC 新高：

| Dataset | ARI (best col) | Steps | Replan | Output |
|---|---|---|---|---|
| dlpfc 151673 | **0.5356** (`graphst_domains`, n=7) | 5/5 (1 consistency-triggered [FIX]) | ✅ 1× | `outputs/dlpfc_20260423_232808` |
| — also | 0.2959 (`stagate_domains`, n=7) | — | — | — |

相对 `phase5-regression-2026-04-20` baseline：DLPFC +0.0931（0.4425 → 0.5356）。
Moderator R1 total=8.0 (continue_debate) + analyst-approved → 一轮 debate 收敛；Step 4 neighborhood enrichment KeyError 被 consistency replan 自动修好（`[FIX] Visualize Neighborhood Enrichment from Stored Results`）。

核心驱动（全部在 commit `9304cb1`）：
1. **Planner 并行工具策略**：`planner_agent.py` 系统提示改为 "scout top-2~3 within 0.5 score → 并行 run all" —— DLPFC layered topology 下 GraphST / STAGATE / Novae 同 7.00 分，现在直接全跑，让 ARI 选最好
2. **Scout top_k_per_category 3→5**：`data_scout_agent.py` 防止 tiebreaker 把 STAGATE 从 planner 视野里截掉
3. **tools.json 扩展**：`src/spatial_explorer/tool_registry/tools.json` +3670 行 WSL2 linux verified 工具
4. **Leiden_fallback 契约硬化**：`spatial_domain_detection.md` + `deconvolution.md`，`<tool>_domains` 禁止静默回退到 leiden；`dominant_cell_type` 禁止被 clustering 列伪装
5. **StepResult.skill_category / selected_tools** 审计字段入 `result.json`
6. **CONFIG.retry / CONFIG.moderator** 阈值接通（原 hardcoded 常量保留作为 fallback）

⚠️ **LLM 采样方差**：同一 commit 再跑 DLPFC，ARI 落点在 0.40–0.55 区间，0.54 是一次好种子快照，不等于稳态。并行工具策略是"抬底"不是"抬顶"——重跑时底线明显提升，顶线还是 seed-dependent。

## Key Results (2026-04-20, Phase 5 regression — `phase5-regression-2026-04-20` @ HEAD)

Phase 5 收官回归（flashapi Claude Sonnet 4.6 单 provider）在 Phase 5 6 项设计债修复之上追加了 3 项 follow-up：
1. **Bug 1**: `moderator_agent._format_data_context` 字段名修正（`n_obs`/`n_vars`，保留 legacy alias）
2. **Bug 2**: `analyst_agent.execute_step_direct` 新增 Python 端 `n_clusters_target` 正则替换（deterministic，从 `domain_context["n_classes"]` 注入）
3. **Plan A**: `DataScoutReport` 加 `morphology_summary` 字段持久化

（2026-04-20 晚 cleanup：GPT-5 dedicated routing / `--api-provider {flashapi,timicc}` 双 provider 全量移除 —— 全流程只跑 claude-sonnet-4-6 via flashapi，一次 API 路径。）

**2026-04-20 flashapi 3 数据集回归**（commits `29369ff` + `9018dc0`）:

| Dataset | ARI (best col) | Steps | Replan |
|---|---|---|---|
| mouse_brain | **0.7946** (`spatial_leiden_novae_fallback` / `spatial_leiden_spagcn_fallback`) | 5/5 (1 consistency-triggered [FIX]) | ✅ 1× |
| dlpfc 151673 | **0.4425** (`stagate_domains`) | 4/4 | ⚪ |
| breast_cancer | N/A (no GT) | 4/4 | ⚪ |

相对 Phase 5 2026-04-20 早 run baseline：mouse_brain +0.30 ARI，DLPFC +0.09 ARI；replan + fix-step 机制首次在真实回归中被自然触发。详见 `PROJECT_STATUS.md` §4.3 与 §9。

## Key Results (2026-04-20 早, Phase 5 complete — `phase5-complete` @ `7850247`)

Phase 5 在 Phase 4 基础上合入 6 项设计债修复：(1) VLM CONFLICT → replan 闭环；(2) DLPFC n_classes + KNN refinement 注入；(3) Moderator DATA CONTEXT 注入；(4) column_normalizer 补齐 tool-tagged sweep + parallel abstain（D22 closed）；(5) BANKSY bracket-refine；(6) fix-step consistency 抑噪 + planner 平局并行 tie-breaker。

## Key Results (2026-04-18, Phase 4 complete — `phase4-complete` @ `97458d5`)

详细 commit timeline / 模块清单 / 端到端验证报告 在 `PROJECT_STATUS.md`。

Phase 3 baseline（参考）:

| Dataset | ARI | NMI | Method | Scout Top-1 | Aligned? |
|---------|------|------|--------|-------------|----------|
| mouse_brain | **0.7197** | 0.8223 | banksy_domains (scout-selected) | BANKSY | ✅ |
| dlpfc 151673 | **0.2945** | 0.4181 | graphst_domains (scout-selected) | GraphST | ✅ |
| breast_cancer | N/A | N/A | novae_domains (scout-selected) | Novae | ✅ |

**Phase 4 morphology 接通后 3 数据集端到端回归（2026-04-18 22:42–22:45）**:

| Dataset | ARI | NMI | Best column | Histology in topology.reasoning |
|---------|------|------|--------|---|
| mouse_brain | 0.4922 | 0.6985 | banksy_domains | ✅ "hippocampus, striatum, thalamus, cortex, white matter" |
| dlpfc 151673 | 0.3545 | 0.5012 | graphst_domains | ✅ "parallel laminar cortical architecture" |
| breast_cancer | N/A | N/A | novae_domains | ✅ "6 distinct compartments: tumor nests, desmoplastic stroma, immune infiltrates, vasculature" |

3/3 dataset 的 `scout_report.json::topology.reasoning` 都引用了 H&E 视觉证据，证明 morphology pipeline 全程贯通；scout-tool alignment 100%。

**Phase 4 已合入模块** (HEAD `97458d5`):
- code_template 注入：4 个 verified 工具 (GraphST/STAGATE/Novae/BANKSY)
- VLMInterpreter（cross-modal defense）
- ModeratorAgent（rubric scoring + 早停/强制 revise）
- inject_fix_step（增量 replan，max 2 次 / run）
- **Morphology pipeline (Tasks 4.4-c/d/e)**: `tissue_aware/summary.py::get_morphology_summary` → `TopologyClassifier.classify(..., morphology_summary=)` → `PlannerAgent._build_scout_context_section(..., morphology_summary=)`

**测试**: 155 tests / 13 files (131 baseline + 24 morphology), 全 mock LLM。

## Architecture (Direct Mode, Phase 4 完成版)

```
★ tissue_aware.get_morphology_summary(adata, has_he_image=True) → morphology_summary (str | None)
DataScoutAgent.scout(adata, morphology_summary=…)
    ↓ TopologyClassifier.classify(profile, morphology_summary=…) injects [## Histology Observation]
    ↓ scout_report
debate loop (≤ 3 rounds):
    PlannerAgent.generate_plan_llm(scout_report, morphology_summary=…)
        → _build_scout_context_section injects [### Tissue Morphology] → plan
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
`get_morphology_summary` follows the same永不抛异常 contract: any failure (no H&E, parse error, API error, empty response) → returns `None`, downstream skips the histology section automatically.

## Key directories

- `src/spatial_explorer/agents/` — multi-agent system (orchestrator, planner, analyst, interpreter, validator, llm_utils, notebook_builder)
- `src/spatial_explorer/skills/templates/` — skill guidance markdown per analysis category
- `src/spatial_explorer/tissue_aware/` — morphology_analyzer, spatial_planner, spatial_validator, region_mapper, **summary.py (Phase 4 `get_morphology_summary` entry, 132 lines)**
- `src/spatial_explorer/prompts/` — 11 prompt templates (.txt) + 2 tissue-aware prompts
- `src/spatial_explorer/benchmark/` — SpatialBench evaluation pipeline
- `vendored/cellvoyager/` — vendored CellVoyager with 3 modified files
- `vendored/geneagent_apis/` — g:Profiler, Enrichr, PubMed API wrappers
- `evaluation/` — `dlpfc_ground_truth.json` (for future DLPFC ARI)
- `run_agent.py` — main CLI entry point (orchestrator-based)
- `tests/` — 13 test files, **155 unit tests** total (all mock LLM, all tmp_path-isolated):
  - Phase 3: `test_data_profiler.py` (17), `test_topology_classifier.py` (21 — incl. 5 morphology), `test_tool_matcher.py` (21), `test_data_scout_agent.py` (13 — incl. 2 morphology)
  - Phase 4: `test_vlm_interpreter.py` (12), `test_moderator_agent.py` (13), `test_planner_inject_fix.py` (14), `test_orchestrator_replan.py` (12), `test_morphology_summary.py` (7), `test_planner_morphology.py` (10)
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
- Single-provider API: entire pipeline (planner/moderator/analyst/VLM/interpreter/validator) runs on `claude-sonnet-4-6` via the flashapi proxy
- `.env.local` supports either flat vars (`ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL` / `ANTHROPIC_MODEL`) or prefixed form (`FLASHAPI_*`); `run_agent._apply_api_config` materializes the prefixed form onto `ANTHROPIC_*` at startup. Never commit `.env.local`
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

### Phase 4 模块已稳定 — 不要动 (2026-04-18, tag `phase4-complete`)

以下 Phase 4 模块已 e2e 验证完成（3 数据集 morphology 接通 + Moderator 早停 + scout-tool alignment 100%），一律不动：

- `src/spatial_explorer/agents/vlm_interpreter.py` (280 行)
- `src/spatial_explorer/agents/moderator_agent.py` (245 行)
- `src/spatial_explorer/agents/planner_agent.py`:
  - `inject_fix_step` (L462-559)
  - `_build_scout_context_section` 的 `morphology_summary` 注入分支 (Task 4.4-e)
  - `generate_plan_llm` / `revise_plan_llm` 的 `morphology_summary` 透传签名 — 不要去掉
- `src/spatial_explorer/agents/orchestrator.py` 里:
  - `MAX_FIX_STEPS_PER_RUN = 2` (L142) — 不要改阈值
  - `_VLM_SKILL_CATEGORIES` frozenset (L145) — 不要扩白名单
  - replan 分支 (L691-718) — 不要改触发条件
  - `_should_inject_fix_step` / `_fix_reason_from_result` (L789-803)
  - VLM/Moderator lazy init (L148-181) — 不要改成 fail-fast
  - `run(..., morphology_summary=None)` + `_debate_plan` 透传链 (Task 4.4-c/e) — 不要改成必传
- `src/spatial_explorer/data_scout/topology_classifier.py::classify` 的 `morphology_summary` 参数与 `## Histology Observation` 注入段 (Task 4.4-d) — 不要去掉默认 None
- `src/spatial_explorer/data_scout/data_scout_agent.py::scout` 的 `morphology_summary` 透传 (Task 4.4-c/d) — 不要去掉
- `src/spatial_explorer/tissue_aware/summary.py::get_morphology_summary` (132 行) — Phase 4 morphology pipeline 入口
- `run_agent.py` 里 `_load_data` 之后调用 `get_morphology_summary` 的 block (Task 4.4-c)
- `src/spatial_explorer/prompts/{vlm_interpreter,moderator,inject_fix_step}.txt` — 不要改 rubric / 输出 schema

**Phase 4 永不抛异常契约**：`VLMInterpreter.interpret_figures` / `ModeratorAgent.score_round` / `PlannerAgent.inject_fix_step` / `tissue_aware.get_morphology_summary` 四者任意失败必须返回安全默认值 (空 evidence / continue_debate verdict / None / None)，主 pipeline 永远不被它们打断——这是 Phase 4 的核心鲁棒性设计，不要回退。

### `milestone-dlpfc-0.54` 锁定 (2026-04-23, tag `milestone-dlpfc-0.54` @ `9304cb1`)

`9304cb1` 是当前 DLPFC 最佳 ARI 快照（0.5356）的基线代码，以下改动不可回退：

- `src/spatial_explorer/agents/planner_agent.py` L750 附近的 **scout top-2/3 within 0.5 → parallel** 规则 — 不要改回 "prefer GraphST on DLPFC" 单选式启发
- `src/spatial_explorer/data_scout/data_scout_agent.py::DataScoutAgent.__init__` 的 `top_k_per_category` **默认 5**（原为 3）— 不要下调，planner 需要看到 Pareto 前沿完整 top-5
- `src/spatial_explorer/skills/templates/spatial_domain_detection.md` 的 **`<tool>_leiden_fallback` 命名契约**（禁止把 leiden 伪装成 `<tool>_domains`）— 不要去掉；tool-fidelity retry 层依赖这个约定识别 silent failure
- `src/spatial_explorer/skills/templates/deconvolution.md` 的 **`dominant_cell_type` 契约**（必须从 per-cell-type scores 派生，绝不复制 clustering 列）— 不要放宽
- `src/spatial_explorer/tool_registry/tools.json` 的 WSL2 linux verified 扩展（200+ 工具）— 工具条目只能加不能删；改已有工具的 `code_template` 要在 commit message 标注回归风险
- `src/spatial_explorer/agents/orchestrator.py::StepResult.skill_category / selected_tools` 审计字段 — 不要删，result.json 审计 + `column_normalizer` 的 parallel step 检测都依赖
- `src/spatial_explorer/config.py` 经 `CONFIG.retry` / `CONFIG.moderator` 暴露的阈值（`max_fix_steps_per_run` / `max_vlm_triggered_replans_per_run` / `vlm_conflict_min_confidence`）— 类上的 hardcoded 常量保留作为 CONFIG 不可用时的 fallback，不要让它们变成两个真理源

**方差注记**：milestone 标的是**当时那次 run** 的成果，不是稳态复现保证。LLM 采样 + clustering 随机种子双来源方差下，同 commit 重跑 DLPFC 的 ARI 落在 0.40–0.55 区间是正常的。并行工具策略的价值在"抬底"——把 worst-case 从 0.30 提到 0.40，而不是把 best-case 钉死在 0.54。

### 测试规则

- 新测试用 mock / synthetic fixture (tmp_path + 合成 tools registry)
- 不跑真 LLM（那是 validate_*.py 的工作，用户在 PowerShell 执行）
- Unit 层（`tests/test_*.py`）：不读真 tools.json（除非 sanity check 验证加载成功）
- Integration 层（Phase 5.x P5X-4 加入，位于 `tests/integration/`）：允许读真 `tools.json` + 真 `nbformat` + 真 `DataProfiler`，但仍禁止真 LLM；每个用例自动打 `@pytest.mark.integration` 标签
- pytest 运行命令（napari 插件冲突需要禁用）:
```bash
  # 全量（unit + integration）
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -v
  # 只跑快速 unit 层（排除 integration）
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -m "not integration" -v
  # 只跑 integration
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/integration/ -v
```

### 验证脚本规则

- 长期保留 (不是一次性 migration)
- 位于 `scripts/`
- 用户在 PowerShell 运行，不是 Claude Code
- 复用 `run_agent.DATASETS + _load_data`（不重新实现 loader）
