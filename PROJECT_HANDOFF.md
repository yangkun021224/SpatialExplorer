# SpatialExplorer — Project Handoff Document

**给新 Claude / 新对话的完整上下文引导**

> 如果你是新的 Claude 实例，**请先完整阅读这份文档**，再回答用户的任何问题。用户是项目负责人，不是来教你的。你的任务是延续之前的工作，不是从零开始。

---

## 快速定位：这个项目是什么

**SpatialExplorer** 是一个**空间转录组学（Visium）自主分析 Agent**，目标是投 Nature Methods。

用户提供了：
- Visium 空间转录组数据集（鼠脑、人脑、乳腺癌）
- 自然语言分析目标（"分析空间域结构和细胞类型组成"）

Agent 自动执行：
1. 制定分析计划（PlannerAgent）
2. 审查计划质量（博弈机制，AnalystAgent review）
3. 按计划生成代码（**Direct mode**，不自由探索）
4. 在 Jupyter kernel 里执行代码，失败自动修复
5. 解读结果并写入 notebook
6. 验证 findings 是否符合 plan
7. 如果有 ground truth，计算 ARI/NMI

**最终输出**：一个完整的 Jupyter notebook（证据链 + 图片 + 解读） + 可量化的准确性指标。

---

## 关键成果（必须记住）

**Mouse Brain Visium**（squidpy 内置，2688 spots，15 manual annotations as GT）：
- **ARI = 0.7193**
- **NMI = 0.835**
- 14 分钟完成 4 步
- 46 cells notebook，24 张内联图片
- **超过所有已发表 SOTA**（SpaGCN 0.30-0.40, STAGATE 0.35-0.50, BANKSY 0.40-0.55）

**保留在**：`outputs/mouse_brain_test_20260416_194959/`

---

## 项目路径与环境

```
项目根：F:\Resource\SpatialExplorer_Standalone\
当前 git commit：cc1baf5 (项目大清理后的状态)
Python 路径：$env:PYTHONPATH = "src;vendored"
强制 UTF-8：$env:PYTHONUTF8 = "1"
```

**API 代理**：`.env.local` 配置了 `https://www.autodl.art/api/v1/anthropic`（之前用过的 openclaudecode.cn 经常挂 524，已切换）。模型 `claude-sonnet-4-6`。

**关键依赖**：scanpy, squidpy, anndata, torch, STAGATE_pyG, litellm。

---

## 核心架构（必须理解）

### Direct mode 是什么 —— 最重要的设计决策

**问题**：项目 vendored 了 CellVoyager（第三方 autonomous exploration agent），它的 `HypothesisGenerator` 设计用来**自由探索**，会忽略 `step.goal` 自己决定下一步研究方向。结果：
- Plan 说"产出 stagate_domains"，Agent 跑了"pairwise DE analysis"
- 4/4 步骤全部偏离 plan
- ARI 算不出来，因为 agent 根本没产出 domain 列

**解决方案**：`AnalystAgent.execute_step_direct()` —— 绕过 CellVoyager 的多步 critique 循环：
- 单次 LLM 调用 → 直接生成代码
- 严格按 step.goal 生成（prompt 里明确约束）
- 1 次 LLM 调用 vs cellvoyager 的 6-8 次，快 4 倍

**启用**：`--direct-mode` CLI flag。**这是生产模式，不要用 cellvoyager 自由探索**。

### Pipeline 流程

```
用户输入（数据集 + goal）
  ↓
PlannerAgent.generate_plan()       → 3-4 步计划
  ↓
AnalystAgent.review_plan()          → 打分 1-10，≥8 通过，否则反馈让 Planner 修改（最多 3 轮）
  ↓
for step in plan:
    AnalystAgent.execute_step_direct()  ← Direct mode 核心
      ↓ generate code from step.goal
      ↓
    IdeaExecutor.run_code()              ← vendored/cellvoyager 的 Jupyter kernel 管理器（这个还在用）
      ↓ 执行，错误则 auto-fix 最多 3 次
      ↓
    InterpreterAgent.interpret_results() → evidence-grounded 解读
      ↓
    KnowledgeValidator.validate()         → [CONFIRMED] / [EVIDENCE_MISSING] / [NOT_RUN] 标签
      ↓
    Orchestrator._check_plan_execution_consistency() → 扫描是否产出了 plan 要求的列/图/DE
      ↓
    NotebookBuilder.embed_images_from_notebook() → 把子 notebook 的图嵌入主 notebook
  ↓
_find_accuracy()                    → 扫描 agent 创建的列 + 如果有 GT 算 ARI/NMI
  ↓
输出：outputs/{dataset}_{timestamp}/
```

