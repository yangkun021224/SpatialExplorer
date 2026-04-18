# SpatialExplorer — Phase 4 Detailed Design Document

> **用途**:Phase 4 执行阶段的完整设计蓝图 + Session handoff。当前对话失效或需要开新对话时,把本文档作为第一条消息交给新 Claude,即可完整恢复上下文。
>
> **生成时间**:2026-04-18
> **当前 HEAD**:`phase3-complete` tag
> **文档范围**:Phase 4 四个 Task 的详细设计、依赖关系、验收标准、指令块约定
> **预计 Phase 4 工期**:6 周(每 Task 1.5 周)

---

## 📑 目录

1. [新对话快速启动](#1-新对话快速启动)
2. [项目背景与当前状态](#2-项目背景与当前状态)
3. [Phase 4 总体目标与决策锁定](#3-phase-4-总体目标与决策锁定)
4. [Phase 4 路线图总览](#4-phase-4-路线图总览)
5. [Task 4.1 — D17 Skill Template + code_template 升级](#5-task-41--d17-skill-template--code_template-升级)
6. [Task 4.2 — VLM 读 PNG 回嵌 InterpreterAgent](#6-task-42--vlm-读-png-回嵌-interpreteragent)
7. [Task 4.3 — Moderator Agent + 置信度早停](#7-task-43--moderator-agent--置信度早停)
8. [Task 4.4 — 增量 replan + morphology 嵌入](#8-task-44--增量-replan--morphology-嵌入)
9. [总体依赖关系与时间线](#9-总体依赖关系与时间线)
10. [指令块编写通用约定](#10-指令块编写通用约定)
11. [Phase 5 预留(Paper 投稿后)](#11-phase-5-预留paper-投稿后)
12. [附录:关键架构锁定清单](#12-附录关键架构锁定清单)

---

## 1. 新对话快速启动

### 如果你是新 Claude 对话,请按以下步骤启动

**步骤 1**:确认身份
- 你是 **Conversation Claude**,负责战略规划 + 生成 markdown instruction block
- 你**不直接写代码**,不跑 bash,不跑 `run_agent.py` 或 `validate_*.py`
- 代码改动由 **Claude Code**(VSCode agent)执行,用户把你的 instruction block 复制给它
- 运行测试由**用户**在 PowerShell 里执行

**步骤 2**:读取本文档所有内容,特别是 Section 3(决策锁定)、Section 4(路线图)、Section 12(架构锁定)

**步骤 3**:询问用户当前进度
- 哪个 Task 完成了?(询问用户提供最新 `git log --oneline -10`)
- 当前卡在哪个子任务?
- 是否有验收失败需要迭代?

**步骤 4**:根据用户进度,决定下一步
- 如果上一个子任务刚完成且用户贴了验收结果,生成下一个子任务的 instruction block
- 如果验收失败,和用户讨论是迭代当前 Task 还是调整设计
- 如果用户想跳过某个 Task,提醒相关的依赖风险

### 硬约束(不可违反)

1. 所有给 Claude Code 的指令用 markdown 代码块(```markdown ... ```)包起来
2. 所有 PowerShell 命令基于 `F:\Resource\SpatialExplorer_Standalone`
3. Python 环境:`$env:PYTHONPATH = "src;vendored"`
4. 不改 `vendored/cellvoyager/`
5. 不改 `tools.json` 已有 `data_feature_match` 值(除非 Task 4.1 加 `code_template` 新字段)
6. 不改 `execute_step_direct` 的 kernel 生命周期
7. 不回退 Phase 3 的 scout 集成(`--no-scout` CLI flag 保留)
8. Task 3.5-c 永久跳过(不把 scout_report 注入 `AnalystAgent.review_plan`)
9. `AVAILABLE PYTHON PACKAGES` 白名单保留 GraphST/banksy/novae/SpaGCN
10. 遇到不确定先问用户,不要猜

---

## 2. 项目背景与当前状态

### 2.1 项目一句话

**SpatialExplorer** 是面向 10x Visium 空间转录组的自主分析 Agent,零人工介入跨数据集运行,基于 108-工具注册表做 data-feature-driven 工具选择,产出可复现的 Jupyter notebook 分析报告。**目标投稿 Nature Methods**。

### 2.2 Phase 1/2/3 完成状态

| Phase | Tag | 核心成果 |
|---|---|---|
| Phase 1 | `phase1-complete` @ 5695c89 | Direct mode 工具 card 注入,mouse_brain ARI 0.677 → 0.7197 |
| Phase 2 | `phase2-complete` @ 8280d3b | 108 工具注册表接入所有决策节点,Agent auto-switch STAGATE→BANKSY |
| Phase 3 | `phase3-complete` | DataScoutAgent 三级流水线(Profiler + TopologyClassifier + ToolMatcher),Planner 消费 scout_report,3/3 数据集工具选择对齐 scout 算法推荐 |

### 2.3 Phase 3 结束时的三数据集 Baseline

| 数据集 | ARI | NMI | Plan Round 1 Tool | Scout Top-1 | Aligned? |
|---|---|---|---|---|---|
| mouse_brain | **0.7197** | 0.8223 | BANKSY | BANKSY | ✅ |
| dlpfc 151673 | **0.2945** | 0.4181 | GraphST | GraphST | ✅ |
| breast_cancer | N/A (no GT) | N/A | Novae | Novae | ✅ |

**Phase 2 → Phase 3 DLPFC 提升**:0.2792 → 0.2945(+5.5%)

### 2.4 Phase 3 结束时暴露的关键 Tech Debt(D17)

**DLPFC ARI 0.2945 远低于 GraphST paper 的 0.66**。

**根因**:LLM 生成的 GraphST 代码看到预归一化数据(max=3.835)后**跳过了 paper 要求的 normalize-before-train 流程**。skill template 只描述原则,不给 paper-accurate 代码骨架。

**这是 Phase 4 第一个要解决的问题**(Task 4.1)。

### 2.5 三方合作模式

| 角色 | 职责 |
|---|---|
| **User**(人类研究者) | 项目主人,在 PowerShell 跑脚本,review 输出,决定方向 |
| **Conversation Claude**(新对话里的你) | 战略、指令块撰写、结果解读、架构决策 |
| **Claude Code**(VSCode agent) | 代码执行、git commit、diff 汇报 |

### 2.6 当前系统架构(Phase 3 完成版)

```
run_agent.py
  ↓ _load_data → (h5ad, adata, gt_col)
  ↓
DataScoutAgent.scout(adata, dataset_name, gt_col, has_he=True)
  ├─ DataProfiler.profile() → DataProfile(23 字段)
  ├─ TopologyClassifier.classify(profile) → TopologyResult(LLM temp=0)
  └─ ToolSelector.match_by_data_features(profile, topology, top_k=3)
  → DataScoutReport → scout_report.json
  ↓
orchestrator.run(..., scout_report=scout_report)
  ↓
debate_plan (Planner ↔ Analyst,最多 3 轮)
  ├─ PlannerAgent.generate_plan_llm(scout_report=...)
  │   └─ _build_scout_context_section 注入 scout 到 system prompt
  └─ AnalystAgent.review_plan(plan, tool_knowledge) → APPROVE/REJECT
  ↓
for step in plan.steps:
  ├─ AnalystAgent.execute_step_direct(step) → Jupyter kernel
  ├─ InterpreterAgent.interpret_results() → 仅读文本输出
  └─ KnowledgeValidator.validate_findings() → CONFIRMED/MISSING/NOT_RUN
  ↓
outputs/{dataset}_{ts}/
  ├─ main_notebook.ipynb + result.json + scout_report.json
  ├─ data/adata_cache.h5ad
  └─ sub_notebooks/figures/csv/
```

**关键代码入口**:

| 用途 | 文件 |
|---|---|
| CLI 入口 | `run_agent.py` |
| Scout | `src/spatial_explorer/data_scout/` |
| Orchestration | `src/spatial_explorer/agents/orchestrator.py` |
| Planning | `src/spatial_explorer/agents/planner_agent.py` |
| Code gen | `src/spatial_explorer/agents/analyst_agent.py::execute_step_direct` |
| Interpretation | `src/spatial_explorer/agents/interpreter_agent.py` |
| Validation | `src/spatial_explorer/agents/knowledge_validator.py` |
| Tool matching | `src/spatial_explorer/tool_registry/tool_selector.py` |
| Skill templates | `src/spatial_explorer/skills/templates/*.md` |
| Tools registry | `src/spatial_explorer/tool_registry/tools.json`(108 工具) |
| Morphology(未深度嵌入) | `src/spatial_explorer/tissue_aware/morphology_analyzer.py` |

---

## 3. Phase 4 总体目标与决策锁定

### 3.1 用户已确认的决策(不再讨论)

1. **方向**:聚焦 SpatialExplorer → Nature Methods 投稿。**不做**"通用生物信息 Agent 3.0 平台"路线
2. **平台扩展**:仅扩展到其他空间转录组平台(Slide-seq / MERFISH / Stereo-seq / Xenium),**不做**泛生信格式(FASTA/BAM 等)。平台扩展推迟到 **Phase 5**
3. **RAG 层级**:Phase 5 做**轻量 RAG**(工具 paper method section 检索注入 prompt),Phase 4 不做 RAG
4. **PDF 解析**:**砍掉**,对 SpatialExplorer paper 没用
5. **Task 4.1 DLPFC 目标**:(b) 激进冲 0.50+,最多迭代 6 周
6. **VLM 方案**:(a) 复用 litellm + Anthropic 代理(一致性 + 预算可控)
7. **Moderator LLM**:(a) 和 Planner/Analyst 同一个模型(一致性)
8. **时间盒**:(b) normal 6 周(每 Task 1.5 周)
9. **morphology 嵌入位置**(约束 1):方案 **A+B**——注入 `TopologyClassifier`(scout 阶段)+ `PlannerAgent._build_scout_context_section`(planning 阶段)。**不碰** `vendored/hypothesis.py`(Direct 模式已不走该路径)
10. **replan 实现**(约束 2):方案 **A** —— 增量 fix step 插入,不重构 orchestrator 主循环

### 3.2 Phase 4 四任务(顺序不可乱)

```
Task 4.1  D17 skill template + code_template 升级
            ↓ [paper 底盘,DLPFC ARI 冲 0.50+]
Task 4.2  VLM 读 PNG 回嵌 InterpreterAgent
            ↓ [解决 reviewer "interpreter 是否幻觉" 质疑]
Task 4.3  Moderator Agent + 置信度早停(打包)
            ↓ [解决 2-agent collusion 偏见]
Task 4.4  增量 replan + morphology 嵌入(打包)
            ↓ [自我修正 + tissue-aware claim 真正落地]

→ Phase 4 完成,Paper Draft 可开始撰写
```

**为什么 4.1 必须最先**:paper 底盘。DLPFC 不冲上去,后面所有功能都是在烂底盘上盖楼。

**为什么 4.2 第二**:审稿 defense 必备。CellVoyager 原本就有 VLM self-critique,Direct 模式关掉了,必须回嵌。

**为什么 4.3 在 4.4 前**:Task 4.4 replan 的触发需要"判断 step 是否真的失败/方向是否真的错",这是 Moderator 的职责,所以 4.3 先落地。

**为什么 4.4 打包 replan + morphology**:两者都改 `planner_agent.py`,合并提交降低 diff 分散;都是"稳健性"改进,paper 可放同一 section。

### 3.3 Phase 4 验收门槛(四个 Task 全过才算 Phase 4 结束)

| 指标 | 标准 |
|---|---|
| DLPFC ARI | ≥ 0.50(理想),≥ 0.45(兜底) |
| mouse_brain ARI | ≥ 0.70(不回退) |
| breast_cancer pipeline | 100% 完成 |
| Debate 平均收敛轮数 | ≤ 2 |
| 人为注入 step 失败 | 有 replan 自动恢复 |
| InterpreterAgent 输出 | 含 `[VISUAL_EVIDENCE]` 段(关键 steps) |
| morphology 注入 | 至少 3 数据集 topology reasoning 中可见 |

---

## 4. Phase 4 路线图总览

### 4.1 四任务时间线(6 周)

```
Week 1  ── Task 4.1-a/b/c  (D17 初版,GraphST code_template,DLPFC 0.40+)
Week 2  ── Task 4.1-d/e    (Novae/BANKSY 补全 + DLPFC 冲 0.50)─── Checkpoint 1
Week 3  ── Task 4.2-a/b/c  (VLM 验证 + VLMInterpreter 类 + InterpreterAgent 集成)
Week 4  ── Task 4.2-d/e    (Validator 跨模态 + 回归)──────────── Checkpoint 2
Week 5  ── Task 4.3-a/b/c/d (Moderator 全流程)────────────────── Checkpoint 3
Week 6  ── Task 4.4 全部   (replan + morphology)──────────────── Phase 4 门槛
```

### 4.2 Checkpoint 用户执行的回归命令(PowerShell)

```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"

python -u run_agent.py --dataset mouse_brain --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset dlpfc --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset breast_cancer --max-steps 4 --fast-mode --direct-mode
```

**每个 Checkpoint 不过则暂停下一 Task**,回头迭代当前 Task。

---

## 5. Task 4.1 — D17 Skill Template + code_template 升级

### 5.1 背景

当前 `src/spatial_explorer/skills/templates/spatial_domain_detection.md` 是**描述性指引**(告诉 LLM "应该做 A、B、C")。LLM 看到 DLPFC 数据 max=3.835 就以为已归一化、跳过了 GraphST paper 要求的 normalize-before-train 步骤,ARI 停在 0.2945。

GraphST paper 在 DLPFC 上报告 0.66,差距主要来自这个被跳过的预处理步骤。Novae 和 BANKSY 也有类似问题——skill template 不够 prescriptive。

### 5.2 目标

给三个 **verified** 工具(GraphST、Novae、BANKSY)注入 **paper-accurate code_template**,让 LLM 在 `execute_step_direct` 阶段**直接拷贝+微调**,而不是从 markdown 文字描述"自由发挥"。

**验收**:DLPFC ARI ≥ 0.50(理想),≥ 0.45(兜底);mouse_brain 不回退 ≥ 0.70;breast_cancer pipeline 100% 完成。

### 5.3 实现思路

**数据流变更**:

```
当前:
  execute_step_direct prompt = system + tool_card(text) + skill_template(md) + step.goal
                ↓
  LLM 自由生成代码 → 可能跳过归一化

目标:
  execute_step_direct prompt = system + tool_card(text) + skill_template(md)
                             + code_template(NEW 字段,paper-accurate 骨架)
                             + step.goal
                ↓
  LLM 以 code_template 为骨架,只调整 dataset-specific 参数(n_domains 等)
```

**关键设计原则**:
- code_template 不是"完整脚本",而是**关键步骤的强制片段**
- 用注释标明哪些参数允许 LLM 调(e.g., `n_domains`),哪些禁止改(e.g., `sc.pp.normalize_total(target_sum=1e4)` 顺序)
- 每个 code_template 控制 ≤ 150 行,避免 prompt token 撑爆

### 5.4 子任务拆解(5 个子,5 个 commit)

#### Task 4.1-a:`tools.json` schema 扩展 + GraphST code_template 填充

- **改动文件**:`src/spatial_explorer/tool_registry/tools.json`
- **新增字段**:
  - `code_template: str`(可选,paper-accurate 骨架)
  - `code_template_notes: str`(说明哪里可调、哪里禁改)
- **只填 GraphST 一个工具**,先跑通
- **commit message**:`feat(tools): add code_template schema + GraphST paper-accurate template (Task 4.1-a, D17)`

#### Task 4.1-b:`analyst_agent.py::_build_direct_prompt` 注入 code_template

- **改动文件**:`src/spatial_explorer/agents/analyst_agent.py`
- **新增内部 helper**:
  - 函数名:`_inject_code_template(tool_id: str) -> str`
  - 从 tools.json 读当前 step 的 scout 推荐工具
  - 返回 markdown 片段:`CODE TEMPLATE (paper-accurate skeleton, adapt only marked parameters):\n...\n`
  - 如果没有 `code_template` 字段(10 个 estimated 工具),返回空串(safe fallback)
- **插入位置**:`_build_direct_prompt` 里,`AVAILABLE PYTHON PACKAGES` 之后,`step.goal` 之前
- **不改的地方**:不改 `review_plan`、不改 `_build_direct_prompt` 的其他部分、不改 orchestrator、不改 planner、不删现有 skill template markdown(并行增加 `code_template` 字段)
- **commit message**:`feat(analyst): inject code_template into direct prompt (Task 4.1-b, D17)`

#### Task 4.1-c:DLPFC 单数据集验证 + 迭代 GraphST code_template

- **不改代码**,用户 PowerShell 跑 DLPFC
- **目标**:DLPFC ARI ≥ 0.40(第一次冲击)
- **不达标则**:调 code_template 参数 / 强化注释,回 Task 4.1-a
- **最多 3 次迭代**,3 次还到不了 0.40 → 改成更激进版本(内嵌完整 normalize→train→extract 流程,几乎不留发挥空间)
- 成功进 Task 4.1-d

#### Task 4.1-d:Novae + BANKSY code_template 补全

- **改动文件**:`tools.json`(只加两个工具的 code_template)
- **验证**:mouse_brain 跑 BANKSY,breast_cancer 跑 Novae,ARI 不回退
- **此时 DLPFC 可能还没到 0.50**,留到 4.1-e
- **commit message**:`feat(tools): add code_template for Novae + BANKSY (Task 4.1-d, D17)`

#### Task 4.1-e:DLPFC 冲 0.50 的二次迭代

- 针对 DLPFC 单独优化 GraphST code_template(k_neighbors / epochs / refinement 参数)
- **最多 3 轮迭代**
- 3 轮还卡在 0.45 以下 → 暂停 Task 4.1,进 Task 4.2,Phase 4 末尾再回来冲第二波

### 5.5 验收标准

| 数据集 | 必须达到 | 理想目标 |
|---|---|---|
| DLPFC | ARI ≥ 0.45 | ARI ≥ 0.50 |
| mouse_brain | ARI ≥ 0.70(不回退) | ARI ≥ 0.72 |
| breast_cancer | pipeline 100% 完成 | Novae 产出合理的 domain 数 |

### 5.6 风险与预案

| 风险 | 可能性 | 预案 |
|---|---|---|
| code_template 太长,撑爆 Direct prompt | 中 | 每个 ≤ 150 行,冗余注释删掉 |
| GraphST 要求 GPU | 低 | 用户环境已有 GPU,template 里写清楚 device 选择 |
| mouse_brain BANKSY 因 API 变更而回退 | 中 | **每次 code_template 改动都跑 3 数据集回归** |
| DLPFC 冲不到 0.50 | 高 | 接受 0.45,paper 故事改成 "+62% over Phase 2" |

### 5.7 Claude Code 指令块设计要点

写指令块时需要强调:

- **背景段**:解释 D17 是什么、为什么 code_template 比 skill template markdown 更强
- **改动段**:精确到函数名(`_inject_code_template`)和插入位置
- **不要做的事**:不改 `review_plan`、不改 `_build_direct_prompt` 其他部分、不动 orchestrator/planner、不删现有 skill template markdown
- **验证**:Claude Code 跑 `python -c "import json; t=json.load(open('src/spatial_explorer/tool_registry/tools.json')); print([x for x in t if x.get('code_template')])"`
- **不做端到端测试**:那是用户 PowerShell 的事
- **commit 拆**:4.1-a、4.1-b、4.1-d 各一个 commit;4.1-c、4.1-e 是迭代,可能多个小 commit

---

## 6. Task 4.2 — VLM 读 PNG 回嵌 InterpreterAgent

### 6.1 背景

当前 `interpreter_agent.py` 只读 Jupyter cell 的 stdout、变量摘要和错误信息,**完全不看生成的 PNG 图**。这是 CellVoyager 原本的核心能力之一(VLM self-critique),切到 Direct 模式时去掉了。

Reviewer 必然问:"你怎么保证 interpreter 的 findings 不是纯文本幻觉?"——必须有 VLM 读图的答案。

### 6.2 目标

每个相关 step 结束后,读取该 step 生成的 PNG(一般在 `sub_notebooks/step{N}_*/figures/` 或 `outputs/.../figures/`),通过 Anthropic vision API 产出 `[VISUAL_EVIDENCE]` 段落,与现有文本 findings 合并,让 KnowledgeValidator 做**跨模态交叉验证**。

### 6.3 实现思路

**数据流变更**:

```
当前:
  step 跑完 → Interpreter 只读 text output → findings 仅基于文本
  Validator 验证 findings → CONFIRMED / EVIDENCE_MISSING

目标:
  step 跑完 →
    (a) Interpreter 读 text output(现有,不改)→ text_findings
    (b) VLMInterpreter 读 PNG(新增)→ visual_evidence
    (c) 合并 → findings 含 [TEXT] + [VISUAL_EVIDENCE] 段落
  Validator 做跨模态验证:
    text 说 7 个 domain,VLM 看图也说 7 个 spatial blob → 一致
    text 说 7,图看起来 3 很散 → metadata 标 visual_check="conflict"
```

**关键设计**:

- VLM 调用是**有预算的**。不是每个 step 都调,只对"产出图的、对下游有影响的"steps 调用
- 调用决策:`_should_call_vlm(step_category: str) -> bool`,white list:
  - `spatial_domain_detection`
  - `spatial_variable_genes`
  - `cell_type_annotation`
  - `niche_analysis`
- 单次 VLM 调用包 **≤ 3 张图**(每 step 就算画 10 张,只挑最重要的 3 张传)

### 6.4 子任务拆解(5 个子)

#### Task 4.2-a:litellm vision 接口可用性验证(水先试)

- **Claude Code 只写验证脚本**:`scripts/test_vlm_basic.py`
- **用户 PowerShell 跑该脚本**,确认 Anthropic 代理支持 vision input
- 如果不支持,Task 4.2 暂停,讨论备选(但 Decision 2 已定复用 Anthropic)
- **commit message**:`test(vlm): add basic vision API availability test (Task 4.2-a)`

#### Task 4.2-b:`vlm_interpreter.py` 新模块

- **新文件**:`src/spatial_explorer/agents/vlm_interpreter.py`
- **主要类**:`VLMInterpreter`
- **关键方法**:
  - `__init__(llm_config)`
  - `interpret_figures(png_paths: List[Path], step_context: str) -> VisualEvidence`
  - `_select_key_figures(png_paths: List[Path], max: int = 3) -> List[Path]`(挑图策略:命名含 "domain"/"umap"/"spatial" 优先)
  - `_encode_image_base64(path) -> str`
- **返回数据结构**:`VisualEvidence` dataclass
  - `summary: str`
  - `observations: List[str]`
  - `confidence: float`
  - `figures_used: List[str]`
- **prompt 模板**:`src/spatial_explorer/prompts/vlm_interpreter.txt`(新增)
- **commit message**:`feat(vlm): add VLMInterpreter module (Task 4.2-b)`

#### Task 4.2-c:`InterpreterAgent` 集成 VLMInterpreter

- **改动文件**:`src/spatial_explorer/agents/interpreter_agent.py`
- **加字段**:`self.vlm_interpreter: Optional[VLMInterpreter]`
- **在 `interpret_results` 里**:
  - 先跑现有文本 interpret(不动)
  - 如果 `_should_call_vlm(step.skill_category)`,调 VLMInterpreter
  - 把 VisualEvidence 格式化成 `[VISUAL_EVIDENCE]` markdown 段,append 到 findings
- **关键**:**不改 findings 数据结构的核心部分**,只在文本里加 markdown 段,validator 现有逻辑能继续用
- **commit message**:`feat(interpreter): integrate VLMInterpreter for visual evidence (Task 4.2-c)`

#### Task 4.2-d:`KnowledgeValidator` 跨模态验证逻辑

- **改动文件**:`src/spatial_explorer/agents/knowledge_validator.py`
- **新增函数**:`_check_visual_consistency(text_finding, visual_evidence) -> Literal["CONFIRMED", "EVIDENCE_CONFLICT", "VISUAL_MISSING"]`
- **关键**:validator 原先三态 `[CONFIRMED] / [EVIDENCE_MISSING] / [NOT_RUN]` **保持不变**(不破坏既有约定)
- 在 metadata 里加 `visual_check` 字段,不改主状态机
- VLM 说不一致时,不直接否决 finding,而是标记让 Task 4.4 的 replan 去处理
- **commit message**:`feat(validator): add visual cross-modal consistency check (Task 4.2-d)`

#### Task 4.2-e:3 数据集回归 + 成本分析

- **用户 PowerShell 跑 3 数据集**
- 验收:
  - main_notebook.ipynb 里相关 step 有 `[VISUAL_EVIDENCE]` 段
  - ARI 不回退(±0.01)
  - VLM 调用次数统计写到 result.json

### 6.5 验收标准

| 指标 | 标准 |
|---|---|
| 3 数据集 main_notebook 含 `[VISUAL_EVIDENCE]` 段 | 必须,至少 spatial_domain_detection step 有 |
| mouse_brain ARI | ≥ 0.70(±0.01) |
| DLPFC ARI | ≥ Task 4.1 最终值 −0.01 |
| breast_cancer pipeline | 100% 完成 |
| VLM 调用次数 | 记录,用作 paper Methods 成本讨论 |
| 跨模态 EVIDENCE_CONFLICT 记录 | 至少一个数据集出现一次(证明 VLM 在工作) |

### 6.6 风险与预案

| 风险 | 预案 |
|---|---|
| Anthropic 代理不支持 vision | Task 4.2-a 会挡住,用户决定是否改 env |
| VLM 读图幻觉,误判 | validator 只用 VLM 做 metadata 标记,不覆盖文本 findings |
| 每 run 成本翻倍 | white list 控制调用,单次 ≤ 3 图 |
| 图片路径解析错误(Windows 反斜杠) | 统一用 `pathlib.Path` |

### 6.7 Claude Code 指令块设计要点

- 强调"**不改现有文本 interpret 逻辑**,只是并行加 VLM 路径"
- prompt 模板单独文件(`src/spatial_explorer/prompts/vlm_interpreter.txt`),不 hardcode
- VLMInterpreter 必须可 **disabled**(`__init__(llm_config=None)` 返回空 VisualEvidence),为未来 `--no-vlm` CLI flag 留接口
- **测试**:`tests/test_vlm_interpreter.py`,用 mock litellm response,不调真 LLM
- Claude Code 不跑真 VLM 调用,那是 4.2-a 和 4.2-e 用户 PowerShell 的事

---

## 7. Task 4.3 — Moderator Agent + 置信度早停

### 7.1 背景

当前 Planner-Analyst 二人 debate 有**共谋风险**(两个 LLM 如果在同一偏见方向上,会早早 APPROVED 一个烂 plan)。breast_cancer 需要 3 轮才收敛——说明当前 debate 有时过度纠缠。

加一个 Moderator Agent 做独立裁决、打 consensus score,同时实现 score-based 早停。

### 7.2 目标

- 每轮 debate 结束,Moderator 打 `consensus_score ∈ [0, 10]`
- `consensus_score ≥ 9` 立即早停,不追 3 轮上限
- Moderator 输出 `continue_debate / early_stop / force_revise` 三态决策
- **不破坏 Planner/Analyst 接口**,Moderator 是新增第三方观察者

### 7.3 实现思路

**数据流变更**:

```
当前 debate 循环(最多 3 轮):
  Planner.generate_plan → plan
  Analyst.review_plan → review(score, feedback)
  if score ≥ 8 and min_score ≥ 7: APPROVED
  else: Planner.revise_plan

目标 debate 循环(最多 3 轮):
  Planner.generate_plan → plan
  Analyst.review_plan → review
  Moderator.adjudicate(plan, review, scout_report) → consensus_score + decision
  if decision == "early_stop": APPROVED
  elif decision == "force_revise": Planner.revise_plan(mandatory=True)
  elif decision == "continue_debate": 按现有逻辑走
```

**关键设计**:

- Moderator prompt 用 **rubric 打分量表**(不是 free judgment):
  - `tool_alignment_with_scout` (0-3):Plan 是否采用 scout 推荐工具
  - `step_coverage` (0-3):Plan 是否覆盖必要分析步骤
  - `risk_mitigation` (0-2):Plan 是否避开 tool anti_conditions
  - `scientific_logic` (0-2):Plan 的科学逻辑链条是否合理
  - 总分 10
- Moderator 看的信息:plan + Analyst review + scout_report。**不看 Planner 内部思考**,只看最终产出,保持独立性

### 7.4 子任务拆解(4 个子)

#### Task 4.3-a:`moderator_agent.py` 新模块

- **新文件**:`src/spatial_explorer/agents/moderator_agent.py`
- **主要类**:`ModeratorAgent`
- **关键方法**:
  - `__init__(llm_config)`
  - `adjudicate(plan, analyst_review, scout_report, debate_round) -> ModeratorVerdict`
- **ModeratorVerdict dataclass**:
  - `consensus_score: float`
  - `decision: Literal["early_stop", "continue_debate", "force_revise"]`
  - `rubric_breakdown: dict`
  - `reasoning: str`
- **常量**(模块顶部):
  - `MODERATOR_EARLY_STOP_THRESHOLD = 9.0`
  - `MODERATOR_FORCE_REVISE_THRESHOLD = 4.0`
- **prompt 模板**:`src/spatial_explorer/prompts/moderator.txt`(含完整 rubric)
- **commit message**:`feat(moderator): add ModeratorAgent with rubric-based adjudication (Task 4.3-a)`

#### Task 4.3-b:`orchestrator.debate_plan` 集成 Moderator

- **改动文件**:`src/spatial_explorer/agents/orchestrator.py`
- **最小侵入**:在现有 debate 循环**内部**加 Moderator 调用节点,**不重构循环**
- 在 debate_history 追加 Moderator verdict(供 paper Figure 2)
- ⚠️ **极其重要**:`orchestrator.py` 是 Phase 3 锁定区,但 `debate_plan` **允许**加 Moderator(不是重构,是增量注入)。指令块必须写清楚改的是**哪几行**,Claude Code 不扩大改动面
- **commit message**:`feat(orchestrator): integrate Moderator into debate_plan (Task 4.3-b)`

#### Task 4.3-c:`AnalysisReport` 序列化 Moderator 记录

- **改动文件**:`src/spatial_explorer/agents/orchestrator.py` 的 `AnalysisReport` dataclass
- **新增字段**:`moderator_verdicts: List[dict]`(每轮一个 verdict)
- 写到 result.json,paper Figure 2 数据源
- **commit message**:`feat(orchestrator): persist moderator_verdicts to result.json (Task 4.3-c)`

#### Task 4.3-d:3 数据集验证 + 收敛轮数统计

- **用户 PowerShell 跑 3 数据集**
- 验收:
  - breast_cancer 收敛 ≤ 2 轮(从当前 3 轮降)
  - mouse_brain / DLPFC 收敛 ≤ 1 轮(当前 1,保持)
  - ARI 不回退

### 7.5 验收标准

| 指标 | 标准 |
|---|---|
| breast_cancer 收敛 | ≤ 2 轮 |
| mouse_brain / DLPFC 收敛 | 1 轮(不回退) |
| 3 数据集 ARI | 不回退(±0.01) |
| result.json 含 `moderator_verdicts` | 必须 |
| rubric breakdown 可读 | 必须,paper supplementary table 用 |

### 7.6 风险与预案

| 风险 | 预案 |
|---|---|
| Moderator 幻觉,早停掉烂 plan | rubric 量表严格,threshold=9.0 刻意偏高 |
| Moderator 和 Analyst 打分冲突 | 正常,debate_history 记录冲突本身就是 paper 素材 |
| 增加 debate 延迟 | 每轮多 1 次 LLM 调用,3×3=9 次,可接受 |

### 7.7 Claude Code 指令块设计要点

- Moderator rubric prompt 关键:指令块给出 rubric 框架(4 维度打分依据),Claude Code 填充具体文字
- `MODERATOR_EARLY_STOP_THRESHOLD` 常量放 `moderator_agent.py` 顶部,不 hardcode orchestrator 里
- **测试**:`tests/test_moderator_agent.py`,mock LLM 测 verdict 解析 + edge case(score=9.0 刚好等于阈值的行为)
- 指令块强调"**不重构 debate_plan 循环**,只循环内加 Moderator 调用 + verdict 分支"
- **commit 拆**:4.3-a 和 4.3-b 分两个 commit(先 Moderator 类,再接 orchestrator),降低 diff 集中

---

## 8. Task 4.4 — 增量 replan + morphology 嵌入

### 8.1 打包原因

两件事都改 `planner_agent.py`,且都是"让系统更稳健"——paper 同一 section。

**replan 部分**:单 step 失败或 `[EVIDENCE_MISSING]` 后自动插入 fix step,不打断 pipeline。

**morphology 部分**:`morphology_analyzer.py` 已能从 HE 图生成组织结构描述,但 Direct 模式下**完全没被用**。tissue-aware claim 核心必须真正参与决策。

### 8.2 目标

**replan**:单 step 失败(error)或 validator 判 `[EVIDENCE_MISSING]` → Planner 生成 fix step,动态插入到 plan 当前位置之后,继续执行。**最多插入 2 个 fix step**(防死循环)。

**morphology**:HE 图的 morphology 摘要注入到:
- **TopologyClassifier**(scout 阶段)
- **PlannerAgent `_build_scout_context_section`**(planning 阶段)
- **None-safe**:没有 HE 图的数据集(未来 Slide-seq/MERFISH)不崩

### 8.3 实现思路

#### replan 数据流

```
当前 orchestrator.run step 循环:
  for step in plan.steps:
    execute_step_direct(step) → result
    interpret → findings
    validate → CONFIRMED/EVIDENCE_MISSING/NOT_RUN
    → 无论如何进下一个 step

目标:
  fix_counter = 0
  i = 0
  while i < len(plan.steps) and fix_counter <= 2:
    step = plan.steps[i]
    execute_step_direct(step) → result
    interpret → findings
    validate → status

    if status == "EVIDENCE_MISSING" or step_errored:
      if fix_counter < 2 and not step.is_fix_step:
        fix_step = Planner.inject_fix_step(step, findings, error)
        plan.steps.insert(i+1, fix_step)
        fix_counter += 1
        log("[REPLAN] inserted fix step at position i+1")
      # else: 放弃,继续(不打断 pipeline)
    i += 1
```

#### morphology 数据流

```
当前:
  morphology_analyzer → morphology_summary(生成但不用)

目标:
  run_agent.py 调 get_morphology_summary → morph_summary (可为 None)
  DataScoutAgent.scout(adata, ..., morphology_summary=morph_summary)
    → TopologyClassifier prompt 多一段 "## Histology Observation: {morph_summary}"
  orchestrator.run(..., morphology_summary=morph_summary)
    → PlannerAgent._build_scout_context_section 多一段 "### Tissue Morphology (H&E)"
```

### 8.4 子任务拆解(6 个子,强烈建议拆成 **2 个独立 instruction block**:4.4-a/b replan,4.4-c/d/e/f morphology)

#### Task 4.4-a:`PlannerAgent.inject_fix_step` 新方法

- **改动文件**:`src/spatial_explorer/agents/planner_agent.py`
- **新方法签名**:
  ```
  inject_fix_step(
    failed_step: AnalysisStep,
    findings: str,
    error: Optional[str],
    data_summary: str,
    scout_report,
  ) -> AnalysisStep
  ```
- **逻辑**:单次 LLM 调用,prompt 告诉 LLM "上一步失败/证据不足,原因 X,生成修复 step"
- **prompt 模板**:`src/spatial_explorer/prompts/inject_fix_step.txt`(新增)
- 返回 `AnalysisStep` 对象(复用现有 dataclass),**需要标记 `is_fix_step=True`**(在 dataclass 加字段,默认 False)
- **不改** `generate_plan_llm / revise_plan_llm / review_plan`(锁定区)
- **commit message**:`feat(planner): add inject_fix_step method for replan (Task 4.4-a)`

#### Task 4.4-b:`orchestrator.run` step 循环注入 replan 检查点

- **改动文件**:`src/spatial_explorer/agents/orchestrator.py`
- **极其最小侵入**:只改 step 循环内部,**不重构外层**
- **常量**:`MAX_FIX_STEPS_PER_RUN = 2`
- 加 `if validate_status == "EVIDENCE_MISSING" or step_errored:` 分支
  - 调 `Planner.inject_fix_step`
  - `plan.steps.insert(i+1, fix_step)`
  - 记录到 `report.replan_events: List[dict]`
- **replan_events 字段**:`{"step_index": int, "reason": str, "fix_step_title": str, "round": int}`
- 指令块强调"**不把 for 循环改成 while**"——用 index-based 迭代但小心动态修改 list
- **commit message**:`feat(orchestrator): incremental replan via fix_step injection (Task 4.4-b)`

#### Task 4.4-c:`morphology_analyzer` 轻量包装 + run_agent.py 调用点

- **不改** `morphology_analyzer.py` 核心逻辑
- **新 wrapper 函数**:`src/spatial_explorer/tissue_aware/__init__.py::get_morphology_summary(adata, dataset_name, has_he_image: bool) -> Optional[str]`
  - 没有 HE 图返回 `None`
  - 有的话调 morphology_analyzer 返回 200-400 字摘要
- **`run_agent.py`**:在 `DataScoutAgent.scout` 之前调用,得到 `morph_summary`
- 透传给 `scout(morphology_summary=...)` + `orchestrator.run(morphology_summary=...)`
- **commit message**:`feat(tissue_aware): add morphology summary wrapper for pipeline integration (Task 4.4-c)`

#### Task 4.4-d:`TopologyClassifier` 消费 morphology

- **改动文件**:`src/spatial_explorer/data_scout/topology_classifier.py`
- `classify(profile, morphology_summary: Optional[str] = None)` 新参数
- prompt 里加 `## Histology Observation`(仅当 morphology_summary 不为 None)
- **测试**:新增 `tests/test_topology_classifier_morphology.py`(mock LLM,检查 prompt 有无 morphology 时是否正确分叉)
- **commit message**:`feat(topology): inject morphology summary into topology classification (Task 4.4-d)`

#### Task 4.4-e:`PlannerAgent._build_scout_context_section` 消费 morphology

- **改动文件**:`src/spatial_explorer/agents/planner_agent.py`
- `_build_scout_context_section(scout_report, morphology_summary: Optional[str] = None)` 新参数
- 加 `### Tissue Morphology (H&E)`(仅当非 None)
- `generate_plan_llm` 和 `revise_plan_llm` 签名扩展,透传 morphology_summary
- **commit message**:`feat(planner): consume morphology summary in plan context (Task 4.4-e)`

#### Task 4.4-f:3 数据集回归 + 人为注入 step 失败测试

- **用户 PowerShell 跑 3 数据集** 验证 morphology 注入不崩
- **人为测 replan**:临时改一个 step 的 goal 让它必然失败,验证自动插入 fix step 并恢复
- 验收:
  - 3 数据集主流程不回退
  - morphology 在 scout_report 的 topology.reasoning 里可见
  - 人为注入失败,pipeline 不崩,replan_events 有记录

### 8.5 验收标准

| 指标 | 标准 |
|---|---|
| 3 数据集 ARI | 不回退(±0.01) |
| morphology 注入后 topology 分类 | 3/3 高置信度(不因 morphology 混淆) |
| 人为 step 失败 | pipeline 不崩,至少插入 1 个 fix step |
| result.json 含 `replan_events` | 必须(空 list 算通过) |
| 无 HE 图场景(预留) | morphology=None 时 pipeline 不崩 |

### 8.6 风险与预案

| 风险 | 预案 |
|---|---|
| replan 条件太宽,每 step 都插 fix,死循环 | `MAX_FIX_STEPS_PER_RUN = 2` 硬限制 |
| fix step 自己又失败 | `step.is_fix_step` flag,是则不再对它触发 replan |
| morphology 注入让 LLM 新幻觉 | prompt 明确标 "auxiliary hint, not ground truth" |
| orchestrator.py 改动触发锁定审查 | 增量注入不重构,diff ≤ 30 行;超过停下讨论 |
| mouse_brain(squidpy 内置)没 HE 图 | 确认有无,没有走 None 分支不崩就行 |

### 8.7 Claude Code 指令块设计要点

- **Task 4.4 最复杂**,拆成 **2 个独立 instruction block**(4.4-a/b replan;4.4-c/d/e/f morphology)
- 4.4-b 唯一碰 orchestrator.py,必须列**具体行号**和 before/after 片段,不给自由发挥
- 强调 `replan_events` dict 字段结构,paper Figure 用
- **测试纪律**:4.4-a、4.4-d、4.4-e 加 pytest 单测(mock LLM);4.4-b replan 逻辑用合成 fixture 测(不跑真 LLM)

---

## 9. 总体依赖关系与时间线

### 9.1 依赖链

```
Task 4.1 (D17)
    ↓ 底盘:DLPFC 冲 0.50+
Task 4.2 (VLM)
    ↓ 必要:为 4.4 replan 的触发条件(cross-modal EVIDENCE_CONFLICT)做准备
Task 4.3 (Moderator)
    ↓ 必要:为 4.4 replan 的"是否真需要重规划"提供判断依据
Task 4.4 (replan + morphology)
    ↓ 稳健性闭环
→ Phase 4 完成
```

### 9.2 Checkpoint 机制

**每个 Checkpoint 用户必须在 PowerShell 跑全量回归**,通过才进下一 Task:

- **Checkpoint 1**(Week 2 末):Task 4.1 完成,3 数据集 baseline 达到验收
- **Checkpoint 2**(Week 4 末):Task 4.2 完成,ARI 不回退 + `[VISUAL_EVIDENCE]` 段产生
- **Checkpoint 3**(Week 5 末):Task 4.3 完成,breast_cancer 2 轮收敛
- **Phase 4 门槛**(Week 6 末):Task 4.4 完成,所有验收指标达标

### 9.3 回退策略

如果某个 Task 卡死超过预期时间:

| Task | 卡死判定 | 回退策略 |
|---|---|---|
| 4.1 | DLPFC 6 次迭代仍 < 0.40 | 接受 0.40 作为 paper 数字,进 4.2 |
| 4.2 | Anthropic vision 不可用 | 用户决定换 OpenAI 或推迟到 Phase 5 |
| 4.3 | Moderator 判断质量差 | 调高 threshold 到 9.5,接受保守收敛 |
| 4.4 | replan 死循环频发 | `MAX_FIX_STEPS_PER_RUN = 1`,接受更保守恢复 |

---

## 10. 指令块编写通用约定

### 10.1 每个 Task 的 instruction block 结构模板

```markdown
# 任务:Task 4.X-Y — <短标题>

## 背景

<1-2 段,说明这个 sub-task 是 Phase 4 哪个环节、改动目的、paper 价值>

## 前置检查

1. `git log --oneline -5` 确认在预期 commit 之上
2. `git status` 工作树干净
3. (可选)pytest 现有测试全绿

## 改动

### 改动 1:<文件名>
<str_replace / create_file,给出足够上下文的 old_str / new_str,不给完整代码>

### 改动 2:...

## 步骤

1. view 当前文件确认 line 位置
2. str_replace / create_file
3. 语法检查:`python -c "import ast; ast.parse(open('...').read())"`
4. import 检查:`python -c "from ... import ..."`
5. pytest(如适用):`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/test_X.py -v`
6. commit(链式 bash,不要分步)

## 不要做的事

- **不要** 跑 run_agent.py(用户 PowerShell 工作)
- **不要** 跑 validate_*.py
- **不要** 改 vendored/cellvoyager/
- **不要** 扩大改动面(只改列出的文件)
- **不要** 修 Phase 1/2/3 锁定代码

## commit message

<遵循 <type>(<scope>): <desc> 格式,body 说 why 和 what>

## 汇报

1. `git diff --cached --stat`
2. commit hash
3. pytest 输出(如有)
4. **有失败立即停下贴 traceback,不要 commit**
```

### 10.2 Claude Code 自动修复边界

**允许自修复**:
- Claude Code 自己写的代码的语法错误(缺冒号、括号不匹配)
- 简单的 import 漏缺(`from typing import Optional` 这种)
- 最多 2 次自修复,每次必须在汇报里说明"修复了 X 问题,方式 Y"

**禁止自修复**:
- 测试不通过 → **停下报告**,让用户和 Conversation Claude 讨论设计问题
- 运行时错误(TypeError / AttributeError 之类) → 停下报告
- 任何架构层面调整 → 必须重新讨论

### 10.3 commit 粒度

- **一个子任务一个 commit**(Task 4.1-a 一个、4.1-b 一个、4.1-c 可能多个迭代)
- commit message 格式:`<type>(<scope>): <desc>`(feat/fix/test/docs/refactor/chore)
- body 说清 why 和 what,不复制改动内容

### 10.4 禁区清单(反复强调)

- ❌ `vendored/cellvoyager/` — 永不改
- ❌ `execute_step_direct` 的 kernel 生命周期 — 不改
- ❌ `AnalystAgent.review_plan` 注入 scout_report — Task 3.5-c 永久跳过
- ❌ `tools.json` 已有 `data_feature_match` 值 — 不改(但可加 `code_template` 新字段)
- ❌ `--no-scout` CLI flag — 保留
- ❌ Planner-Analyst debate 主循环重构 — 禁止
- ❌ `AVAILABLE PYTHON PACKAGES` 白名单删除 GraphST/banksy/novae/SpaGCN — 禁止

---

## 11. Phase 5 预留(Paper 投稿后)

Phase 4 完成后、paper 投稿 revision 阶段再做:

### Task 5.1:扩展到 1 个新空间转录组平台

- 推荐 **Slide-seq** 或 **MERFISH**(选一个,not all)
- 改动:`run_agent.py` `DATASETS` dict 加数据集 + `_load_data` 分支
- 验证 morphology=None 分支(无 HE 图场景)工作正常
- 给 reviewer "generalizes beyond Visium" 的 defense

### Task 5.2:轻量 RAG grounding

- 工具 paper method section 文档库(从 tools.json 里 verified 工具的 paper 链接爬 method 段)
- Planner/Analyst prompt 前检索 Top-3 相关段落注入
- 降低 LLM 内部知识幻觉

### Task 5.3:Ablation 自动化

- `scripts/run_ablation_study.py`
- 系统化跑 `--no-scout` vs with-scout 对比
- 生成 paper Figure 4 的表格数据

### 不做清单

- ❌ Docker 容器化(工程量大,paper 不必要)
- ❌ 跨任务 idea library(通用平台路线,不是 SpatialExplorer 本身需要)
- ❌ Biological KG / Agentomics / STELLA 自我进化(3.0 通用平台路线,已放弃)
- ❌ PDF 论文解析(已砍)

---

## 12. 附录:关键架构锁定清单

### 12.1 代码改动禁区

- ❌ 不改 `vendored/cellvoyager/`
- ❌ 不回退 CellVoyager free-exploration(`execute_step_direct` 是唯一生产路径)
- ❌ 不增 `max_fix_attempts` 超过 3
- ❌ 不尝试 GMM(k=n_classes) on DLPFC(经验证 ARI 回退)
- ❌ 不推单数据集 DLPFC 改进(Phase 3 已稳定 0.2945)
- ❌ 不回退"algorithm + LLM collaborative tool selection"(Phase 3 核心 novelty)
- ❌ 不改 `llm_call_json` 签名
- ❌ 不改生产命令 flags(`--max-steps 4 --fast-mode --direct-mode` 唯一验证组合)

### 12.2 数据完整性

- ❌ 不改 `tools.json` 已有 `data_feature_match` 值(Phase 3 Matcher 读)
- ❌ 不重生成 `mouse_brain_squidpy.h5ad`(复现性依赖)
- ❌ 不删 `barcode_level_layer_map.tsv`(DLPFC GT 注入依赖)
- ❌ 不从 `AVAILABLE PYTHON PACKAGES` 白名单删 GraphST/banksy/novae/SpaGCN

### 12.3 测试纪律

- ❌ 单测不调真 LLM(always mock `llm_fn`)
- ❌ 单测用合成 fixture(`make_mock_adata`, tmp_path)
- ❌ pytest 必须带 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`(否则 napari/vispy ModuleNotFoundError)

### 12.4 架构原则

- ❌ 不把 scout 注入 `AnalystAgent.review_plan`(Task 3.5-c 永久跳过)
- ❌ 不把 scout 调用移到 Orchestrator 内部(必须在 `run_agent.py main()` 以支持 `--no-scout`)
- ❌ 不把 scout 设为强制(graceful degradation:scout_report=None 必须工作)

### 12.5 新增约定(Phase 4 引入)

- ✅ `code_template` 是 `tools.json` 新字段,不覆盖现有字段
- ✅ VLMInterpreter 必须可 disabled(`__init__(llm_config=None)` 返回空)
- ✅ `MAX_FIX_STEPS_PER_RUN = 2`(replan 硬限制,防死循环)
- ✅ `MODERATOR_EARLY_STOP_THRESHOLD = 9.0`(可调,但首选保守)
- ✅ morphology 注入必须 None-safe(Slide-seq/MERFISH 无 HE 图场景)

---

## 📌 文档结尾:使用本文档的正确姿势

1. **首次使用**:下载本文档,保存到 repo 根目录或一个专门的 notes/ 目录
2. **新对话启动**:第一条消息里贴本文档全文,Claude 读完就知道 Phase 4 全貌
3. **Task 进行中**:用户在 PowerShell 跑完某 Task,把结果贴给 Conversation Claude,Claude 根据本文档判断下一步
4. **验收失败**:参考 Section 9.3 回退策略,或者和 Conversation Claude 讨论设计调整
5. **Phase 4 结束后**:本文档归档,进 Phase 5 时编写新的 Phase 5 Design Doc

**本文档作者职责分工**:
- Conversation Claude(你):根据本文档生成 Claude Code instruction block
- Claude Code:执行 instruction block,汇报 diff/hash
- 用户:PowerShell 跑端到端验证,决定 Task 是否通过

**本文档最重要的一句话**:

> **Phase 4 核心原则是"增量注入而非重构,paper 价值驱动而非工程完美主义"**。每次改动都问自己:这个改动对 paper 里某张 Figure / 某个 claim 有直接贡献吗?没有的话,推迟到 Phase 5 或者砍掉。

---

**Phase 4 启动指令**:用户确认本文档后,可以发"开始 Task 4.1-a"触发第一个 instruction block。

**文档结束**。
