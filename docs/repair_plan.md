# SpatialExplorer 修复计划

> 创建时间：2026-04-10
> 总体目标：让 Agent 在评测中显著优于 Base LLM，证明"假设驱动自主发现"的价值

## 阶段清单

### Phase R0 — 诊断确认 + 创建修复计划 [状态：完成]
- 创建 repair_plan.md / repair_findings.md / repair_progress.md
- 确认 5 个核心缺陷的根因

### Phase R1 — 重构 SpatialBench 评测方式 [状态：完成]
目标：从"预测 methods"改为"发现匹配"评测
关键产出：
- 10 篇论文的 `{id}_findings_gt.json`（共 84 个 findings）
- `run_finding_judge.py`（发现层面的语义匹配评分）
- `run_base_llm_findings.py` + `run_agent_text_mode_findings.py`
- `tests/test_finding_judge.py`（18 个测试全通过）
- 新评测 baseline 结果：Base LLM 0.5978, Agent 0.6014 (micro precision)

### Phase R2 — 修复 prompt 偏移问题 [状态：完成]
目标：修复 _load_agent_knowledge() 导致的注意力偏移，使 agent text-mode > base LLM
关键产出：
- 根因确认：`_load_agent_knowledge()` 返回空字符串（文件不存在）
- 重写 `run_agent_text_mode_findings.py`：域知识注入 (taxonomy + tissue priors + reasoning framework)
- Agent micro_P=0.631 > Base LLM 0.5978, micro_R=0.4171 > 0.3779
- 无单篇下降超过 0.15
- 决策记录：text-mode 有天花板，真正 Agent 价值在 full execution

### Phase R3 — Full Execution 批量测试 [状态：完成]
目标：在 ≥3 个数据集上批量运行，收集 ≥20 个分析结果
关键产出：
- `scripts/r3_batch_runner.sh` 批量运行脚本
- 25 个 notebooks（4 datasets × 2 runs × 3 analyses + 1 stability test）
- 18/25 GOOD 率（72%），131 张图片，122 个 code cells
- 4 种假设驱动分析类型：SVG 检测、配体-受体通信、区域结构、细胞周期/通路

### Phase R4 — 新增"发现匹配"评测管线 [状态：完成]
目标：从 full execution notebook 中提取结构化的生物学发现
关键产出：
- `extract_notebook_findings.py`（LLM 驱动的 finding 提取）
- 18 个 GOOD notebooks → **90 个结构化发现**
- `results/notebook_findings.json`

### Phase R5 — 完整评估 + 最终报告 [状态：完成]
目标：生成完整对比报告，证明修复有效
关键产出：
- `results/final_comparison_report.md`（三层对比报告）
- 更新 `SpatialExplorer/README.md` Results 表
- 全部 6 个阶段（R0-R5）完成

### Phase R6 — DLPFC 真实数据闭环评估 [状态：完成]
目标：在论文原始数据上运行 Agent，验证能否自主重现论文核心发现
关键产出：
- 8 个 DLPFC notebooks（151673×2 runs + 151507×1 run），全部 GOOD
- 40 个结构化发现（8 notebooks × 5 findings）
- 闭环评估：严格匹配 3/10 GT（F1,F2,F10），宽松匹配 6/10 GT（+F3,F4,F9 partial）
- 未覆盖 GT 中 4 个需要外部数据（snRNA-seq, GWAS, smFISH 验证）