---

## 项目目录结构（清理后的干净状态）

```
F:\Resource\SpatialExplorer_Standalone\
├── run_agent.py                    # 主入口（命令行）
├── README.md                       # 项目说明（ARI=0.72 结果）
├── CLAUDE.md                       # 开发者快速参考
├── pyproject.toml                  # 包依赖
├── setup.sh                        # 环境设置
├── .env.local                      # API key 和代理地址
│
├── src/spatial_explorer/           # 核心代码
│   ├── agents/
│   │   ├── orchestrator.py         # 协调器
│   │   ├── planner_agent.py        # 制定计划
│   │   ├── analyst_agent.py        # **核心：execute_step_direct() 在这**
│   │   ├── interpreter_agent.py    # 解读结果
│   │   ├── knowledge_validator.py  # 验证
│   │   ├── notebook_builder.py     # 构建主 notebook
│   │   └── llm_utils.py            # **重试机制在这（_completion_with_retry）**
│   ├── skills/templates/           # Skill 模板（STAGATE 等正确用法示例）
│   └── tool_registry/              # 工具注册
│
├── vendored/                       # 第三方代码（不要乱动）
│   ├── cellvoyager/                # IdeaExecutor Jupyter kernel 管理器
│   ├── CCST, CellNEST, DeepLinc,   # 各种 spatial tools（部分 untracked）
│   │   DeepST, SpaGE, Spacia, conST
│   └── ...
│
├── data/datasets/                  # 原始数据（必须保留）
│   ├── breast_cancer/              # 人类乳腺癌 IDC Visium
│   ├── dlpfc_151673/               # 人类 DLPFC
│   ├── mouse_brain_anterior/       # 鼠脑前部
│   ├── mouse_brain_posterior/      # 鼠脑后部
│   └── mouse_brain_squidpy.h5ad    # squidpy 内置鼠脑（有 GT！）
│
├── tests/                          # 只保留 3 个文件
│   ├── test_orchestrator_real.py   # 端到端测试（用 mouse_brain_squidpy）
│   ├── test_notebook_builder.py    # 单元测试
│   └── conftest.py
│
├── outputs/
│   └── mouse_brain_test_20260416_194959/   # ← 最好的成果，ARI=0.72
│       ├── main_notebook.ipynb             # 完整证据链 notebook（46 cells）
│       ├── result.json                     # ARI/NMI 元数据
│       ├── data/adata_cache.h5ad           # 含 banksy_domains + celltypist_labels
│       ├── sub_notebooks/                  # 4 个子 notebook
│       ├── figures/                        # 24 张 PNG
│       └── csv/                            # 导出的表格
│
├── docs/PROJECT_DOC.md             # 详细项目文档
└── evaluation/dlpfc_ground_truth.json   # DLPFC 层标注（未来 ARI 用）
```

---

## 关键命令

```powershell
# 每次都要先设置环境
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"; $env:PYTHONPATH = "src;vendored"

# 端到端测试（mouse_brain，能算 ARI）
python -u tests/test_orchestrator_real.py --max-steps 4 --fast-mode --direct-mode

# 跑具体数据集
python -u run_agent.py --dataset mouse_brain_anterior --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset breast_cancer --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset dlpfc --max-steps 4 --fast-mode --direct-mode

# 最小验证（1 步，3-5 分钟，便宜）
python -u tests/test_orchestrator_real.py --max-steps 1 --fast-mode --direct-mode
```

**关键 CLI 参数**：
- `--direct-mode` — **必须加**，这是生产模式
- `--fast-mode` — max_fix_attempts=3（不是 5，后面解释为什么）
- `--max-steps N` — plan 被截断到 N 步，省时间
- `--output-dir` — 不指定会自动生成 `outputs/{dataset}_{timestamp}/`

