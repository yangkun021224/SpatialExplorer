# 修复过程中的发现与决策记录

> 每次有新发现、新决策、遇到新问题时更新此文件

## 已确认的诊断事实

### 评测结果（修复前）
| 模式 | Micro Precision | Matched/Total | 备注 |
|------|:-:|:-:|------|
| Base LLM (Claude Sonnet) | 0.412 | 29/71 | 旧评测 baseline |
| Agent text-mode | 0.385 | 26/71 | 比 base LLM 差 |
| Agent full execution | N/A | 5 analyses | 数据量不足，无法比较 |

### Category 偏移详情
| Category | Base LLM | Agent | Delta | 根因 |
|----------|:--------:|:-----:|:-----:|------|
| S3 Deconvolution | 8 | 2 | -6 | 注入知识中完全不提 Deconvolution |
| S5 Neighborhood | 1 | 6 | +5 | SpatialToolkit 3/5 函数都是 S5/S6 类 |
| S11 Registration | 2 | 0 | -2 | 注入知识中不提 Registration |
| S2 SVG Detection | 3 | 4 | +1 | Moran's I 在注入知识中被重点描述 |

### Prompt 偏移精确根因
- `_load_agent_knowledge()` (run_agent_text_mode.py:28-46) 注入了：
  - DeepResearch_Analyses.txt 末尾的 Spatial Transcriptomics 章节
  - coding_guidelines.txt 中 SpatialToolkit 的 ~800 字使用指南
- 这些内容全部指向 S5/S6 类分析函数
- S3 Deconvolution 和 S11 Registration 在注入知识中零覆盖
- Paper #8 (Lohoff_2022_seqFISH) 差距最大：0.556 → 0.222

### SpatialToolkit 现状
| 函数 | 类型 | 实际实现 |
|------|------|---------|
| analyze_spatial_autocorr | A 类 | 3 行 squidpy 封装 |
| compute_interaction_matrix | A 类 | 3 行 squidpy 封装 |
| compute_co_occurrence | A 类 | 3 行 squidpy 封装 |
| compute_ripley | A 类 | 3 行 squidpy 封装 |
| receptor_ligand_analysis | A 类 | 3 行 squidpy 封装 |
| spatial_domain_identify | B 类 | NotImplementedError |
| stlearn_spatial_trajectory | B 类 | NotImplementedError |
| impute_method_run | B 类 | NotImplementedError |

## 设计决策记录

### R1: 从 method-matching 转向 finding-matching
- 旧评测维度"预测相同分析方法"实际上在评 LLM 对方法论的记忆
- 新评测维度"预测相同生物学发现"更能反映 agent 的科学价值
- 84 个 GT findings 覆盖 6 类：marker_gene, spatial_pattern, cell_interaction, pathway, domain_structure, other

### R1 结果分析（findings-level evaluation）
| 模式 | Micro P | Micro R | Macro P | Macro R | Matched Agent | Matched GT |
|------|:-------:|:-------:|:-------:|:-------:|:-------------:|:----------:|
| Base LLM | 0.5978 | 0.3779 | 0.5952 | 0.3810 | 50/84 | 32/84 |
| Agent text-mode (R1, broken) | 0.6014 | 0.3463 | 0.6071 | 0.3452 | 51/84 | 29/84 |

**R1 核心发现**: R1 agent 与 base LLM 几乎无差异，因为 `_load_agent_knowledge()` 返回空字符串
（源文件 `DeepResearch_Analyses.txt` 和 `coding_guidelines.txt` 在 F:\Resource\src\ 下不存在）。

### R2 修复后结果（domain knowledge injection）
| 模式 | Micro P | Micro R | Macro P | Macro R | Matched Agent | Matched GT |
|------|:-------:|:-------:|:-------:|:-------:|:-------------:|:----------:|
| Base LLM | 0.5978 | 0.3779 | 0.5952 | 0.3810 | 50/84 | 32/84 |
| Agent text-mode (R2, fixed) | **0.631** | **0.4171** | **0.631** | **0.4167** | 53/84 | 35/84 |
| Delta | +0.033 | +0.039 | +0.036 | +0.036 | +3 | +3 |

**R2 核心发现**: 域知识注入使 Agent 在 precision 和 recall 上均超过 Base LLM。
改进来源：8 类空间生物学 finding taxonomy + 7 种组织特异性 prior + 结构化推理框架。

