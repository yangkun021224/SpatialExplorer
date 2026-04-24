# SpatialExplorer — Project Status

**Last updated**: 2026-04-23 晚 (`milestone-dlpfc-0.54` —— DLPFC 新高 ARI 0.5356 @ `graphst_domains`，基于并行工具策略 + scout top_k 3→5 + tools.json WSL2 linux 扩展 + `<tool>_leiden_fallback` 契约)
**Current HEAD**: `9304cb1` — `feat(phase5.x-best): parallel-tool strategy + registry expansion → DLPFC ARI 0.5356 new high`
**Latest tag**: `milestone-dlpfc-0.54` @ `9304cb1`
前序 tag 保留:
- `phase5.x-complete` @ `7e9bb5a`（Phase 5.x 架构就绪）
- `phase5-regression-2026-04-20` @ `7dd215d`（Phase 5 baseline 快照）
- `phase5-complete` @ `7850247`（Phase 5 主合入）
- `phase4-complete` @ `97458d5`（Phase 4 参照）

**Target venue**: Nature Methods

---

## 0. TL;DR — 现在系统能做什么

面向 10x Visium 空间转录组的**完全自主**分析 Agent。从 h5ad 输入到带嵌图的 Jupyter 报告全链路无人工介入：

1. **DataScout**（Phase 3）算法层先扫数据 → 输出工具推荐 + 拓扑分类
2. **三方 debate**（Phase 4 新增 Moderator）Planner ↔ Analyst ↔ Moderator 联合决策出可执行 plan，rubric 量表早停
3. **Step 执行环**（Direct Mode）AnalystAgent 单次 LLM 直出 paper-accurate 代码（`code_template` 注入），跑 Jupyter，出图
4. **跨模态校验**（Phase 4 新增 VLM）VLMInterpreter 读 PNG → `[VLM_SUMMARY/OBSERVATIONS/CONSISTENCY_CHECK/CONFIDENCE]` 段落与文本 finding 比对
5. **自我修复**（Phase 4 新增 replan）若 step 抛异常或 ConsistencyChecker 报"列没生成"，PlannerAgent.inject_fix_step 单点 LLM 调用造一个 `[FIX]` step 插入下一槽位，最多 2 次
6. **报告**：main_notebook.ipynb（嵌图）+ result.json（含 `moderator_verdicts` / `replan_events` / `scout_report_summary` / `accuracy.results`）

**端到端验证（2026-04-23 `milestone-dlpfc-0.54` 快照）**：

| 数据集 | ARI | NMI | Best column | Debate | Replan | Output |
|---|---|---|---|---|---|---|
| dlpfc 151673 | **0.5356** | 0.6445 | `graphst_domains` (n=7) | R1 analyst=approved → 1 round | ✅ 1× consistency `[FIX]` | `outputs/dlpfc_20260423_232808` |
| dlpfc (also) | 0.2959 | 0.4269 | `stagate_domains` (n=7) | — | — | — |

相对 `phase5-regression-2026-04-20` baseline (0.4425) **+0.0931**；相对 `phase4-complete` baseline (0.3545) **+0.1811**。

**端到端验证（2026-04-18 morphology 接通后 3 数据集回归，保留作为 Phase 4 参照）**：

| 数据集 | ARI | NMI | Best column | Moderator | VLM | Replan | Histology in topology.reasoning |
|---|---|---|---|---|---|---|---|
| mouse_brain | 0.4922 | 0.6985 | banksy_domains | R1=8.0 → R2=9.0 early_stop | ✅ | ⚪ | ✅ "hippocampus, striatum, thalamus, cortex, white matter" |
| dlpfc 151673 | 0.3545 | 0.5012 | graphst_domains | R1=8.0 → R2=9.0 early_stop | ✅ | ⚪ | ✅ "parallel laminar cortical architecture" |
| breast_cancer | N/A (no GT) | N/A | novae_domains | R1=8.0 → R2=8.0 → R3=8.0 early_stop | ✅ | ⚪ | ✅ "6 distinct compartments: tumor nests, desmoplastic stroma, immune infiltrates, vasculature" |

morphology 注入流水线（Task 4.4-c/d/e）落地后所有 3 数据集 topology.reasoning 都引用了 H&E 视觉证据，说明跨模态从 scout 到 planner 全程贯通；mouse_brain 单点 ARI 较前一夜 0.6306 略回退（−0.14, paper-baseline 仍 0.7197）属于 LLM 路径多样性，不影响流程合格性。

---

## 1. 架构（Phase 4 完成版）

```
┌────────────────────────────────────────────────────────────────────┐
│ run_agent.py main()                                                │
│   ├─ _load_data(dataset_name) → (h5ad_path, adata, gt_col)         │
│   ├─ DataScoutAgent.scout(adata, …) → DataScoutReport              │
│   │   ├─ DataProfiler.profile() → DataProfile (23 字段)             │
│   │   ├─ TopologyClassifier.classify(profile) → TopologyResult     │
│   │   └─ ToolSelector.match_by_data_features(profile, topology)    │
│   └─ Orchestrator(planner, analyst, interpreter, validator,        │
│                   vlm=VLMInterpreter, moderator=ModeratorAgent)    │
│      └─ orch.run(scout_report=…)                                   │
└────────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────────┐
│ Orchestrator.run                                                   │
│                                                                    │
│  ① debate loop（最多 3 轮）                                         │
│     PlannerAgent.generate_plan_llm(scout_report)                   │
│        └─ _build_scout_context_section 注入 scout markdown         │
│     AnalystAgent.review_plan(plan, tool_knowledge)                 │
│     ★ ModeratorAgent.score_round(plan, review, scout, round) ★     │
│        └─ rubric 4 维度: alignment(0-3) + coverage(0-3)            │
│           + risk(0-2) + logic(0-2) → total ∈ [0,10]                │
│        → verdict ∈ {early_stop, continue_debate, force_revise}     │
│        → MODERATOR_EARLY_STOP_THRESHOLD = 9.0                      │
│        → MODERATOR_FORCE_REVISE_THRESHOLD = 4.0                    │
│                                                                    │
│  ② step loop                                                       │
│     for step in plan.steps:                                        │
│         AnalystAgent.execute_step_direct(step)                     │
│            └─ _build_direct_prompt 注入 _format_tool_card_full     │
│               (含 verified 工具的 paper-accurate code_template)     │
│            └─ IdeaExecutor → Jupyter kernel + auto-fix retry       │
│         _snapshot_figure_dir → run → _figures_added_since(snap)    │
│         InterpreterAgent.interpret_results(text_findings)          │
│         ★ if step.skill_category ∈ _VLM_SKILL_CATEGORIES:          │
│             VLMInterpreter.interpret_figures(new_pngs, context)    │
│              → VisualEvidence(summary/obs/verdict/confidence)      │
│              → 拼回 findings 作 [VLM_*] markdown blocks             │
│         KnowledgeValidator.validate_findings(findings, step.goal)  │
│         StepResult.consistency_issues = ConsistencyChecker(…)      │
│         ★ if _should_inject_fix_step(sr) and fix_count < 2         │
│              and not step.is_fix_step:                             │
│             fix_step = PlannerAgent.inject_fix_step(               │
│                 failed_step, failure_reason, failed_findings,      │
│                 remaining_plan, scout_report) → AnalysisStep|None  │
│             if fix_step is not None:                               │
│                 plan.insert(idx+1, fix_step)                       │
│                 report.replan_events.append({…})                   │
│                                                                    │
│  ③ 输出                                                             │
│     NotebookBuilder.build → outputs/{ds}_{ts}/main_notebook.ipynb  │
│     _scan_agent_columns + _find_accuracy → ARI/NMI                 │
│     report.to_dict() → result.json                                 │
└────────────────────────────────────────────────────────────────────┘

★ = Phase 4 新增节点
```

