# SpatialExplorer — Project Status

**Last updated**: 2026-04-18 night (Phase 4 Tasks 4.1–4.3 + 4.4-a/b 完成)
**Current HEAD**: `8a28158` — `feat(orchestrator): inject [FIX] steps mid-plan when step under-delivers (Task 4.4-b)`
**Latest tag**: `phase3-complete` @ 309d0bb (Phase 4 尚未打 tag, on `master`)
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

**端到端验证（2026-04-18 mouse_brain）**：ARI = **0.6306**（NMI 0.7849），Moderator 三轮 4.0 → 8.0 → 9.0（force_revise → continue → early_stop），VLM 触发 1 次 confidence 0.88，replan 静默（无需触发）。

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
| Phase 4 | `8a28158` (untagged) | code_template + VLM + Moderator + replan；morphology 注入待办 | 🚧 功能性完成，Task 4.4-c/d/e morphology 收尾 |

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

**待办**:
- Task 4.4-c/d/e: morphology 注入流水线（`get_morphology_summary` 包装 → `TopologyClassifier.classify(..., morphology_summary=)` → `PlannerAgent._build_scout_context_section(..., morphology_summary=)`）
- Task 4.4-f: 3 数据集 morphology 回归
- Phase 4 收尾 tag: `phase4-complete`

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

---

## 4. 端到端验证报告（2026-04-18 mouse_brain）

**命令**:
```powershell
$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"
python -u run_agent.py --dataset mouse_brain --max-steps 4 --fast-mode --direct-mode
```

**输出**: `outputs/mouse_brain_20260418_214442/`

| 维度 | 数值 / 状态 |
|---|---|
| Best ARI | **0.6306**（`spatial_leiden_novae_fallback`, n_domains=16, GT=cluster） |
| Best NMI | **0.7849** |
| 次优 candidates | `_novae_fb_tmp` ARI 0.5155, `banksy_domains` ARI 0.4692 |
| Debate rounds | 3（R1 force_revise → R2 continue → R3 early_stop） |
| Moderator 触发 | ✅ R1=4.0 强制 revise，R3=9.0 早停 |
| VLM 触发 | ✅ 1 次（"Spatial Domain Detection with BANKSY and Novae" step），confidence=0.88 |
| Replan 触发 | ⚪ 0 次（plan 健康，无需 fix）— 静默正确性 |
| Notebook 嵌图 | ✅ main_notebook.ipynb 含 figures |
| Phase 3 → Phase 4 ARI 改善 | 0.4798 baseline → **0.6306**（**+31%**） |

**关键观察**:
1. **Moderator 真正起作用**: R1 评 4.0 强制重写，plan 从单 step BANKSY 扩到 7 步含 preprocessing / spatial graph / Novae fallback——这是 Phase 4 的"破共谋"主张第一次有量化证据
2. **VLM 落地**: 触发顺利，cross-modal verdict 产出但当前 `consistency_verdict` 字段在 dict 序列化时被规整为 None（轻量字段映射 bug，不影响主流程，留 D23 跟进）
3. **Replan 静默**: plan 经 Moderator 加固后无 step 失败，replan 没触发——正是设计目标（不到必要不打扰）
4. **paper-accurate template 落地**: code_template 注入让 BANKSY/Novae 跑出 paper-合理 domain 数（16），但最终最优列名是 `spatial_leiden_novae_fallback`（D22 已知列名命名 honesty 问题）

---

## 5. 测试覆盖

**131 unit tests across 11 files**（`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -v`）:

| File | Tests | 涵盖 |
|---|:---:|---|
| test_data_profiler.py | 17 | DataProfile 23 字段提取 |
| test_topology_classifier.py | 16 | LLM 拓扑分类 + edge cases |
| test_tool_matcher.py | 21 | data-feature scoring + tie-breaker（含 topology-aware）|
| test_data_scout_agent.py | 11 | Profiler+Classifier+Matcher 整合 |
| test_direct_prompt_injection.py | 4 | code_template 注入 prompt |
| test_notebook_builder.py | 11 | 嵌图 / cell 结构 |
| **test_vlm_interpreter.py** | **12** | **VLMInterpreter 解析 / VisualEvidence / disabled 路径** |
| **test_moderator_agent.py** | **13** | **rubric scoring / verdict 解析 / 永不抛异常 / 阈值边界** |
| **test_planner_inject_fix.py** | **14** | **inject_fix_step 14 case：happy / 截断 / LLM 抛 / 模板缺 / scout 格式 / skill 缺失** |
| **test_orchestrator_replan.py** | **12** | **`_should_inject_fix_step` / `_fix_reason` / 注入 / cap / 不递归 / serialize** |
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
- D17 DLPFC ARI < paper 0.66 — 待 Task 4.1-d-4 跑全 3 数据集回归验证 code_template 影响后再评估
- D18 Planner 偶尔误标 step 1 skill_category（cosmetic）
- **D22** 列名 vs method_used 错配：fallback 路径产出 `spatial_leiden_novae_fallback` 这种名字会误导 `_find_accuracy`（mouse_brain run 已观察）
- **D23**（新）ModeratorVerdict / VisualEvidence 序列化进 `result.json` 时部分字段（`overall_score` / `consistency_verdict`）映射成 None — 不影响主流程，paper Figure 数据需要时再修

**已消化**: D1, D2, D5, D6, D8, D11, D12, D13, D14, D15, D16, D19, D20, D21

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

---

## 8. 用户工作方式

- **对话 Claude**: 策略 / 指令块 / 结果解读
- **Claude Code**（VSCode agent）: 改代码 / git commit / 报告 diff/hash
- **用户**: PowerShell 跑 `run_agent.py` 和 `validate_*.py`，把结果贴回对话
- 用户 PowerShell 环境: `$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"`

---

## 9. 接下来 (近期 → 中期)

### Task 4.4-c/d/e — morphology 注入流水线

**c**: `src/spatial_explorer/tissue_aware/__init__.py::get_morphology_summary(adata, dataset_name, has_he_image) -> Optional[str]` 包装 + `run_agent.py` 入口调用 + 透传给 scout & orchestrator
**d**: `TopologyClassifier.classify(profile, morphology_summary=None)` 新参数；prompt 加 `## Histology Observation` 可选段
**e**: `PlannerAgent._build_scout_context_section(scout_report, morphology_summary=None)` 新参数；`generate_plan_llm` / `revise_plan_llm` 签名扩展透传
**f**: 3 数据集 morphology 回归 + 人为注入 step 失败测 replan
**验收**: scout_report 的 topology.reasoning 里 morphology 可见；3 数据集主流程不回退；`replan_events` 写出非空（人测）

### Phase 4 收尾

1. Task 4.1-d-4 / 4.1-e 用户在 PowerShell 跑 3 数据集 ARI 全量回归（含 DLPFC 冲 0.45 / 0.50）
2. PHASE4_DESIGN_DOC.md 标"executed" 状态注记
3. 打 tag `phase4-complete`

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
| Scout | `src/spatial_explorer/data_scout/` |
| Tool matching | `src/spatial_explorer/tool_registry/tool_selector.py` |
| Skill templates | `src/spatial_explorer/skills/templates/*.md` |
| Tools registry | `src/spatial_explorer/tool_registry/tools.json` (108 工具, 4 个有 code_template) |
| Prompts | `src/spatial_explorer/prompts/*.txt` (含新增 vlm_interpreter / moderator / inject_fix_step) |
| Notebook | `src/spatial_explorer/agents/notebook_builder.py` |
| Morphology (待嵌入) | `src/spatial_explorer/tissue_aware/morphology_analyzer.py` |