### Per-paper 详情对比
| Paper | Base P | Agent P | Delta | Base R | Agent R | Delta |
|-------|:------:|:-------:|:-----:|:------:|:-------:|:-----:|
| 1 DLPFC | 0.700 | 0.800 | +0.10 | 0.600 | 0.600 | 0.00 |
| 2 Hunter MI | 0.625 | 0.500 | -0.13 | 0.500 | 0.375 | -0.13 |
| 3 Wei Liver | 0.625 | 0.875 | +0.25 | 0.250 | 0.625 | +0.38 |
| 4 Chen Brain | 0.250 | 0.250 | 0.00 | 0.250 | 0.250 | 0.00 |
| 5 Chen Liver | 0.375 | 0.625 | +0.25 | 0.250 | 0.375 | +0.13 |
| 6 Rao HF | 0.556 | 0.556 | 0.00 | 0.333 | 0.333 | 0.00 |
| 7 Ji CSCC | 1.000 | 0.857 | -0.14 | 0.429 | 0.571 | +0.14 |
| 8 Lohoff seqFISH | 0.625 | 0.625 | 0.00 | 0.500 | 0.375 | -0.13 |
| 9 Biermann Melanoma | 0.222 | 0.222 | 0.00 | 0.222 | 0.222 | 0.00 |
| 10 Erickson Prostate | 1.000 | 1.000 | 0.00 | 0.444 | 0.444 | 0.00 |

### R2 决策记录

**决策**: 接受 R2 结果，不做进一步 prompt 迭代。

**理由**:
1. 达到最低验收标准（micro_P 0.631 > 0.5978，recall 0.4171 > 0.40）
2. 没有任何 paper 的精度下降超过 0.15（最大下降 Paper 7: -0.143）
3. 最大改进出现在有明确组织结构的论文（Paper 3 Liver +0.25, Paper 5 Breast +0.25）
4. 困难论文（Paper 4 Embryo, Paper 9 Melanoma）无变化——这些可能需要实际数据分析才能提升
5. Text-mode 本身就有天花板：没有数据访问，只靠域知识和推理预测论文发现
6. Agent 的真正价值应在 Phase R3 full execution 中体现

### R3 数据集清单

| # | Name | Spots | Genes | Tissue | Platform | Size |
|---|------|------:|------:|--------|----------|------|
| 1 | visium_lymph_node | 4,035 | 19,813 | Human lymph node | 10x Visium | 242M |
| 2 | visium_breast_cancer | 3,798 | 19,690 | Human breast cancer | 10x Visium | 226M |
| 3 | visium_mouse_brain | 2,903 | 16,924 | Mouse brain coronal | 10x Visium | 162M |
| 4 | squidpy_visium_brain | 2,688 | 16,957 | Mouse brain (squidpy) | 10x Visium+H&E | 314M |
| 5 | visium_mouse_brain_sagittal | 2,702 | 17,538 | Mouse brain sagittal | 10x Visium | 181M |

## 遇到的问题

### R1: spatial_explorer.__init__ 导入 scanpy 阻断测试
- `__init__.py` 顶层 import SpatialToolkit → scanpy
- 解决：测试中用 `importlib.util.spec_from_file_location` 直接加载 benchmark 模块

### R3: numpy 版本冲突
- conda base env 有多个包 (numba, matplotlib, scipy, h5py) 编译于 numpy 1.x
- pip install scanpy 拉入 numpy 2.x，导致二进制不兼容
- 解决：`pip install "numpy==2.0.2" scanpy squidpy numba scipy h5py matplotlib --force-reinstall`
- 然后 `pip install datashader>=0.16 --no-deps` 修复 dask API 变化问题
- 还需安装 `leidenalg` 和 `instructor`

### R3: Jupyter kernel 找不到 spatial_explorer
- legacy executor 的 `start_persistent_kernel()` 启动的 IPython kernel 不继承主进程的 sys.path
- Agent 生成的代码含 `from spatial_explorer import SpatialToolkit`，但 kernel 不知道在哪
- 解决：修改 `cellvoyager/execution/legacy.py` 的 setup cell，添加 sys.path 注入
  - 从 `self.prompt_dir` 推导 `src/` 和 `vendored/` 的绝对路径

### R3: DeepResearch 始终返回空
- `deepresearch.py` 使用 `openai.OpenAI(api_key=...)` 直接调用 `o4-mini-deep-research`
- 我们的 API key 是 Anthropic proxy 的，不能调用 OpenAI 模型
- 影响：hypothesis_generator 没有 DeepResearch 背景，但能正常工作
- 决策：暂不修复，Phase R3 聚焦 full execution 能力验证