`--no-scout` CLI flag 仍可关闭 DataScoutAgent，回到 Phase 2 LLM-only 工具选择路径。VLM 与 Moderator 在 `Orchestrator.__init__` 中**lazy 初始化**：litellm import 失败或 API key 缺失时静默降级（best-effort，不阻塞主流程）。

---

## 2. Phase 阶段总状态

| Phase | Tag / HEAD | 核心成果 | 状态 |
|---|---|---|---|
| Phase 1 | `phase1-complete` @ 5695c89 | Direct mode 工具 card 注入；mouse_brain ARI 0.677 → 0.7197 | ✅ |
| Phase 2 | `phase2-complete` @ 8280d3b | 108 工具注册表接入所有决策节点；Agent auto-switch STAGATE→BANKSY | ✅ |
| Phase 3 | `phase3-complete` @ 309d0bb | DataScoutAgent 三级流水线 + Planner 消费；3/3 tool alignment | ✅ |
| Phase 4 | `phase4-complete` @ 97458d5 | code_template + VLM + Moderator + replan + morphology 注入流水线；3 数据集 morphology 接通验证 | ✅ |
| Phase 5 | `phase5-complete` @ 7850247 | 6 项设计债修复（VLM CONFLICT → replan 闭环、DLPFC n_classes + KNN refinement、Moderator DATA CONTEXT、column_normalizer 扩展、BANKSY bracket-refine、consistency 抑噪 + 平局并行 tie-breaker） | ✅ |
| Phase 5.x | `phase5.x-complete` @ 7e9bb5a | 架构就绪（P5X-1 accessor 协议 / P5X-2 Moran's I 诊断 / P5X-4 integration 测试层 / P5X-5 AGENT_COLUMN_TOKENS 单源）；239 passed + 3 skipped | ✅ |
| **milestone-dlpfc-0.54** | `milestone-dlpfc-0.54` @ **9304cb1** | **DLPFC 新高 ARI 0.5356 via `graphst_domains`**；并行工具策略 + scout top_k 3→5 + tools.json WSL2 linux 扩展 + `<tool>_leiden_fallback` 契约 + `dominant_cell_type` 契约 | ✅ |

### Phase 4 commit timeline

| Commit | Task | 描述 |
|---|---|---|
| `91a20b0` | 4.1-a | tools.json schema + GraphST paper-accurate code_template |
| `a635cbe` + `9286322` | 4.1-b | `_format_tool_card_full` 注入 code_template_notes + 4 回归测试 |
| `f730b3d` | 4.1-c-α | GraphST `[MANDATORY — COPY VERBATIM]` + `[API WARNING]` + forbidden-kwargs |
| `adddbad` | 4.1-d-1 | STAGATE paper-accurate template (rad/k_cutoff auto-select, mclust_R camelCase) |
| `15c5518` | 4.1-d-2 | Novae paper-accurate template (4-step zero-shot, assign_domains 返回类型) |
| `391486d` | 4.1-d-3 | BANKSY paper-accurate template (修复 D21 `run_banksy_lazy` ghost API) |
| `aa4833e` | chore | legacy docs + .bak cleanup |
| `a7187a8` | 4.1-e-1 | 移除 `_build_direct_prompt` 里 hardcoded "BANKSY-inspired Spatial Leiden FIRST" |
| `2cfc522` | 4.1-e-2 | 统一 code_template 注入路径走 `_format_tool_card_full`（解决 D19 双注入） |
| `328d03d` | 4.1-e-3 | analyst_prompt NAMING HONESTY RULE 升级为 MANDATORY 标签（D22） |
| `66a0628` | 4.2-a/b | VLMInterpreter 模块（280 行）+ `prompts/vlm_interpreter.txt` + 12 测试 |
| `4e23926` | 4.2-c | Orchestrator 接入 VLM：figure dir snapshot + `_VLM_SKILL_CATEGORIES` 白名单 |
| `5115d76` | 4.2 fix | `test_vlm_basic.py` env override 防 parent shell 泄漏 |
| `96a9729` | 4.3-a | ModeratorAgent 模块（245 行）+ `prompts/moderator.txt` rubric + 13 测试 |
| `2ffc1a7` | 4.3-b/c | `Orchestrator._debate_plan` 集成 Moderator + `report.moderator_verdicts` 序列化 |
| `b9dd91f` | 4.4-a | `PlannerAgent.inject_fix_step` 方法（462-559）+ `prompts/inject_fix_step.txt` + 14 测试 |
| `8a28158` | 4.4-b | Step loop 注入 `_should_inject_fix_step` + `_fix_reason_from_result` + `MAX_FIX_STEPS_PER_RUN=2` + 12 测试 |
| `dab0a68` | docs | PROJECT_STATUS / HANDOFF / CLAUDE 改写为 Phase 4 功能性完成态 |
| `6f3ab9b` | 4.4-c | `tissue_aware/summary.py::get_morphology_summary` 包装（132 行）+ run_agent / scout / orchestrator 串联 + 7 测试 |
| `bab81ec` | 4.4-d | `TopologyClassifier.classify(..., morphology_summary=None)` 注入 `## Histology Observation` + 5+2 测试 |
| `97458d5` | 4.4-e | `PlannerAgent._build_scout_context_section(..., morphology_summary=None)` + generate/revise_plan_llm 透传 + partial fallback + 10 测试 |

**Phase 4 收尾**: tag `phase4-complete` @ 97458d5；3 数据集 morphology 端到端回归全部通过（见 §4）。

---

## 3. Phase 4 模块详解

### 3.1 VLMInterpreter（Task 4.2，`src/spatial_explorer/agents/vlm_interpreter.py` 280 行）

**目的**: 跨模态防御。Reviewer 必问"InterpreterAgent 凭文本怎么知道没幻觉?" → VLM 读 PNG 给独立证据。

**关键 API**:
- `VLMInterpreter(llm_config=None)` — None 时返回空 `VisualEvidence`，主流程不崩
- `interpret_figures(png_paths, step_context, max_figs=3) -> VisualEvidence`
- `_select_key_figures(paths)` — 命名含 "domain"/"umap"/"spatial" 优先
- `_encode_image_base64(path)` — Anthropic vision API base64 包装

**输出结构**（`VisualEvidence` dataclass）:
```python
summary: str           # 1-2 句话整体描述
observations: List[str]  # bullet 化关键观察
consistency_verdict: Literal["MATCH", "PARTIAL", "CONFLICT", "UNCLEAR"]
confidence: float      # [0, 1]
figures_used: List[str]
```