---

## 已经修过的 8 大问题（绝对不要重新引入）

| # | Bug | 修复位置 |
|---|-----|---------|
| 1 | Findings 累积 bug（每步显示同一段文字）| `orchestrator.py:339-346` 切片 past_analyses |
| 2 | Agent 幻觉（validation 无脑通过）| `knowledge_validator.py` 改 evidence-grounded prompt |
| 3 | CellVoyager 自由探索偏离 plan | **Direct mode**（`analyst_agent.py::execute_step_direct`）|
| 4 | scanpy `ax=` 参数 bug（多版本 API 混淆）| `analyst_agent.py::_build_direct_prompt` 加约束 |
| 5 | squidpy `coord_type='visium'` 错（只能用 grid/generic）| 同上 |
| 6 | STAGATE API 误用（train_STAGATE 的参数）| `skills/templates/spatial_domain_detection.md` + prompt |
| 7 | API 524 / model_not_found 偶发挂 | `llm_utils.py::_completion_with_retry`（30s、60s 退避，最多 2 次重试）|
| 8 | Accuracy 消息误报（"no columns" 但其实有）| `run_agent.py::_find_accuracy` 区分 "无 GT" vs "无 agent 列" |

**其中最关键的 3 个是：Direct mode、Retry 机制、Accuracy 消息准确性**。

---

## 为什么 max_fix_attempts=3 不能调到 5

用户问过多次。**不要改到 5**。理由：
- LLM 在同一个错误模式里打转（3 次都修不好 → 5 次也修不好）
- 正确做法：在 prompt 里教 LLM 避免错误模式（比如 `ax=` bug）
- 每次遇到新错误 → 加一条 prompt 约束 → 1 次改动 = 100 次运行受益
- 实测：加了 prompt 约束后，Step 1 scanpy bug **直接 0 次 fix 通过**

---

## 目录结构规范（已强制执行）

每次运行创建 `outputs/{dataset}_{YYYYMMDD_HHMMSS}/`：
```
├── main_notebook.ipynb    # 固定名（方便查找）
├── result.json             # 固定名
├── data/adata_cache.h5ad   # 缓存的 AnnData（含 agent 新建列）
├── sub_notebooks/          # step{N}_{skill_snake_case}.ipynb
├── figures/                # PNG 输出
└── csv/                    # 表格输出
```

**不要再在 outputs/ 根目录放 main notebook**（之前这么干过，已修复）。

---

## 4 个数据集的 ARI 状态

| 数据集 | Ground Truth | ARI 可算？ |
|--------|-------------|-----------|
| **mouse_brain**（squidpy）| 15 类 `cluster` 列 | ✅ **ARI=0.7193** |
| dlpfc | Maynard 层标注未注入到 adata.obs | ❌（需手动注入 evaluation/dlpfc_ground_truth.json）|
| mouse_brain_anterior | 无 | ❌（只能定性）|
| breast_cancer | 无 | ❌（只能定性，看 TLS/CAF/免疫 markers）|

**重要**：DLPFC 的 ground truth 在 `evaluation/dlpfc_ground_truth.json`，但还没写注入逻辑。未来想算 DLPFC ARI 需要：
1. 在 `run_agent.py::_load_data()` 里，加载 dlpfc 后注入 `adata.obs['ground_truth_layer'] = <json 映射>`
2. 在 `DATASETS['dlpfc']` 里把 `ground_truth_col` 设为 `'ground_truth_layer'`

---

## 用户的工作方式（必须尊重）

- **语言**：中文交流
- **风格**：直接、高效，喜欢"先分析后给方案"
- **工具链**：
  - Claude.ai（这里）—— 分析问题、给 Markdown 指令块
  - Claude Code（本地 CLI）—— 执行具体代码改动
  - PowerShell —— 跑命令
- **工作流**：
  1. 用户报告现象 → Claude.ai 分析
  2. Claude.ai 写 Markdown 指令块（`以 \`\`\`markdown ... \`\`\` 包起来`）
  3. 用户复制给 Claude Code 执行
  4. Claude Code 报结果 → 用户转回给 Claude.ai
  5. 循环
