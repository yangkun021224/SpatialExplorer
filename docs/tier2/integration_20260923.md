# 流程整合进度（2026-09-23 起）

**目标**（用户 2026-09-23）：先把项目整理到流程健壮、没有问题——已有工具接入对应工具池、
每个数据集跑通、整体流程跑通。**不跑全量**（项目还没稳定），指标优化放到流程通了之后。
长时间任务，自主推进。

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| 0 | 数据路径修复：代码里的旧路径改到新布局；SDD 各基准登记表改到重新解包的位置 | ✅ |
| 1 | 基准数据集登记：`function_benchmark_registry.py`，90 条（细胞通讯 7 / 反卷积 32 / SVG 50 / 细胞类型 1） | ✅ |
| 2 | 数据集冒烟：`scripts/smoke_benchmark_datasets.py`，104/104 经 `_load_data` 读入、真值与参考对上 | ✅ |
| 3 | 简单流程测试：`scripts/simple_flow_test.py`（预注册 `prereg/simple_flow_test_20260923.md`） | ✅ 4 个功能链路都通，发现 4 个问题，见下 |
| A | 工具接入矩阵：79 个工具 × 8 个功能，轻量、真实适配器路径 | 进行中 |
| B | 工具池对齐：适配器 / 工具池登记 / 模板分支 / tools.json 四处一致 | 待做 |
| C | 每个数据集跑通：104 个基准数据集 × 默认工具（轻量）+ 打分钩子 | 待做 |
| D | 整体流程：`run_agent --core8-pipeline` 在代表性数据集上端到端 | 待做 |
| E | 单元测试：路径修复后 68 失败 / 2334 通过（修复前 94 / 2272） | 进行中 |

## 已发现、待处理的问题

1. **细胞通讯打分器对 IPMN 恒给精确率 1.0**：`score_pathway_f1` 只在真值表列出的通路里数误报，
   Table S1（IPMN）18 条全是阳性 → 误报永远为 0。SpaCCI LG1 算出 F1 0.91，论文 0.57。
   **修好前 IPMN 的 CCI 数字不可引用**；DLPFC / MOSTA / Xenium 的真值表有阴性，但表外预测同样不计。
2. **RCTD 用于 MERFISH 下丘脑**：查询数据是归一化非整数值（非计数），按论文质控阈值
   找不到差异基因、R 端报错。部署配置（阈值为 0）能跑。智能体对该数据默认用 STAMapper。
3. **Moran's I 与论文差距大**（Kendall 0.48 vs 0.75）；SVG 适配器会整组删掉 `mt-` 基础基因（9/50），
   基准评测时少 189 个基因。SPARK-X 与论文吻合（0.955 vs 0.951），打分器已验证。
4. **反卷积 Tangram**：走真实路径（1000 轮）PCC 0.846，论文 0.898；只用 20 轮时 0.316。

## 已做的修正

- `fidelity_resolver.py` 补三条 `--benchmark` 漏放开的上限：`CELLTYPE_MAX_REFERENCE_CELLS`、
  `RCTD_MAX_SPATIAL_CELLS`、`CCI_SPACCI_MAX_INTERACTIONS`（相关 15 个测试通过）。
- `core8_figures._CCI_TISSUE_TRUTH` 补 IPMN（S1）与 Xenium 5K（S4，键名 `xenium5k`）。
- `run_agent.py`：登记表自带参考数据的数据集，未给 `--reference-h5ad` 时回退到登记值。
- README 更正：SVG 真值是 21 级不是 0/1；反卷积 dataset16 用 `celltype_final` 无需对齐。

## 决策记录

- 评测类运行一律经 `run_agent --benchmark` 的环境设置与保真解析、按 `analyst_agent` 直接模板的参数调用适配器
  （教训：第一轮绕过保真层，Tangram 只跑了 20 轮）。
- 当前阶段只跑轻量配置（用户要求）。