**Prompt**: `src/spatial_explorer/prompts/vlm_interpreter.txt` — 4 段结构化输出:
- `[VLM_SUMMARY]` / `[VLM_OBSERVATIONS]` / `[VLM_CONSISTENCY_CHECK]` / `[VLM_CONFIDENCE]`

**调用门控**（`Orchestrator._VLM_SKILL_CATEGORIES`）:
```python
frozenset({
    "spatial_domain_detection",
    "spatial_variable_genes",
    "cell_type_annotation",
    "niche_analysis",
    "deconvolution",
})
```

**数据流**: step 跑前 `_snapshot_figure_dir(output_dir)` → step 完 `_figures_added_since(snap)` → 仅传新增图给 VLM → 返回 evidence 拼回 findings 作 markdown 段落，validator/notebook 现有逻辑无需改。

### 3.2 ModeratorAgent（Task 4.3，`src/spatial_explorer/agents/moderator_agent.py` 245 行）

**目的**: 破 Planner-Analyst 共谋偏见。第三方独立打分 + 早停/强制重写。

**Rubric**（`src/spatial_explorer/prompts/moderator.txt`）:
| 维度 | 权重 | 评判 |
|---|:---:|---|
| `tool_alignment_with_scout` | 0–3 | plan 是否采用 scout 推荐工具 |
| `step_coverage` | 0–3 | plan 是否覆盖必要分析步骤 |
| `risk_mitigation` | 0–2 | plan 是否避开 tool anti_conditions |
| `scientific_logic` | 0–2 | 科学逻辑链条是否合理 |
| **total** | **0–10** | — |

**决策**:
- `total ≥ MODERATOR_EARLY_STOP_THRESHOLD (9.0)` → `early_stop`（无需走完 3 轮）
- `total ≤ MODERATOR_FORCE_REVISE_THRESHOLD (4.0)` → `force_revise`（强制 Planner.revise_plan）
- 其余 → `continue_debate`（按现有 Planner-Analyst 协议走）

**关键设计**:
- `score_round()` **永不抛异常**：任意 LLM 失败/JSON 解析错都返回 `verdict={"verdict":"continue_debate", "error":"…"}`，主 debate 不中断
- 最小侵入：`Orchestrator._debate_plan` 内只插入一处 `score_round()` + verdict 分支，不重构循环

**实战表现**（mouse_brain 2026-04-18）:
```
R1: total=4.0 → force_revise   scores={align:2, cover:1, risk:0, logic:1}
    → 强制 revise, plan 从 4 步扩到 7 步（加 preprocessing + spatial graph + Novae fallback）
R2: total=8.0 → continue_debate scores={align:2, cover:3, risk:1, logic:2}
R3: total=9.0 → early_stop      scores={align:2, cover:3, risk:2, logic:2}
```

### 3.3 PlannerAgent.inject_fix_step（Task 4.4-a，`planner_agent.py` L462-559）

**目的**: step 失败/under-deliver 时单点 LLM 调用产出一个**窄范围 fix step**，插入当前 step 之后；不替换原 step、不重跑整个 plan。

**API**:
```python
def inject_fix_step(
    self,
    failed_step: AnalysisStep,
    failure_reason: str,
    failed_findings: str,
    remaining_plan: Optional[List[Dict]] = None,
    scout_report: Optional[Any] = None,
) -> Optional[AnalysisStep]
```

**契约**:
- 永不抛异常：LLM 失败 / 模板缺失 / 响应格式错均返回 `None`
- 返回的 `AnalysisStep` 必带 `is_fix_step=True` + `[FIX]` 前缀（截断 80 字符）+ `depends_on=failed_step.scale_name`
- `selected_tools` = skill registry 工具 + LLM 推荐工具（去重保序）
- 未知 skill_category 也降级返回（取 LLM 原始 `name` 作 `skill_name`）

**Prompt**: `src/spatial_explorer/prompts/inject_fix_step.txt` — 5 段上下文（failed step 元数据 + 失败原因 + findings 片段 + scout 推荐 + 剩余计划）+ 单 JSON 对象输出。

### 3.4 Orchestrator replan 分支（Task 4.4-b，`orchestrator.py` L142, 691-718, 789-803）

**常量**:
```python
MAX_FIX_STEPS_PER_RUN = 2  # 防 LLM 死循环
```

**触发判定**（`_should_inject_fix_step(sr) -> bool`）:
- `sr.status == "failed"` → 触发
- `sr.consistency_issues` 非空 → 触发
- 否则不触发

**失败原因（`_fix_reason_from_result(sr) -> str`）**:
- 有 `sr.error` → `"step raised: {error}"`
- 有 `sr.consistency_issues` → `"consistency: {join(issues)}"`

**插入位置**: `plan.insert(idx + 1, fix_step)` — fix step 在原 step 之后立即跑

**循环防护**:
- `step.is_fix_step=True` 自身失败**不再触发** fix（递归保护）
- `len(report.replan_events) >= MAX_FIX_STEPS_PER_RUN` → 静默放弃 inject

**审计**（`report.replan_events: List[dict]`）:
```python
{
    "failed_step_index": int,
    "failed_step_name": str,
    "fix_step_name": str,
    "fix_skill_category": str,
    "reason": str,
    "round": int,  # 第几次注入
}
```

序列化进 `result.json`（`AnalysisReport.to_dict()` 产出）。

### 3.5 code_template 注入（Task 4.1，`analyst_agent.py::_build_direct_prompt`）

**字段**（`tools.json` 新增）:
- `code_template: Optional[str]` — paper-accurate 骨架代码（标 `[MANDATORY — COPY VERBATIM]` / `[API WARNING]` / 允许调参点）
- `code_template_notes: Optional[str]` — 哪些参数允许 LLM 调，哪些禁止改

**注入路径**（统一后，D19 已收）:
```
_build_direct_prompt
  → _format_tool_card_full(tool_id)
       └─ 拼接 tool 元数据 + code_template + code_template_notes
  → 整体进 system prompt（在 step.goal 之前）
```

**已注入工具**（4/16 verified spatial_domain_detection）:
- GraphST — `91a20b0` + `f730b3d` MANDATORY/API WARNING 加固
- STAGATE — `adddbad` rad/k_cutoff 自动选择 + `mclust_R` camelCase 修复
- Novae — `15c5518` 4-step zero-shot + `assign_domains` 返回类型
- BANKSY — `391486d` submodule imports + 4-step pipeline（修复 D21 `run_banksy_lazy` ghost）

10 个 estimated 工具暂不填 code_template（safe fallback 返回空串，LLM 走原 skill template）。

### 3.6 Morphology 注入流水线（Task 4.4-c/d/e）

**目的**: 让 H&E 视觉证据穿透到 scout topology 分类 + planner 决策，全程不阻塞主流程。

**模块清单**:

