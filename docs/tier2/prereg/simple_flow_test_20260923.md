# 预注册：4 个功能的简单流程测试（2026-09-23）

**写于运行之前。** 本文写定时，下列任何一次运行都还没有做，也没有看过任何分数。

## 一、目的

数据集已全部接入（`scripts/smoke_benchmark_datasets.py`：104/104 能经 `run_agent._load_data` 读入，
真值与参考对得上）。这一步只回答一个问题：

> **数据 → 适配器 → 预测 → 与论文同口径打分 → 对照冻结靶值，这条链在每个功能上能不能走通？**

**不回答"我们比基线好不好"。** 那是流程通了之后的优化阶段，另行预注册。

## 二、做法

每个功能选一个小数据集，跑一个**本身就在论文基线名单里**的方法，
用论文官方代码的算法打分，把结果与**论文里同一方法在同一数据集上的数**并排列出。

| 功能 | 数据集 | 方法 | 打分口径（官方代码） | 对照的论文数 |
|---|---|---|---|---|
| SVG | `svg_06_10x_visium_mouse_olfactory_bulb` | SPARK-X、Moran's I | `eval_simulate_data/01、02`：auPRC 以 `spatial_var > 0` 为阳性；Kendall 按基础基因分组求相关再取均值 | Table S1/S2 中 SPARK-X、MoranI 在该数据集的值 |
| 反卷积 | 参考细胞最少的 1 个 SB 数据集（运行前按文件确定，见下） | Tangram | `BLAST_CelltypeDeconvolution.ipynb` 的 `compare_results`：逐细胞类型，预测截断 [0,1]、NaN→0 | Figure4 原始 CSV 中 Tangram 在该数据集各细胞类型的值 |
| 细胞类型注释 | `celltype_merfish_hypothalamic_full` | RCTD | 逐细胞准确率 | Fig 4a RCTD 67.3% |
| 细胞通讯 | `ipmn_lg1_cci` | SpaCCI | 项目现有 `score_cci_pathway_f1_via_kegg_enrichment`（KEGG 富集后对 Table S1 算通路 F1） | Fig 3B SpaCCI LG1 0.57 |

规模参数一律取 `run_agent.py --benchmark` 的全量设置（去掉冒烟默认的截断）。
反卷积数据集的选择规则：**参考细胞数最少者**（纯按文件大小定，不看任何结果）。

## 三、判定

**通过 = 该功能整条链跑完并产出与论文同口径的数字。** 数字高低不作为通过条件。

与论文同一方法的差距只作**诊断信息**：
- 差距小，说明适配器与打分器和论文一致；
- 差距大，先查适配器参数与打分实现（记忆：判据报错先疑判据），**不据此调参去贴论文数**。

## 四、红线

- 真值只用于打分，不参与任何选择或参数决定。
- 不挑数据集、不多跑取最好：每个功能按上表跑一次，结果原样记录。
- 结果写入 `outputs/simple_flow_test_20260923/`，并在本文后追加"结果"一节，不改动本节以上内容。

---

## 补充（2026-09-23，写于以下两项运行之前）

第一批运行后查明，智能体选择策略给出的**默认第一工具**与上表所选方法不同：

| 功能 | 默认第一（`selection_policy`） | 上表所测 |
|---|---|---|
| SVG | SPARK-X | SPARK-X |
| 细胞通讯 | SpaCCI | SpaCCI |
| 反卷积 | **SpatialDWLS**（模板的兜底分支，基准模式下全量现跑） | Tangram |
| 细胞类型注释 | **STAMapper** | RCTD |

为验证"智能体真实会走的默认路径"能否跑通，追加两项，**各跑一次**，数据集与打分口径同上表：

| 功能 | 数据集 | 方法 | 对照的论文数 |
|---|---|---|---|
| 反卷积 | SB_dataset14 | SpatialDWLS | Figure4 原始 CSV 中 SpatialDWLS 在该数据集的值 |
| 细胞类型注释 | `celltype_merfish_hypothalamic_full` | STAMapper | Fig 4a STAMapper 86.3% |

这不是"多跑几个取最好"：追加的是默认工具本身，结果无论高低都原样记录。
调用参数同样照抄 `analyst_agent` 直接模板，环境先经 `run_agent --benchmark` 的设置与保真解析。