### R3: 稀疏矩阵 → matplotlib 散点图错误
- Agent 生成的代码用 `adata[:, gene].X` 作为 scatter plot 的颜色参数
- 但 `.X` 是 scipy sparse matrix，matplotlib 不接受
- 需要 `.toarray().flatten()` 转换
- Agent 尝试修复 3 次失败后跳过该步骤，继续后续分析
- 稳定性测试结果：5 code cells, 5 images, 1 error, 2.0MB notebook

### R3: `NameError: name 'python' is not defined`（系统性问题）
- LLM 生成代码时偶尔在第一行包含 `python\n`（Markdown 代码块标记泄漏到代码中）
- 这会导致 `NameError: name 'python' is not defined`
- 影响 16/25 notebooks（64%），但多数仅 1 个 cell 受影响
- Agent 的自修复机制能在后续 iteration 中绕过此问题

### R3: `sq.pl.spatial_scatter` show kwarg 不兼容
- squidpy 绘图 API 变更，`show` 参数不被 matplotlib `PathCollection.set()` 接受
- Agent 尝试 3 次修复后放弃，转向替代绘图方案

### R3: `CoordType 'visium' invalid`
- squidpy API 变更，`CoordType.VISIUM` 不再有效（只接受 `grid`/`generic`）
- Agent 尝试修复失败后跳过，改用直接绘图

## Phase R3 Full Execution 批量测试结果

### 运行概览
| 数据集 | Run | 分析数 | GOOD | CHECK | 总大小 |
|--------|-----|:------:|:----:|:-----:|-------:|
| lymph_node | run1 | 3 | 2 | 1 | 7.1M |
| lymph_node | run2 | 3 | 2 | 1 | 10.4M |
| breast_cancer | run1 | 3 | 3 | 0 | 12.7M |
| breast_cancer | run2 | 3 | 2 | 1 | 18.2M |
| mouse_brain | run1 | 3 | 2 | 1 | 8.6M |
| mouse_brain | run2 | 3 | 2 | 1 | 6.7M |
| squidpy_brain | run1 | 3 | 2 | 1 | 5.9M |
| squidpy_brain | run2 | 3 | 2 | 1 | 7.1M |
| **合计** | **8 runs** | **24** | **17** | **7** | **76.7M** |
| + stability_test | — | 1 | 1 | 0 | 1.9M |
| **总计** | | **25** | **18** | **7** | **78.6M** |

### 质量统计
- **GOOD 率**: 18/25 = 72%（有图，错误 ≤1）
- **总代码 cells**: 122（平均 4.9/notebook）
- **总图片**: 131（平均 5.2/notebook）
- **总错误**: 24（平均 1.0/notebook）
- **最大单 notebook**: breast_cancer_run2_a1 (16.3M, 10 images, 0 errors)
- **最小实质 notebook**: mouse_brain_run1_a2 (8.5K, 0 images — 仅 2 code cells)

### CHECK notebooks 分析
| Notebook | Images | Errors | Size | 主因 |
|----------|:------:|:------:|-----:|------|
| lymph_node_run1_a2 | 3 | 2 | 0.5M | python 标记泄漏 ×2 |
| lymph_node_run2_a2 | 2 | 2 | 0.2M | python 标记泄漏 ×2 |
| breast_cancer_run2_a2 | 2 | 3 | 0.4M | python 标记泄漏 ×3 |
| mouse_brain_run1_a2 | 0 | 1 | 8.5K | 几乎空，hypothesis generation 后 execution 全失败 |
| mouse_brain_run2_a2 | 2 | 2 | 1.1M | python 标记泄漏 ×2 |
| squidpy_brain_run1_a1 | 4 | 2 | 1.3M | python 标记泄漏 ×2 |
| squidpy_brain_run2_a2 | 1 | 2 | 1.8M | python 标记泄漏 ×2 |

**模式**: 7 个 CHECK 中 6 个由 `python` 标记泄漏导致（LLM 系统性问题），5/7 是 analysis_2。

### 假设驱动分析类型分布
| 类型 | 计数 | 描述 |
|------|:----:|------|
| SVG / 空间自相关 | 9 | Moran's I 空间变量基因检测，通常作为 analysis_1 |
| 配体-受体 / 细胞通信 | 6 | Leiden cluster 间的空间交互分析 |
| 区域 / 域结构 | 6 | 脑区或组织区域特异性转录特征 |
| 细胞周期 / 通路 | 4 | 增殖活性、肿瘤微环境评分 |