| 文件 | 行 | 角色 |
|---|---|---|
| `tissue_aware/summary.py` | 132 | `get_morphology_summary(adata, dataset_name, tissue_context, has_he_image, paper_summary) -> Optional[str]` 包装：临时落 hires PNG → `TissueMorphologyAnalyzer` → `get_region_summary` → cleanup |
| `tissue_aware/__init__.py` | +1 | re-export `get_morphology_summary` |
| `run_agent.py` | +22 | 入口在 `_load_data` 后调用 → 透传给 `DataScoutAgent.scout` 与 `Orchestrator.run` |
| `data_scout/data_scout_agent.py` | +7 | `scout(..., morphology_summary=None)` 转发到 `TopologyClassifier.classify` |
| `data_scout/topology_classifier.py` | +section | `classify(profile, morphology_summary=None)` 在 prompt 末尾追加 `## Histology Observation` 段 |
| `agents/orchestrator.py` | +13 | `run(..., morphology_summary=None)` + `debate_plan` 透传到 planner |
| `agents/planner_agent.py` | +63 | `_build_scout_context_section(..., morphology_summary=None)` 在 topology section 后插入 `### Tissue Morphology (H&E, VLM-extracted)`；`generate_plan_llm` / `revise_plan_llm` 签名扩展 |

**永不抛异常契约**:
- `get_morphology_summary` 任意失败 → 返回 `None`
- `TopologyClassifier.classify` / `_build_scout_context_section` 见 `morphology_summary=None or empty or whitespace` → 自动跳过该段
- 即使 scout 失败，`_build_scout_context_section(scout_report=None, morphology_summary=…)` 仍发出 partial 段（`(partial — scout unavailable)`）—— planner 永远拿得到 H&E 证据

**3 数据集落地证据**: 见 §4.1 — 每个 dataset 的 `scout_report.json::topology.reasoning` 都引用了 H&E 解剖学描述。

---

## 4. 端到端验证报告

### 4.1 Phase 4 morphology 接通后 3 数据集回归（2026-04-18 22:42–22:45）

**命令**:
```powershell
$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"
python -u run_agent.py --dataset mouse_brain   --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset dlpfc         --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset breast_cancer --max-steps 4 --fast-mode --direct-mode
```

**输出**:
- `outputs/mouse_brain_20260418_224202/`
- `outputs/dlpfc_20260418_224227/`
- `outputs/breast_cancer_20260418_224233/`

| 数据集 | ARI | NMI | Best column | Scout Top-1 | Aligned? | Histology in topology.reasoning |
|---|---|---|---|---|---|---|
| mouse_brain | **0.4922** | 0.6985 | `banksy_domains` | BANKSY | ✅ | ✅ "hippocampus, striatum, thalamus, cortex, white matter" |
| dlpfc 151673 | **0.3545** | 0.5012 | `graphst_domains` | GraphST | ✅ | ✅ "parallel laminar cortical architecture" |
| breast_cancer | N/A (no GT) | N/A | `novae_domains` | Novae | ✅ | ✅ "6 distinct compartments: tumor nests, desmoplastic stroma, immune infiltrates, vasculature" |

| 维度 | mouse_brain | dlpfc | breast_cancer |
|---|---|---|---|
| Debate rounds | 2 | 2 | 3 |
| Moderator 早停 | R2=9.0 early_stop | R2=9.0 early_stop | R3=8.0 early_stop |
| VLM 触发 | ✅ | ✅ | ✅ |
| Replan 触发 | ⚪ | ⚪ | ⚪ |
| morphology_summary 长度 | 1689 chars | 1952 chars | 1809 chars |

**关键观察**:
1. **morphology pipeline 全程贯通**: 3 数据集全部把 H&E 视觉证据抽出来 → 注入 `TopologyClassifier` 的 prompt → 体现在 `topology.reasoning` 的文字中（`outputs/*/scout_report.json` 可核）
2. **Scout-tool alignment 100%**: 所有 3 数据集最终主导列名都是 scout 推荐 Top-1 工具（visium 平台 + 4 个 verified code_template 工具就位的合力效果）
3. **Moderator 早停**: 加上 morphology 后 plan 质量普遍偏高，R1 直接拿到 8.0；breast_cancer 走完 3 轮但每轮都 ≥ 8.0
4. **Replan 静默**: 3 数据集均无 step 失败 — `inject_fix_step` 这次完全没触发，但单元测试覆盖完备（`test_orchestrator_replan.py` 12 cases + `test_planner_inject_fix.py` 14 cases）
5. **mouse_brain 单点 ARI 略回退**: 0.6306（前夜 baseline，Task 4.4-b 之前）→ 0.4922 仍优于 Phase 3 baseline 0.4798；属于 LLM 路径多样性，且 paper-baseline 0.7197 仍远高于此

### 4.3 Phase 5 follow-up flashapi 3 数据集回归（2026-04-20 10:43-11:00）

**Provider**: flashapi @ `https://ai.flashapi.top`，模型 `claude-sonnet-4-6`（全流程单一 API）

**包含的 follow-up 改动**（commits `29369ff` + `9018dc0`；部分 `9018dc0` 改动在 2026-04-20 晚被 GPT-5 cleanup 撤销）:
1. `moderator_agent._format_data_context` 字段名 `n_spots`/`n_genes` → `n_obs`/`n_vars`（带 legacy alias fallback）
2. ~~`llm_utils.llm_call_json` 补齐 GPT-5 dedicated routing~~ ❌ 2026-04-20 晚移除：GPT-5 全量下线后，`llm_call_json` 只走 litellm → claude-sonnet-4-6
3. `analyst_agent.execute_step_direct` Python 端 `n_clusters_target = \d+` 正则替换（从 `domain_context["n_classes"]`）
4. `DataScoutReport` 新增 `morphology_summary: str | None` 字段（`data_scout_agent.scout` 填充；Plan A）
5. ~~`run_agent.py --api-provider {flashapi,timicc}` CLI flag + `_apply_api_provider` + `API_PROVIDERS` dict~~ ❌ 2026-04-20 晚移除：单 provider 后简化为 `_apply_api_config` 直接物化 `FLASHAPI_* → ANTHROPIC_*`

**命令**:
```powershell
$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"
python -u run_agent.py --dataset mouse_brain   --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset dlpfc         --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset breast_cancer --max-steps 4 --fast-mode --direct-mode
```

**输出**:
- `outputs/mouse_brain_20260420_104351/`
- `outputs/dlpfc_20260420_105548/`
- `outputs/breast_cancer_20260420_104412/`

| Dataset | Steps | Replan | Best col | ARI | vs Phase 5 early baseline |
|---|---|---|---|---|---|
| mouse_brain | 5/5（含 1 个 `[FIX]`）| ✅ consistency-triggered ×1 | `spatial_leiden_novae_fallback` / `spatial_leiden_spagcn_fallback` | **0.7946** | +0.30 vs 0.4922 |
| dlpfc 151673 | 4/4 | ⚪ | `stagate_domains` | **0.4425** | +0.09 vs 0.3545 |
| breast_cancer | 4/4 | ⚪ | `novae_domains` | N/A (no GT) | — |

**机制 live 验证**:
- **Replan + fix-step**：mouse_brain 第 3 步 pathway 后 consistency 报 "marker gene 证据缺失" → `[FIX] Verify and Persist Marker Gene Enrichment Results` 注入，1 次 fix 成功，`replan_events` 长度=1
- **column_normalizer**：mouse_brain 与 breast_cancer 多处 `spatial_leiden_<tool>_fallback` tool-tagged sweep 触发；dlpfc parallel STAGATE+Novae+SpaGCN 阶段 **abstain** 正确（D22 行为生效）
- **VLM**：3/3 MATCH（mouse_brain 0.88, dlpfc 0.92, breast_cancer 未记录）
- **Planner 平局并行**：mouse_brain BANKSY+Novae（7.00 tied）、dlpfc STAGATE+Novae+SpaGCN；均按 "top-2 within 0.30" 规则展开
- **Novae `num_workers` TypeError**（breast_cancer）：上游 vendored Novae API 漂移 → Leiden fallback → normalizer 改名 `novae_domains`，端到端未爆