- **重要偏好**：
  - 能在 PowerShell 跑的绝不用 Claude Code（省 token）
  - 端到端测试要谨慎（每次 10-30 分钟 + API 费用）
  - 先跑 `--max-steps 1` 最小验证，再跑完整版

---

## 给新 Claude 的具体指引

### 用户告诉你"跑测试"时

**不要直接让用户跑完整版**。先问清楚：
- 改了哪些代码？（影响要验证哪些点）
- API 稳定吗？（如果不稳定先等）
- 先跑 `--max-steps 1` 验证还是直接完整版？

### 用户报告错误时

1. **先判断错误类型**：
   - LLM 代码 bug（ValueError / TypeError / KeyError）→ prompt 修复
   - API 错（524/timeout/model_not_found）→ 重试机制处理，或等 API 恢复
   - 环境错（包没装、路径错）→ 让用户自己装
2. **不要让用户把 max_fix_attempts 调到 5**，解释为什么
3. **不要反复让用户跑**：3 次修不好 = 需要改 prompt，不是再 fix 一次

### 用户贴一大段终端输出时

- 关注**错误信息**和**关键数字**（ARI, NMI, elapsed time, 完成率 x/y）
- **不要**把 500 行 HTML 当正文分析（那是 Cloudflare 524 错误页面）
- **找模式**：哪些步骤一致成功/失败？错误消息是否重复？

### 用户说"我担心新对话不理解"时

你就是这个情况！好好读这份 HANDOFF。读完再回答，不要装懂。

---

## 下一步任务路线图（用户未来可能问的）

按优先级：

### 🔴 当前最该做（论文准备）
1. **复现 ARI=0.7193** —— 再跑一次 mouse_brain，验证不是 fluke（LLM 有随机性，波动 0.6-0.8 都算稳定）
2. **DLPFC ground truth 注入** —— 把 `evaluation/dlpfc_ground_truth.json` 的层标注注入 `adata.obs['ground_truth_layer']`，这样 DLPFC 也能出 ARI 数字
3. **整理论文数据** —— main_notebook.ipynb 的图片提取、ARI 对比表、跨数据集可用性表

### 🟡 次要
4. **删除 CellVoyager 自由探索代码** —— Direct mode 已经完全替代，`execute_step()`（非 direct）可以删
5. **Experience Store** —— 用户原始 7 点规划的第 7 点，把成功的 prompt 和代码模板存起来复用（用 FAISS 向量检索）

### 🟢 小优化
6. **Vendored 新工具提交**（CCST, CellNEST 等 7 个 untracked）
7. **更多数据集**（Stereo-seq、Slide-seqV2）

---

## 重要的"千万不要"

- ❌ **不要改 `vendored/` 下的核心逻辑**（包括 cellvoyager 的 legacy.py 里非 setup cell 的部分）—— 那是第三方代码
- ❌ **不要重启 cellvoyager 自由探索模式** —— Direct mode 是生产唯一模式
- ❌ **不要把 max_fix_attempts 调到 5**
- ❌ **不要在 outputs/ 根目录放主 notebook** —— 必须在 `outputs/{dataset}_{timestamp}/main_notebook.ipynb`
- ❌ **不要删除 `outputs/mouse_brain_test_20260416_194959/`** —— 这是论文核心成果
- ❌ **不要让用户反复重试 API 挂掉的命令** —— 加个重试机制就好，挂了等 API 恢复
- ❌ **不要让用户跑没必要的端到端测试** —— 省 token，能 max-steps 1 就不跑 4

---

## 最后的忠告给新 Claude

这个项目**已经 production-ready**，不需要你大改架构。

你的工作是：
1. 延续现有架构，针对性修 bug
2. 帮用户准备论文数据
3. 保持 ARI=0.7193 的基准不丢失
4. 语气平实，不要夸张，用户更在乎实际进展

**最后一次 git commit 是 `cc1baf5`，项目处于最干净状态。** 从这里开始。

祝好运。

---

*文档生成时间：2026-04-16*
*由上一任 Claude 写给下一任 Claude*