### R3 决策记录
**结论**: Phase R3 通过验收。
- 25 notebooks ≥ 24 目标 ✓
- 4 datasets covered ≥ 4 目标 ✓
- 72% GOOD 率（首次批量运行，可接受）
- Agent 能自主生成假设、执行代码、处理错误、生成可视化
- 主要质量问题（python 标记泄漏）是 LLM 输出格式问题，非 Agent 架构问题

## Phase R6 DLPFC 闭环评估结果

### DLPFC 数据集
| Slice | Spots | Genes | 层注释 |
|-------|------:|------:|--------|
| 151673 | 3,639 | 33,538 | L1-L6+WM |
| 151507 | 4,226 | 33,538 | L1-L6+WM |

### Agent 运行结果
| Run | Notebooks | GOOD | Images | Errors |
|-----|:---------:|:----:|:------:|:------:|
| 151673_run1 | 2 | 2 | 11 | 0 |
| 151673_run2 | 3 | 3 | 15 | 1 |
| 151507_run1 | 3 | 3 | 12 | 1 |
| **合计** | **8** | **8** | **38** | **2** |

151673_run1 analysis 3 因图片超过 8000px（VLM 限制）跳过。

### 闭环评估结果

**严格匹配（exact semantic match）**: 13/40 Agent findings matched GT, covering **3/10 GT findings**

| GT ID | 覆盖 | 描述 |
|-------|:----:|------|
| F1 | ✅ (11x) | MOBP/MBP 白质标记基因 — Agent 在 6/8 notebooks 中均发现 |
| F2 | ✅ (1x) | PCP4 L5 层特异性标记 — Agent 发现 PCP4 Moran's I=0.300 |
| F3 | ❌ | AQP4/TRABD2A/HPCAL1/KRT17 新层特异基因 |
| F4 | ❌ | SpatialDE 鉴定 521-2217 SVGs |
| F5 | ❌ | 零细胞体 spots 的 neuropil 表达（需 snRNA-seq 验证） |
| F6 | ❌ | ASD 风险基因层特异性富集（需 SFARI 数据库） |
| F7 | ❌ | SCZD/BPD GWAS 变异层富集（需 GWAS summary stats） |
| F8 | ❌ | snRNA-seq 细胞类型空间注册（需配对 scRNA-seq） |
| F9 | ❌ | 空间坐标改善聚类（需 BayesSpace 等专用方法） |
| F10 | ✅ (1x) | PC1 分离灰白质，PC2 关联层位 |

**宽松匹配（partial semantic match）**: 额外覆盖 **3 个 GT findings**

| GT ID | Agent 发现 | 匹配类型 |
|-------|-----------|---------|
| F3 | AQP4 空间自相关 (Moran's I=0.162) | PARTIAL — 发现了 AQP4 但未提 L1 特异性 |
| F4 | 4,747/9,317 基因 (50.9%) 空间相关 | PARTIAL — 发现了广泛 SVGs 但用不同方法 |
| F9 | 所有 7 层都有显著空间自富集 | PARTIAL — 证实了空间组织但用不同分析 |

**最终**: 严格 3/10, 宽松 **6/10** GT 覆盖

### 未覆盖 GT 分析

| GT | 原因 |
|----|------|
| F5 (neuropil) | 需要零细胞体 spots 的标注数据 + snRNA-seq synaptosome 验证 |
| F6 (ASD 基因) | 需要 SFARI 基因列表 + Fisher exact test |
| F7 (GWAS) | 需要 MAGMA/LDSC + GWAS summary statistics |
| F8 (scRNA-seq 注册) | 需要配对 snRNA-seq 数据 |

**这 4 个 GT 超出了 Visium-only Agent 的能力边界**——它们需要外部数据库或多模态整合。

### R6 关键发现示例

1. **MBP 白质标记（匹配 F1）**: MBP shows the strongest spatial autocorrelation (Moran's I=0.833) among all tested marker genes, with exclusive expression in white matter spots.

2. **PCP4 L5 特异性（匹配 F2）**: PCP4 shows substantially higher spatial autocorrelation (Moran's I=0.300) compared to markers for adjacent layers L4 and L6.

3. **AQP4 空间组织（部分匹配 F3）**: AQP4 (Moran's I=0.162, p=0.0) shows significant spatial clustering, indicating astrocytes form a spatially coherent compartment.

4. **广泛 SVGs（部分匹配 F4）**: 4,747/9,317 tested genes (50.9%) reach significance for spatial depth correlation, demonstrating over half of expressed genes show spatial patterning.

5. **层级空间自富集（部分匹配 F9）**: All 7 cortical layers show statistically significant positive intra-layer spatial self-enrichment (all z-scores > 0, all p < 0.01).