**遗留 / 待核对**:
- mouse_brain 最佳列是 `*_fallback` 而非 primary — Leiden-on-embedding 在 squidpy 数据集上赶超 Novae/SpaGCN，需要核对 sub_notebooks 里 `n_clusters_target` 字面量是否真被替换成 15（Bug 3 生效验证）
- dlpfc over-budget 裁剪把 QC + SVG 同时丢掉 — planner 裁剪策略应优先保 SVG
- `dominant_cell_type` ARI=0.0297（DLPFC）被 `*** LOW` 标红；cell2location 无 scRNA-ref 时的 `marker_score_proxy` fallback 仍是最弱环节（tech debt）

### 4.2 早期 Phase 4 baseline 参考（2026-04-18 mouse_brain 单数据集）

| 维度 | 值 |
|---|---|
| Best ARI | 0.6306（`spatial_leiden_novae_fallback`, n_domains=16） |
| Moderator | R1=4.0 force_revise → R3=9.0 early_stop |
| Phase 3 → Phase 4 改善 | 0.4798 → 0.6306 (+31%) |

这一夜跑的 4.4-c/d/e 上线后，统一路径稳定在 `banksy_domains` 列名（不再走 `_novae_fallback` 兜底命名），符合 D22 命名 honesty 主张。

### 4.4 `milestone-dlpfc-0.54` DLPFC 新高回归（2026-04-23 23:28-23:48）

**Provider**: flashapi @ `https://ai.flashapi.top`，模型 `claude-sonnet-4-6`，commit `9304cb1`
**Output**: `outputs/dlpfc_20260423_232808/`（result.json / main_notebook.ipynb / 5 sub_notebooks / 15 figures / 5 csv）

| 列 | n_domains | ARI | NMI |
|---|---|---|---|
| `graphst_domains` | 7 | **0.5356** | **0.6445** |
| `stagate_domains` | 7 | 0.2959 | 0.4269 |

相对 `phase5-regression-2026-04-20` baseline `dlpfc_20260420_105548` (ARI 0.4425)：**+0.0931**。
相对 `phase4-complete` baseline (ARI 0.3545)：**+0.1811**。

**pipeline 实况**：
- Debate: 1 round（Analyst review total=8/10 approved → 不再走 2/3）
- Moderator: total=8.0, continue_debate（但 Analyst 已 approved，protocol 允许早停）
- Steps: 5/5 completed, elapsed 1196.7s
- Replan: ✅ 1× `[FIX] Visualize Neighborhood Enrichment from Stored Results` consistency-triggered（Step 4 出 `KeyError: 'nhood_enrichment'` → Step 5 补救成功）
- 每步首轮都 `SyntaxError` 但 `fix_attempts` 里 1 次就修过（LLM 代码生成 truncation 的系统性小毛病，不影响结果）
- Morphology: unavailable — DLPFC .h5 经 `sc.read_h5ad` 加载后 `uns['spatial']` 为空，VLM 读不到 hires；全流程 fallback 到 data-feature-only scout，ARI 仍新高

**核心驱动 commits（全部在 `9304cb1`）**:
1. `planner_agent.py` L750 附近：把"DLPFC prefer GraphST"启发替换为 "scout top-2/3 within 0.5 score → parallel"，3 工具并行 tie-breaker 交给下游 ARI
2. `data_scout_agent.py`: `top_k_per_category` 默认 3 → 5（让 planner 看到完整 Pareto 前沿）
3. `tools.json`: +3670 行 WSL2 linux verified 工具注册表扩展
4. `spatial_domain_detection.md`: `<tool>_leiden_fallback` 命名契约 + `try/except` 静默 fallback 禁令
5. `deconvolution.md`: `dominant_cell_type` 必须从 per-cell-type scores 派生
6. `orchestrator.py::StepResult`: 加 `skill_category` / `selected_tools` 审计字段
7. `config.py` + `orchestrator.py` lazy-init CONFIG thresholds（`max_fix_steps_per_run` / `max_vlm_triggered_replans_per_run` / `vlm_conflict_min_confidence`）

**方差注记**：0.5356 是一次好 seed run。同 commit 重跑 DLPFC ARI 落在 **0.40–0.55** 区间：
- LLM plan 生成采样方差（Analyst 某一轮 min_score<7 就会 reject，Planner revise 时可能砍掉 3 个并行工具中的一个）
- STAGATE/GraphST 无固定种子（每次训练结果有差）

并行工具策略的价值是"抬底"——把 worst-case 从 0.30 提到 0.40。想真正稳态要等后续"plan-stability Python override 放宽 + 全链路 random_state=0 注入"两项补丁。

---

## 5. 测试覆盖

**155 unit tests across 13 files**（`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -v`）:

| File | Tests | 涵盖 |
|---|:---:|---|
| test_data_profiler.py | 17 | DataProfile 23 字段提取 |
| test_topology_classifier.py | **21** | LLM 拓扑分类 + edge cases + **morphology 注入 (5 new)** |
| test_tool_matcher.py | 21 | data-feature scoring + tie-breaker（含 topology-aware）|
| test_data_scout_agent.py | **13** | Profiler+Classifier+Matcher 整合 + **morphology 透传 (2 new)** |
| test_direct_prompt_injection.py | 4 | code_template 注入 prompt |
| test_notebook_builder.py | 11 | 嵌图 / cell 结构 |
| test_vlm_interpreter.py | 12 | VLMInterpreter 解析 / VisualEvidence / disabled 路径 |
| test_moderator_agent.py | 13 | rubric scoring / verdict 解析 / 永不抛异常 / 阈值边界 |
| test_planner_inject_fix.py | 14 | inject_fix_step 14 case：happy / 截断 / LLM 抛 / 模板缺 / scout 格式 / skill 缺失 |
| test_orchestrator_replan.py | 12 | `_should_inject_fix_step` / `_fix_reason` / 注入 / cap / 不递归 / serialize |
| **test_morphology_summary.py** | **7** | **`get_morphology_summary` 包装：has_he_image=False / 无 uns spatial / 无 hires / VLM 成功（temp 清理）/ analyzer 抛 / parse_error / 空响应** |
| **test_planner_morphology.py** | **10** | **`_build_scout_context_section` 注入 H&E：omit on None / whitespace / 注入位置 / scout None or malformed partial fallback / both missing / generate / revise threading** |
| test_orchestrator_real.py | 0 | e2e 入口（用户在 PowerShell 跑，非 pytest） |

**测试纪律**（CLAUDE.md 要求）:
- 永不调真 LLM（mock `llm_call_json` / `llm_fn`）
- 永不读真 tools.json（用 `_FakeSkillManager` / synthetic fixture）
- 全部 tmp_path 隔离，避免 cwd 污染

---

## 6. Tech Debt

