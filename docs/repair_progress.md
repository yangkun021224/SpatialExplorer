# 修复进度日志

> 每个 task 完成后更新

## Phase R0 — 2026-04-10

### 会话 1
- 完成全项目诊断，确认 5 个核心缺陷
- 创建 repair_plan.md, repair_findings.md, repair_progress.md
- 状态：完成

## Phase R1 — 2026-04-10

### 会话 2
- Step 1: 理解现有 GT 格式（S1-S12 method categories → findings）
- Step 2: 为 10 篇论文创建 `_findings_gt.json`，共 84 个 findings
- Step 3: 创建 `run_finding_judge.py`（语义匹配 + precision/recall）
- Step 4: 创建 `run_base_llm_findings.py` + `run_agent_text_mode_findings.py`
- Step 5: 创建 `tests/test_finding_judge.py`（18 tests，全通过）
- Step 6: Paper #1 端到端验证通过
- Step 7: Base LLM 全 10 篇论文运行完成
- Step 8: Agent text-mode 全 10 篇论文运行完成
- Step 7-8 judge: 两组结果均完成评判
- Step 9: 测试通过，提交代码
- Step 10: 更新修复计划文件
- 结果: Base LLM micro_P=0.5978, Agent micro_P=0.6014（几乎无差异）
- 状态：完成

## Phase R2 — 2026-04-10

### 会话 3
- Step 1: 诊断发现 `_load_agent_knowledge()` 返回空字符串（源文件不存在于 F:\Resource\src\）
  - R1 agent 评测实际上等同于 base LLM（无知识注入）
- Step 2: 重写 `run_agent_text_mode_findings.py`
  - 删除 `_load_agent_knowledge()`，替换为 3 类域知识：
    - `SPATIAL_FINDINGS_TAXONOMY`: 8 类空间生物学 finding 模式
    - `TISSUE_PRIORS`: 7 种组织特异性先验知识（brain/heart/liver/embryo/tumor/kidney/skin）
    - `AGENT_FINDINGS_PROMPT`: 含 6 维推理框架
  - 新增 `_classify_tissue()` 和 `_get_tissue_prior()` 函数
- Step 3: 重跑评测并验证
  - Agent micro_P=0.631（+0.033 vs Base LLM 0.5978）✓
  - Agent micro_R=0.4171（+0.039 vs Base LLM 0.3779）✓
  - 最大单篇下降 -0.143（Paper 7），未超过 0.15 阈值 ✓
- Step 4: 决策 — 接受结果，不做进一步 prompt 迭代（text-mode 有天花板）
- Step 5: 提交代码 + 更新修复文件
- 状态：完成

## Phase R3 — 2026-04-11

### 会话 4-5
- Step 1: 下载并预处理 5 个空间转录组数据集（lymph_node, breast_cancer, mouse_brain, squidpy_brain, mouse_brain_sagittal）
  - 修复 numpy 二进制兼容问题（numpy 2.x vs conda numpy 1.x）
  - 安装缺失依赖：leidenalg, instructor, datashader
- Step 2: 稳定性测试 — 单次 lymph_node 运行
  - 修复 Jupyter kernel sys.path 注入问题（legacy.py setup cell）
  - 结果：5 code cells, 5 images, 1 error, 2.0MB notebook ✓
- Step 3: 批量运行 8 runs（4 datasets × 2）
  - `scripts/r3_batch_runner.sh` 顺序执行，避免 rate limit 冲突
  - lymph_node_run1 因 skip 逻辑问题只产出 1 notebook，后补跑完 3 个
  - 耗时约 6 小时完成全部 8 runs
- Step 4: Notebook 质量汇总
  - 25 notebooks, 122 code cells, 131 images, 24 errors
  - GOOD 率 18/25 = 72%
  - CHECK 主因：`python` 标记泄漏（LLM 输出格式问题，6/7 CHECK notebooks）
  - 分析类型分布：SVG(9), 配体-受体(6), 区域结构(6), 细胞周期(4)
- Step 5: 更新修复文件 + 提交
- 状态：完成

## Phase R4+R5 — 2026-04-11

### 会话 6
- Step 1: 创建 `extract_notebook_findings.py`（从 notebook 提取结构化发现）
  - 读取 notebook markdown cells 和 code outputs
  - 用 LLM (Claude Sonnet) 提取 3-5 个具体生物学发现
  - 要求包含基因名、统计量、空间模式等具体细节
- Step 2: 运行 finding 提取
  - 18 个 GOOD notebooks 全部处理成功
  - 提取 90 个结构化发现（每 notebook 5 个）
  - 发现质量高：含 Moran's I 数值、p-values、具体基因排名
- Step 3: 生成最终对比报告 `results/final_comparison_report.md`
  - 三层对比：method-level → finding-level → full execution
  - 5 个 full execution 独有发现示例
  - 修复前后对比总结
- Step 4: 更新 `SpatialExplorer/README.md` Results 表
  - 添加 finding-level 和 full execution 结果
- Step 5: 提交代码 + 标记全部阶段完成
- 状态：完成

---

## 全部修复完成

所有 6 个阶段（R0-R5）均已完成。最终成果：
- **Text-mode Agent > Base LLM**: precision 0.631 > 0.598, recall 0.417 > 0.378
- **Full execution**: 25 notebooks, 131 images, 90 findings across 4 datasets
- **核心论证**: Agent 的价值在于从原始数据中自主发现生物学规律，而非预测论文方法

## Phase R6 — 2026-04-11

### 会话 7
- Step 1: 创建 DLPFC 背景文件（层解剖学描述、数据集信息）
- Step 2: 在 DLPFC 151673 上运行 Agent（2 runs × 3 analyses）
  - Run 1: 2 notebooks（analysis 3 因图片超 8000px 跳过）
  - Run 2: 3 notebooks（全部完成）
  - 全部 5 notebooks GOOD（0-1 errors each）
- Step 3: 在 DLPFC 151507 上运行 Agent（1 run × 3 analyses）
  - 3 notebooks，全部 GOOD
- Step 4: 从 8 个 DLPFC notebooks 提取 40 个发现
  - 高质量：含 Moran's I、Spearman ρ、p-values、具体基因名
  - Agent 多次独立发现 MBP/MOBP/PLP1 白质标记
- Step 5: 闭环评估 — Agent findings vs Paper #1 GT (10 findings)
  - 严格匹配: 3/10 GT covered (F1 白质标记, F2 PCP4, F10 PCA)
  - 宽松匹配: 6/10 GT covered (+F3 AQP4, +F4 SVGs, +F9 层空间组织)
  - 未覆盖 4 个 GT 需要外部数据（snRNA-seq, GWAS, SFARI）
- Step 6: 提交 + 更新修复文件
- 状态：完成