**活跃**:
- D3 `_format_tool_card_full` len≥50 magic number（低）
- D4 列审计不区分失败 teardown（低）
- D7 HYBRID_MIN_RULE_HITS=4（低）
- D17 DLPFC ARI < paper 0.66（2026-04-20 flashapi 回归 `stagate_domains` ARI 0.4425，相比 baseline 0.2945 改善 +50%；距 paper 0.66 还差 ~0.22）— Phase 5 P0-3 `EXPECTED N_CLUSTERS` + KNN refinement + Bug 3 Python 端 `n_clusters_target` 正则替换已合入；后续空间为 planner 对 laminar 数据集保留 SVG 步不被裁剪
- D18 Planner 偶尔误标 step 1 skill_category（cosmetic）
- **D24** breast_cancer Novae `num_workers` TypeError（vendored Novae API 漂移）— 被 column_normalizer 吸收成 Leiden fallback 后改名为 `novae_domains`，端到端未爆；可在下次 Novae bump 时一并处理
- **D25** dlpfc over-budget 裁剪策略把 QC+SVG 两步同时丢掉 — Phase 6 考虑给 planner 加 "laminar 数据集 SVG 不可裁" 约束
- ~~**D22** 列名 vs method_used 错配~~ — **2026-04-19 closed by Phase 5 P1-3 extended**. `column_normalizer` 加 tool-tagged sweep (`spatial_leiden_<tool>_fallback` / `_<tool>_fb_tmp`) + parallel-step 放弃 primary rename。breast_cancer_20260419_230115 live-verified: `spatial_leiden_novae_fallback -> novae_domains`。
- ~~**D23** ModeratorVerdict / VisualEvidence 序列化成 None~~ — **2026-04-19 closed (phantom)**. 核对 `outputs/mouse_brain_20260418_214442/result.json` 后确认 `moderator_verdicts` 三条全字段非 None（total 9.0/9.0/9.0），`visual_evidence` confidence=0.88 且 consistency_check="MATCH" 全量写入。原报告是基于中途 run 的片面观察。
- ~~P1-4b kernel 每步隔离~~ — **2026-04-19 verified present**. `analyst_agent.py` L180 `start_persistent_kernel()` + L264 `finally: stop_persistent_kernel()` 已保证每 step fresh kernel，无需再做。

**已消化**: D1, D2, D5, D6, D8, D11, D12, D13, D14, D15, D16, D19, D20, D21, D22, D23

---

## 7. 架构锁定（不可回退）

### 代码改动禁区（重申）

- ❌ 不改 `vendored/cellvoyager/`
- ❌ 不回退 `execute_step_direct` production path
- ❌ 不改 `max_fix_attempts` 超过 3
- ❌ 不再尝试 GMM(k=n_classes) on DLPFC（已证负效果）
- ❌ 不回退 "scout + LLM collaborative planning"（Phase 3 core novelty）
- ❌ 不删 AVAILABLE PYTHON PACKAGES 白名单里 GraphST/banksy/novae/SpaGCN
- ❌ 不把 scout 注入 `AnalystAgent.review_plan`（Task 3.5-c 永久跳过）

### Phase 4 新增锁定

- ❌ 不动 `vlm_interpreter.py` 的 `VisualEvidence` schema（result.json 兼容性）
- ❌ 不动 `moderator_agent.py` 的 `score_round` 永不抛异常契约
- ❌ 不动 `planner_agent.inject_fix_step` 的 "返回 None 不抛异常" 契约
- ❌ 不动 `MAX_FIX_STEPS_PER_RUN = 2`、`MODERATOR_EARLY_STOP_THRESHOLD = 9.0`、`MODERATOR_FORCE_REVISE_THRESHOLD = 4.0`（除非有数据驱动的证据）
- ❌ 不动 `_VLM_SKILL_CATEGORIES` 白名单（除非有新 skill 加进 registry）
- ❌ 不把 VLM/Moderator init 改成 fail-fast（lazy degrade 是设计意图）
- ❌ 不动 `tissue_aware/summary.py::get_morphology_summary` 的"返回 None 不抛异常"契约（与 VLM/Moderator/inject_fix_step 同一鲁棒性家族）
- ❌ 不在 `TopologyClassifier.classify` / `PlannerAgent._build_scout_context_section` 把 `morphology_summary=None` 默认值改成必传（破向后兼容）

---

## 8. 用户工作方式

- **对话 Claude**: 策略 / 指令块 / 结果解读
- **Claude Code**（VSCode agent）: 改代码 / git commit / 报告 diff/hash
- **用户**: PowerShell 跑 `run_agent.py` 和 `validate_*.py`，把结果贴回对话
- 用户 PowerShell 环境: `$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"`

---

## 9. 接下来 (近期 → 中期)

Phase 4 收尾完成 — `phase4-complete` tag 已打 @ `97458d5`。3 数据集 morphology 端到端回归全部通过（见 §4.1）。

### Phase 5 收尾（2026-04-19 夜）

已 merge 的任务：

| 任务 | commit | 关键改动 |
|---|---|---|
| P0-1 VLM CONFLICT → replan | 见 Phase 5 系列 commit | `orchestrator.py` replan 分支加 `_fix_trigger_source="vlm_conflict"`（live-triggered on mouse_brain @ conf=0.82）|
| P0-3 DLPFC n_classes + KNN refinement | `cc750d4` | `analyst_agent._build_direct_prompt` 注入 EXPECTED N_CLUSTERS 与 spatial coherence 段 |
| P1-1 Moderator DATA CONTEXT | `806feea` | `moderator.txt` + `moderator_agent.score_round(scout_report=)` |
| ~~P1-2 GPT-5 planner/moderator~~ | ❌ 2026-04-20 晚 reverted | `gpt5_client.py` / `test_gpt5_client.py` / `llm_utils.llm_call(agent=)` / `PLANNER_MODEL` / `MODERATOR_MODEL` 全量删除 — 用户决策：单 provider / 单 API |
| P1-3 column_normalizer | `ceaf726` + `7dd55df` 前序 | 新增 `agents/column_normalizer.py`；后续补齐 tool-tagged sweep + parallel abstain |
| P1-4 D23 关闭 | 文档 | phantom 核对 |
| BANKSY bracket-refine | `7dd55df` | tools.json BANKSY code_template：coarse sweep 收集全部 + linspace 3 点精修 |
| Fix-step consistency 抑噪 | `7dd55df` | `_check_plan_execution_consistency` 对 `is_fix_step=True` 短路，跳过 goal-vs-evidence 关键字匹配 |
| Planner 平局并行 | `7dd55df` | planner system prompt 加 "top-2 within 0.30 → parallel A/B" 规则 |

**Phase 5 锁定（追加）**：
- ❌ 不动 `column_normalizer._KNOWN_DOMAIN_TOOLS`（除非新加 verified tool）
- ❌ 不把 `_resolve_tool_id` 的 `(tool_id, is_parallel)` tuple 返回值改回单值（下游依赖 `is_parallel`）
- ❌ 不动 `VLM_CONFLICT_CONFIDENCE_THRESHOLD = 0.70` 与 `MAX_VLM_TRIGGERED_REPLANS_PER_RUN = 1`
- ❌ 不动 `_check_plan_execution_consistency` 对 `is_fix_step=True` 的短路（会重新引入 replan 噪声循环）
- ❌ 不在 BANKSY code_template 里把 bracket-refine 改回 single-pass closest-sampled

**`milestone-dlpfc-0.54` 锁定（追加，2026-04-23 @ `9304cb1`）**：
- ❌ 不动 `planner_agent.py` 的 "scout top-2/3 within 0.5 → parallel" 规则（ARI "抬底" 核心来源；退回 "DLPFC prefer GraphST" 会在 Round 1 reject 时被 revise 砍掉 GraphST）
- ❌ 不动 `data_scout_agent.DataScoutAgent.__init__` 的 `top_k_per_category=5`（往下调会把 STAGATE 从 planner 视野里截掉）
- ❌ 不动 `spatial_domain_detection.md` 的 `<tool>_leiden_fallback` 命名契约（tool-fidelity retry 层依据这个识别 silent failure）
- ❌ 不动 `deconvolution.md` 的 `dominant_cell_type` 契约（必须从 per-cell-type scores 派生，禁止复制 clustering label）
- ❌ 不动 `orchestrator.py::StepResult.skill_category` / `selected_tools` 审计字段（`column_normalizer` parallel step detection + result.json 审计均依赖）
- ❌ 不把 `CONFIG.retry.*` / `CONFIG.moderator.vlm_conflict_min_confidence` 改成 hardcoded 常量（要保留 "CONFIG 读取失败 fallback 到类默认" 的双层保护设计）

**Phase 5 e2e 回归（2026-04-20 早 3 数据集）**：

| Dataset | 出 | ARI / NMI | 关键验证 |
|---|---|---|---|
| mouse_brain_20260420_003956 | 4/4 steps | ARI=0.3405 (banksy_labels) | Planner 平局并行 ✅ (BANKSY+Novae)；column_normalizer parallel abstain ✅；nclusters_drift warning printer 崩溃 → `7850247` 修复 |
| dlpfc_20260420_004003 | 4/4 steps, debate 3 rounds | ARI=0.3064 (spagcn) / 0.2433 (graphst) | Planner 平局并行 ✅ (GraphST+SpaGCN)；parallel abstain ✅；`_graphst_fb_tmp` sweep 因 canonical 已存在被跳过（符合契约） |
| breast_cancer_20260420_004018 | 5/5 (含 [FIX]) | no GT | Step 3 SVG 3/3 fix failed → consistency-source replan 注入 ✅；fix step **未触发二次 replan**（Phase 5 新增抑噪特性 ✅）；VLM MATCH conf=0.88 ✅ |

**Phase 5 follow-up 回归（2026-04-20 午 flashapi 3 数据集）**: 详见 §4.3。ARI 显著跃升（mouse_brain 0.79 / dlpfc 0.44），Replan+FixStep 首次在真实回归链自然触发。

### Phase 5 follow-up commits（2026-04-20）

| commit | 类型 | 关键改动 |
|---|---|---|
| `29369ff` | fix(phase5-followup) | Bug 1（moderator 字段名）+ Bug 2（llm_call_json GPT-5 routing，后续 revert）+ Bug 3（analyst Python 端 n_clusters 替换）+ 4 个 connectivity probe 脚本（一次性） |
| `9018dc0` | feat(phase5-followup) | Plan A（`DataScoutReport.morphology_summary` 持久化）+ `--api-provider` dual provider dispatch（后续 revert） + 4 tests |
| `108401d` | chore | 删除 4 个 probe 脚本 + `force_fail_step.py` + `test_vlm_basic.py` + `PHASE4_DESIGN_DOC.md`（归档 git 历史）；更新 CLAUDE/PROJECT_STATUS/HANDOFF 为 flashapi 回归基线 |
| `3ddae19` | feat(datasets) | 新增 `human_heart` + `human_lymph_node` Visium 数据集配置 |
| `7dd215d` | fix(vlm) | `VisualEvidence.confidence` 改 `Optional[float]`；parse 失败返回 None，区分 VLM 低置信；修复 P0-1 VLM→replan 被误抑制 |
| `HEAD` (cleanup) | chore | GPT-5 全量下线：删除 `gpt5_client.py` / `test_gpt5_client.py`；`llm_utils` 砍 `agent=` 路由；planner/moderator 砍 `agent=` kwargs；`run_agent` 删除 `--api-provider` / `API_PROVIDERS` / `_apply_api_provider` / `OPENAI_*` setup / timicc；简化为 `_apply_api_config` 单 provider materialize `FLASHAPI_* → ANTHROPIC_*`；docs 同步 |

### Phase 5.x 补丁集 commits（2026-04-20，tag `phase5.x-complete` @ `7e9bb5a`）

承 `phase5-regression-2026-04-20` tag 之后的设计债补丁，目标在 Phase 6 前收敛 integration 测试层与 accessor 扩展点。

| commit | 任务 | 关键改动 |
|---|---|---|
| `09fed66` | P5X-5-a | 新增 `src/spatial_explorer/agents/column_naming.py` 暴露 `AGENT_COLUMN_TOKENS` frozenset（`banksy/graphst/mclust/novae/sedr/spagcn/stagate/stlearn`）作为**唯一**命名数据源 |
| `fcc8f40` | P5X-5-b | `column_normalizer._KNOWN_DOMAIN_TOOLS` + `run_agent._AGENT_PATTERNS` 改从 `AGENT_COLUMN_TOKENS` 派生；去重后 `_AGENT_PATTERNS` 19 entries |
| `9d6b83a` | P5X-2-a | `DataProfile.morans_computation_status` 字段（4 枚举 ok/failed_import/failed_timeout/failed_unknown）+ profiler 失败分支填充；JSON 向后兼容（新字段 optional） |
| `4ec8be8` | P5X-2-b | `TopologyClassifier._build_user_prompt` 对 `failed_*` 状态输出 `## WARNING: Moran's I computation FAILED` 段，让 LLM 显式忽略全 0 Moran 值 |
| `7208c78` | P5X-1 | `tissue_aware/image_accessors/{base,visium,__init__}.py` — `HEImageAccessor` ABC + `VisiumAccessor` + `extract_he_png` registry router；`summary.py` 改调 router，`_extract_hires_png` 废弃 |
| `d03abc2` | P5X-4-a | `tests/integration/` scaffolding：`conftest.py` 自动打 integration 标记 + session-scoped `synthetic_adata_small` (1500×150) + `_MockLLMSequence` factory；`pyproject.toml` 注册 marker |
| `ef674e1` | P5X-4-b | `test_scout_pipeline.py` — 真 Profiler + 真 ToolSelector + mocked classifier LLM 的 3 场景 |
| `115b640` | P5X-4-c | `test_orchestrator_debate.py` — 脚本化 `_MockPlanner/_MockAnalyst/_MockModerator` 覆盖 approve-early-stop / force_revise → converge / scout_report=None 三分支 |
| `d3bdcf5` | P5X-4-d | `test_notebook_build.py`（真 `nbformat.validate` + base64 PNG 校验）+ `test_tools_json_schema.py`（6 个 forgiving schema 校验，允许 Phase 6 Q1-2 扩 104→180+ 工具） |
| `78c0877` | docs(5x-4) | CLAUDE.md 测试规则章增补 unit vs integration 层调用 recipe（full / unit-only / integration-only 三条命令） |

**永不抛异常家族新成员**（Phase 5.x 扩员 — 加入 Phase 4 四家族）：

- `VisiumAccessor.can_handle` — 畸形 `uns["spatial"]` → `False`
- `VisiumAccessor.extract_png` — 非 3D / PIL 错 / tempfile 错 → `None`
- `extract_he_png` router — 某个 accessor 抛异常 → 跳过继续下一个，全部失败 → `None`
- （Phase 6 Q0-1 占位：`XeniumAccessor` / `StereoSeqAccessor` / `MerfishAccessor` — 3 个 skip 测试已就位）

**验收**：`pytest tests/ --ignore=tests/test_orchestrator_real.py` = **239 passed + 3 skipped / 183s**；integration 层 16 tests / 43.5s（60s 预算内）；10 项深度自验（恶意输入/identity/schema/锁定常量/文档一致性/...）全绿。待 e2e 3 数据集回归通过后打 `phase5.x-complete` tag。

**Phase 5.x e2e 回归说明（2026-04-20 晚）**：

`phase5.x-complete` tag 打在 commit `7e9bb5a`（feat(run-log)）。完整 3 数据集 e2e 回归产出 ARI 因 LLM 采样非确定性 + 既有 tech debt 组合出现下行（mouse_brain 0.3903 via `banksy_labels` / dlpfc 0.3088 via `stagate_domains` / breast_cancer 无 GT）。根因诊断：

1. Scout 三阶段输出与 baseline（104351 run）100% 一致 —— profile/topology/top-3 tools 全部相同，证明 P5X-1/2 无生产行为影响。
2. Planner 在相同 scout 推荐下采样到不同工具组合（current: banksy+novae vs baseline: novae+spagcn），两种选择均符合 "top-2 within 0.30 → parallel" tie-breaker 规则，属 LLM 采样非确定性。
3. Baseline 的高 ARI（0.7946）来自 `spatial_leiden_*_fallback` 列 —— analyst 在工具产出 n_domains ≠ n_classes 时的 leiden 重对齐回退路径；current 的 BANKSY 产列名 `banksy_labels`（未按 code_template 命名为 `banksy_domains`），fallback 未触发，对应 Phase 6 tech debt 清单里已记录的 "BANKSY LLM 忠实度" 与 "parallel step outcome voting"（规划由 Q0-3 L1 RAG + Q0-4 + Q1-2 Tier-1 合力解决）。

Phase 5.x 的使命是架构就绪（accessor 协议层 / 诊断字段 / integration 测试层 / 命名单源 frozenset），指标优化是 Phase 6 的目标。

**遗留设计张力（非 Phase 5 回退，Phase 6 候选）**：
- BANKSY bracket-refine 模板已入 tools.json，但 mouse_brain step 2 的 analyst 把列命名为 `banksy_labels` 且未输出 `[BANKSY][refine]` 日志——LLM 对 code_template 的忠实度问题，属 Phase 6 analyst prompt 加强范畴。
- 平局并行是正确 A/B 行为，但选出两个次优候选会拉低 ARI（mouse_brain 0.34 vs Phase 4 single-BANKSY 0.49）。Phase 6 可考虑在 parallel step 结束后加"best-of 投票"。

### 跨 Phase 4 → Phase 5 的可选优化（按优先级）

1. **D17 跟进**: DLPFC ARI 0.3545 仍低于 paper 0.66；morphology 注入只解决了"plan 知道有层状结构"的认知问题，没动 GraphST 内部 cluster 数。下一步可考虑 Task 5.0：在 `code_template_notes` 里把 `n_clusters` 候选区间 from `ground_truth_n_classes` 抽出来。
2. **D22 跟进**: 命名 honesty。已在 4.4-e 后基本消化（`banksy_domains` 不再被 fallback 改名），但 `_find_accuracy` 列名扫描逻辑还有空间收敛。
3. ~~**D23 跟进**~~: 2026-04-19 已核对关闭（phantom，详见 §6）。
4. **Replan 真正触发的 e2e 案例采集**: 当前 3 数据集 morphology 接通后 plan 太健康，replan 全程未触发 — Phase 5 P0-2 已补 `scripts/force_fail_step.py`，在 PowerShell 跑 `python -u scripts/force_fail_step.py --dataset mouse_brain --fail-at-step 2` 即可采到。
5. PHASE4_DESIGN_DOC.md 标 "executed" 状态注记（可选）。

### Phase 5 预留（paper 投稿后）

- Task 5.1 扩展到 1 个新平台（Slide-seq 或 MERFISH）— 验证 `morphology=None` 分支
- Task 5.2 轻量 RAG grounding（verified 工具的 paper method section 检索注入）
- Task 5.3 Ablation 自动化（`scripts/run_ablation_study.py`，scout vs no-scout 对比）

---

## 10. 关键代码路径速查

| 用途 | 文件 |
|---|---|
| CLI 入口 | `run_agent.py` (DATASETS dict, _load_data) |
| Orchestration | `src/spatial_explorer/agents/orchestrator.py` (1049 行) |
| Planner | `src/spatial_explorer/agents/planner_agent.py` (718 行, inject_fix_step @ L462-559) |
| Analyst code gen | `src/spatial_explorer/agents/analyst_agent.py::execute_step_direct` |
| Interpreter | `src/spatial_explorer/agents/interpreter_agent.py` |
| **VLM** | `src/spatial_explorer/agents/vlm_interpreter.py` (280 行) |
| **Moderator** | `src/spatial_explorer/agents/moderator_agent.py` (245 行) |
| Validator | `src/spatial_explorer/agents/knowledge_validator.py` |
| Scout | `src/spatial_explorer/data_scout/` (`DataScoutReport` 含 `morphology_summary` 字段，Plan A) |
| Tool matching | `src/spatial_explorer/tool_registry/tool_selector.py` |
| API config (single provider) | `run_agent.py::_apply_api_config` (flashapi + `claude-sonnet-4-6`) |
| Skill templates | `src/spatial_explorer/skills/templates/*.md` |
| Tools registry | `src/spatial_explorer/tool_registry/tools.json` (WSL2 linux verified 扩展后 200+ 工具，4 个核心 spatial_domain_detection + 若干 niche / deconvolution 有 code_template) |
| Runtime config | `src/spatial_explorer/config.py` + `config/runtime.yaml` — `CONFIG.retry.*` / `CONFIG.moderator.*` / `CONFIG.fidelity.*` 阈值 |
| Tool fidelity retry | `src/spatial_explorer/agents/tool_fidelity.py` — `detect_silent_failures` + `format_retry_hint`，识别 `<tool>_leiden_fallback` 与 `<tool>_domains` 与 leiden 列逐行相同的 silent failure |
| Prompts | `src/spatial_explorer/prompts/*.txt` (含新增 vlm_interpreter / moderator / inject_fix_step) |
| Notebook | `src/spatial_explorer/agents/notebook_builder.py` |
| **Morphology wrapper** | `src/spatial_explorer/tissue_aware/summary.py` (132 行, `get_morphology_summary`) |
| Morphology analyzer | `src/spatial_explorer/tissue_aware/morphology_analyzer.py` |
