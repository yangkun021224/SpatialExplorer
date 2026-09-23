# 流程整合进度（2026-09-23 起）

**目标**（用户 2026-09-23）：先把项目整理到流程健壮、没有问题——已有工具接入对应工具池、
每个数据集跑通、整体流程跑通。**不跑全量**（项目还没稳定），指标优化放到流程通了之后。
长时间任务，自主推进。

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| 0 | 数据路径修复：代码里的旧路径改到新布局；SDD 各基准登记表改到重新解包的位置 | ✅ |
| 1 | 基准数据集登记：`function_benchmark_registry.py`，90 条（细胞通讯 7 / 反卷积 32 / SVG 50 / 细胞类型 1） | ✅ |
| 2 | 数据集冒烟：`scripts/smoke_benchmark_datasets.py`，104/104 经 `_load_data` 读入、真值与参考对上 | ✅（见问题 9：清单曾过期，已重跑） |
| 3 | 简单流程测试：`scripts/simple_flow_test.py`（预注册 `prereg/simple_flow_test_20260923.md`） | ✅ |
| A | 工具接入矩阵：`scripts/verify_tool_matrix.py`，每个工具在真实模板路径上跑一次（轻量） | ✅ 见下表 |
| B | 工具池对齐：矩阵里通过、但不在选择池的候选工具补进 `selection_policy` | 非 SDD 已做；SDD 见决策 2 |
| C | 每个数据集跑通：`scripts/verify_dataset_matrix.py`，104 个基准 × 默认工具 × 流水线自己的打分钩子 | ✅ 104/104 跑通并打出分，见下 |
| D | 整体流程：`run_agent --core8-pipeline` 在代表性数据集上端到端（预注册 `prereg/core8_e2e_20260923.md`） | ✅ D1–D4 全部通过 |
| F | 全量运行（预注册 `prereg/full_runs_20260923.md`；用户 2026-09-23 授权"你认为项目可以全量跑的时候，就全量跑"）：`--fidelity benchmark` 走与 `run_agent --benchmark` 同一份代码，串行、带内存保护；顺序 细胞通讯 9 → 反卷积 32 → SVG 50 → 细胞类型 1。就绪条件（D1–D4 通过、全量单测 2407 / 35 / 0、预注册入库）于 2026-09-23 13:4x 满足后开跑 | 进行中 |
| E | 单元测试：68 个既有失败已处理完——修代码 / 路径约 40 个，依赖已清理历史产物的 26 个改为带原因跳过；全量 2387 通过 / 35 跳过 / 0 失败；本轮打分器、反卷积命名、保真条目、全量入口改完后复跑：2403 通过 / 35 跳过 / 0 失败 | ✅（见问题 10） |

## A 阶段结果：工具接入矩阵（轻量配置、真实模板路径）

每个工具用该功能的一个小型冻结基准，按智能体直接模板的方式执行（环境变量选工具），
PASS = 适配器产出结果且没有触发兜底。SDD 用 `scripts/matrix_cell.py`（与 SDD 评测同一路径），
独立 conda 环境里的工具用该环境的解释器，接入检查只跑一次重启。

| 功能 | 数据集 | 通过 | 未通过 |
|---|---|---:|---|
| 质控 | dlpfc151673_visium | 6/6 | — |
| SVG | svg_06（小鼠嗅球） | 9 | gpcounts 超时（>2400 s） |
| 反卷积 | deconv_sb_dataset14 | 16/16 | — |
| 细胞类型注释 | celltype_merfish_hypothalamic | 12/12 | — |
| 细胞通讯 | ipmn_lg1_cci | 8/9 | spatalk（见问题 6） |
| 通路富集 | dlpfc151673_visium | 7 | — |
| 基因调控网络 | dlpfc151673_visium | 8 | — |
| 空间域识别 | dlpfc151673_visium | 20/24 | nicheformer（缺预训练权重）、spado（需反卷积输入）、graphst_with_paste（需 ≥2 张切片）、spatialpca（单次重启 >30 分钟） |

逐工具明细：`outputs/tool_matrix_20260923/SUMMARY.md`（不入库）。

## C 阶段结果：逐数据集跑通（默认工具、轻量配置、流水线打分钩子）

| 功能 | 数据集 | 默认工具 | 结果（轻量，不可引用） |
|---|---:|---|---|
| SVG | 50 | SPARK-X | Kendall 中位数 0.90；与论文 SPARK-X 逐数据集差值中位数 0.000、最大 ±0.004（47/50 覆盖全部基因） |
| 反卷积 | 32 | SpatialDWLS | PCC 中位数 0.70（论文同方法 0.82）；偏低集中在细胞类型多的数据集（128 / 54 类），轻量配置只取 120 个 spot、600 个参考细胞 |
| 空间域识别 | 12（DLPFC-12） | GraphST（单次重启） | ARI 0.43–0.68 |
| 细胞通讯 | 9 | SpaCCI | 打分器与论文对齐后 9 个中 8 个 F1 为 0（原口径 0.19–0.91 作废）：轻量运行里显著基因占被评估基因的 70–100%，按论文的富集口径几乎富集不出通路。见下文"细胞通讯打分器与论文对齐" |
| 细胞类型 | 1（6.4 万细胞） | STAMapper | 在工具实际标注的细胞上准确率 0.46，覆盖率 15%（轻量抽样） |

明细：`outputs/dataset_matrix_20260923/SUMMARY.md`（不入库）。

## D 阶段结果：core8 整体流程端到端（预注册 `prereg/core8_e2e_20260923.md`）

| 运行 | 门控 | 执行的功能 | 判准 D1–D4 | 备注 |
|---|---|---|---|---|
| D1 `dlpfc151673_visium` | 就绪 5 / 代理 1 / 挡下 2 | 质控、空间域识别、SVG、通路、细胞通讯、GRN | ✅✅✅✅ | 57 分钟；细胞类型与反卷积因无参考被挡下（报告写明原因）；各步输出无兜底；打分记录 4 条：SDD 共识 ARI 0.596（靶 0.55）、NMI 0.724（靶 0.643）、SVG 下游 ARI 0.489、CCI 通路 F1 0.548（旧口径，作废；对齐后为 0，被评估的 144 个基因全部出现在显著对里）。SDD 推导池仍是 graphst/stagate/banksy/novae（契约未动） |

| D2 `deconv_sb_dataset14` | 就绪 4 / 代理 1 / 挡下 3 | 质控、细胞类型注释、反卷积、通路、GRN | ✅✅✅✅ | 15 分钟；模拟 spot 没有空间坐标，空间域识别 / SVG / 细胞通讯被挡下并写明原因；通路因无 SVG 排序改用标记基因富集（原因明确）；SpatialDWLS 全部 1000 个 spot：PCC 0.912 / SSIM 0.896 / RMSE 0.098 / JSD 0.169，论文同方法 0.926 / 0.905 / 0.093 / 0.159 |

| D3 `celltype_merfish_hypothalamic` | 就绪 7 / 代理 1 / 挡下 0 | 全部 8 个功能 | ✅✅✅✅ | 1 小时 42 分（2 万细胞、Tier-1 配置）；空间域识别 29 分钟（banksy + novae 共识），STAMapper 5 成员集成 26 分钟（其独立环境只有 CPU 版 torch），SpatialDWLS 22 分钟；唯一兜底是质控 scrublet（面板 160 个基因 < 最低 200，原因写在日志）；打分 4 条：细胞类型准确率 0.872、SVG 下游 ARI 0.625；SDD 的 ARI 0.096 是对细胞类型真值算的，没有空间域含义，报告也没配靶值。运行中大模型接口返回过一次 502，程序自带的故障切换重试成功，未做任何网络干预 |
| D4 `mosta_e105_cci` | 就绪 5 / 代理 1 / 挡下 2 | 质控、空间域识别、SVG、通路、细胞通讯、GRN | ✅✅✅✅ | 第三次运行通过（1 小时 14 分；前两次因 SDD 内存累积按 PID 停下，见"这一轮修掉的问题"）。8494 个 bin、Tier-1 配置；SDD 46 分钟，4 个工具 + 共识都产出、秩否决都通过，内核峰值 26.7 GB，全程系统峰值 32 GB（修复前 57.6 GB 以上）；细胞类型 / 反卷积因无参考被挡下；无兜底；打分 3 条：SDD ARI 0.366 / NMI 0.617（对 MOSTA 注释）、SVG 下游 ARI 0.52。SpaCCI 在全部 8494 个 bin 上检验 4872 行、显著 935 行，但只涉及 45 个配受体基因且全部显著——这正是把背景改为方法候选集合的依据（`prereg/cci_evaluated_set_20260923.md`）；本次适配器早于该改动，没有候选文件，按规则不补分 |
D1 发现并修掉一个出图 bug：`generate_svg_spatial_grid` 成功路径没有 `return`，图画出来了却返回 `None`，
报告里记成 "svg=0"（补回返回值并加测试）。
D2 首次运行暴露两个流程问题，修好后按同一配置重跑：
- 数据分析智能体遇到"根本没有坐标"时准备让 LLM 写修复代码，而修复提示里没有禁止编造——唯一可能的"修复"就是造坐标。
  现在调用 LLM 前先判断有没有真实来源，没有就如实报告、交给门控；提示里也写明不得编造。
- 登记表数据集没有 `data_path`，空路径被解析成整个仓库根目录，智能体把整个项目当成"数据集文件"。现改用 h5ad 所在目录。
运行报告的论文靶值原先只接了 SDD；现在 SVG 模拟集与 SpatialBenchmarking 反卷积也带上各自论文最优方法的值
（`run_agent._benchmark_targets_for_dataset`，只用于打分标注，不参与选择）。

## 细胞通讯打分器与论文对齐（预注册 `prereg/cci_scorer_alignment_20260923.md`、`prereg/cci_enrichment_alignment_20260923.md`）

打分器与 Benchmarking-CCI（Ku et al., GB 2026）有四处不一致，按两份预注册先定规则、后打分：

1. **IPMN 真值没分等级**：Table S1 分三节（低级别 3 条、高级别 8 条、相关癌 7 条），原先合成一张 18 行的表给三个样本共用。
   现按节拆成三份，LG1 / HG1 / PDAC3 各用本级别的一份。
2. **误报只在表内阴性行里数**：S1 没有阴性行，IPMN 的精确率恒为 1；而且富集出、表里没列的通路在打分前就被丢掉了。
   现按论文公式 (1)，预测出、没有文献支持的通路都算误报（含表外的）；表中标 Unknown / Not Directly 的两边都不计。
3. **富集输入不对**：用的是适配器输出表的前 50 行，显著的不足 50 行时用不显著的补齐（xenium5k_lung 混进 23 行不显著的）；
   高保真配置不截断时则把全部行（D1：6111 行，3538 行不显著）都当成预测。现用方法判为显著的全部配受体对。
4. **富集背景不对**：论文的背景是"该方法在该数据集上评估过的全部配体、受体基因"，原先用的是 2 万个基因的全基因组背景，
   几乎所有信号通路都显著（IPMN LG1 富集出 87 条）。另外 CellChat 库的受体复合体名（`TGFbR1_R2`）被拆成了假基因名，
   现改用 `*.symbol` 列。拿不到被评估集合的方法（目前是 SpatialDM）不出分，不退回全基因组背景。

同一批存档产物重打分（`outputs/dataset_matrix_20260923/cci_rescore_align2_20260923.json`，不入库）。
前两列作废；第三列是现行口径。

| 运行 | 原口径 | 第一次对齐（1–2） | 现行（1–4）F1 | 显著基因 / 被评估基因 | 富集通路数 | 论文 SpaCCI |
|---|---:|---:|---:|---:|---:|---:|
| dlpfc151507 | 0.500 | 0.422 | 0 | 77 / 92 | 0 | 0.49 |
| dlpfc151508 | 0.435 | 0.400 | 0 | 51 / 59 | 0 | 0.49 |
| dlpfc151509 | 0.356 | 0.291 | 0 | 79 / 94 | 0 | 0.49 |
| dlpfc151510 | 0.400 | 0.321 | 0 | 66 / 85 | 0 | 0.50 |
| ipmn_lg1 | 0.909 | 0.044 | 0 | 86 / 108 | 0 | 0.57 |
| ipmn_hg1 | 0.800 | 0.194 | 0 | 64 / 120 | 1（表外，误报） | 0.82 |
| ipmn_pdac3 | 0.500 | 0.093 | 0 | 191 / 211 | 0 | 0.88 |
| mosta_e105 | 0.460 | 0.436 | 0 | 51 / 51 | 0 | 0.52 |
| xenium5k_lung | 0.194 | 0.197 | 0.035 | 17 / 29 | 1（命中） | 0.61 |
| D1 dlpfc151673 | 0.548 | 0.466 | 0 | 144 / 144 | 0 | — |

**结论**：打分器现在按论文口径计算。轻量运行（160 个细胞、2000 个基因、CellPhoneDB）里，SpaCCI 把大部分被检验的配受体对
判为显著，显著基因占被评估基因的 70–100%，没有通路能相对背景富集，F1 几乎全为 0。这与预注册里写下的预期一致，照记，不回改规则。
光放开规模并不够：D1 走高保真配置（3611 个 spot、1 万个基因），被评估的 144 个基因同样全部出现在显著对里。
与论文剩下的差异是配受体库（论文 CellChat，我们 CellPhoneDB）、显著性口径（论文校正 p），以及"被评估集合"取方法实际检验的配对
还是取数据集里有表达的整个配受体库——这些留到优化阶段另立预注册处理。在那之前 CCI 分数只用来确认流程跑通。

### SpaCCI 改用论文的 native-DB 配置（预注册 `prereg/cci_spacci_native_config_20260923.md`）

论文的基线是 native-DB 结果，SpaCCI 那一段写明用 CellChat 库，官方教程取校正 p 判显著。原默认是 CellPhoneDB + 原始 p
（代码注释称"与 IPMN 基准一致"，与原文不符）。改为 CellChat + 校正 p 后，按同一轻量配置重跑 C 阶段 9 个数据集
（`outputs/dataset_matrix_20260923_cci_native/`，不入库）：**9 个全部跑通，F1 全为 0**。

| 数据集 | 显著对 / 被评估对 | 显著基因 / 被评估基因 | 富集通路 |
|---|---:|---:|---:|
| dlpfc151507–151510 | 8–29 / 33–96 | 10–22 / 14–27 | 0 |
| ipmn_hg1 / lg1 / pdac3 | 54 / 305、95 / 657、124 / 600 | 41 / 64、66 / 81、110 / 125 | 0 |
| mosta_e105 | 394 / 4237 | 51 / 51 | 0 |
| xenium5k_lung | 9 / 82 | 2 / 7 | 0 |

轻量配置（160 个细胞、2000 个基因）下被评估的配受体基因只有 7–125 个，富集检验没有检出力，无论用哪个库。
配置改动保留（它由原文决定）；**细胞通讯的通路 F1 要到全量阶段才有意义**，现阶段只用来确认流程跑通。

## 这一轮修掉的问题（都在真实路径上复验过）

| 工具 / 模块 | 现象 | 原因与修正 |
|---|---|---|
| Berglund（反卷积） | 可执行文件不存在 → 兜底 | `scripts/build_berglund_std.sh` 从 vendored 源码构建，Boost 用本机包缓存里的 conda-forge boost-cpp（系统 Boost 只有头文件），非系统库打包进 `install/lib`；适配器默认指向它 |
| nnSVG | docker 守护进程未运行 → 兜底 | 本机 R 能加载 nnSVG 时直接用 Rscript（不启动 dockerd：它会改 iptables，违反网络规则） |
| scGCO | `No module named scGCO_source` | vendored 源码目录加进 `sys.path` |
| SpatialDWLS | 二次规划无解 | 参考与 spot 都先做文库大小归一化（与 Giotto 相同） |
| RCTD（反卷积 / 注释） | 4 核时 PSOCK worker 间歇性崩溃，主进程报错或挂死 | 默认单核（3 次 4 核运行 2 次失败；单核在有界配置下反而更快，33 s vs 42 s） |
| CellBender | `KeyError: 'output_csv'` | QC 模板兼容 CellBender 的 `metrics_csv` |
| BayesSpace / PRECAST / SpatialPCA | 每次重启都失败 | runner 调的是系统 R 4.6，库却是 r_spatial 的 R 4.3 构建（符号不兼容）→ 改用 r_spatial 自己的 Rscript |
| CellOracle | 分析环境没有 celloracle | 导入失败时在 celloracle_env 的解释器里重跑同一函数 |
| CellOracle / SCRIPro | 人类数据用了小鼠资源，TF 重叠为 0 | 按基因名推断物种（DataScout 同一启发式）：人类用 hg38 base GRN / SCRIPro `hg38` |
| STAligner | `ndarray has no attribute toarray` | 调 `Cal_Spatial_Net` 前把稠密 X 转成 CSR |
| 独立环境里用 rpy2 的 runner | 直接用 `<env>/bin/python` 调时 rpy2 嵌入环境自带 R 4.3，却读系统 R 4.6 的库，mclust 挂死 | `_common.py`：环境自带 R 时设 `R_HOME` 指向它 |
| **R 端写 CSV 的全部适配器** | 反卷积 dataset4 的 PCC = −0.16（论文 0.87） | 细胞类型名 "NK,NKT and T cells" 含逗号，`write.csv(quote = FALSE)` 让表头多出一列、整体错位。16 处全部改回默认引号；dataset4 复跑 PCC 0.80。守卫测试 `tests/test_r_csv_quoting.py` |
| 细胞通讯物种 | 小鼠 MOSTA 用了人类 CellPhoneDB：0 条互作，F1 0 | 没有 DataScout 猜测时按基因名推断物种（SpaCCI / CellChat / SpatialDM）；复跑 F1 0.46 |
| 细胞类型打分钩子 | 6.4 万细胞的轻量运行准确率 0.07 | 模板把没抽到的细胞填成 `unassigned`，钩子当成错误预测；改为只在适配器实际标注的细胞上计分并报告覆盖率（工具自己判的 `unassigned` 仍算错），另给全部细胞的严格准确率 |
| 工具矩阵 harness | 细胞类型钩子读不到预测列 | 真实流水线每步后有持久化单元写回 ADATA_PATH，worker 补上同样的写回 |
| **SDD 步骤的内存累积**（D4 首跑） | `mosta_e105_cci`（8494 × 22385，稠密 X）跑到第三个 SDD 工具时内核占到 57.6 GB（本机 62 GB），系统可用内存一度为 0；为保护机器按 PID 停掉 | 各工具模板在模块级建的副本（GraphST 的 `adata_gst` / `_gst_base` / `_ag`、runner 工具的 `_ad`、Novae 的 `model`）跨阶梯级、跨工具一直留着；单独测 BANKSY 每次重启峰值约 21 GB、之间不累积。修法只管内存不碰计算：每级结束删掉这些临时变量并 `gc.collect()` + `malloc_trim`，每次重启结束先释放副本再复制下一份。行为测试 + 变异检查；DLPFC 151673 上 BANKSY、GraphST 各 2 次重启，新旧模板的最终标签和每次重启的分区逐一相同（SDD 契约不受影响）。**第一次修复不够**：D4 重跑时 GraphST 阶段仍每 30 秒涨 2 GB，再次在 45 GB 时按 PID 停下。tracemalloc 查到每次 GraphST 重启返回的 AnnData 在模板丢掉名字后仍可达（经 `obsm['feat']` 的 anndata 视图环被外部持有），它的 n×n 邻接 / 邻居图 / 距离矩阵和 X 副本每次约 1.7 GB 留在内存。改为拿到标签后把这份副本的 `obsm` / `layers` / `X` 清空（runner 工具同样处理）：MOSTA 上 3 次重启后存活内存 6.87 → 0.35 GB（GraphST），BANKSY 2 次重启后 0.36 GB；DLPFC 上两者 3 次重启新旧标签与分区仍逐一相同 |

## 新增的打分钩子（C 阶段需要，流水线跑完后自动调用）

`core8_figures.enrich_outputs_with_figures` 原先对两类模拟基准没有钩子：

- `compute_svg_simulation_metric`：`var['spatial_var']`（21 级，>0 为阳性）+ 各工具自己的统计量，
  官方 Kendall（逐基础基因再平均）与 auPRC。与 `simple_flow_test` 的独立实现逐位一致
  （svg_06 SPARK-X：Kendall 0.9549、auPRC 0.9943）。
- `compute_spatialbenchmarking_deconv_metric`：`uns['density']` + 官方 `compare_results`
  （PCC / SSIM / RMSE / JSD，按细胞类型平均）。官方打分移进 `deconvolution_metrics.py`，
  与原实现数值一致。

## 决策记录

1. 评测类运行一律经 `run_agent --benchmark` 的环境设置与保真解析、按 `analyst_agent` 直接模板的参数调用适配器
   （教训：第一轮绕过保真层，Tangram 只跑了 20 轮）。当前阶段只跑轻量配置（用户要求）。
2. **SDD 工具池不扩**：`prereg/pool_expansion.md` 记载 2026-09-16 用户已叫停 SDD 扩池
   （"保持与既定 SDD 契约一致的口径"，对外口径只有 `SDD_DLPFC12_FINAL.md`）。
   本轮只让 runner 能跑（矩阵验证），**不动** `_TOOL_COST_SECONDS` 与推导池，0.4502 仍可复现。
   这与"已有工具接入工具池"的新要求有张力，是否重开 SDD 扩池需要用户决定。
3. 非 SDD 功能：矩阵通过的候选（SVG spatialde2、GRN scing、通路 decoupler_activity）加入
   `RUNNER_SUPPORTED_TOOLS`，先验低于各功能现有最低值——默认选择不变，只是可被选中。
4. 不启动 docker 守护进程、不排查本机回环 socket（网络规则）；依赖 PSOCK 的 R 并行一律改为单核。

## 已发现、待处理的问题

1. ~~细胞通讯打分器对 IPMN 恒给精确率 1.0~~ **已修**（见"细胞通讯打分器与论文对齐"，四处不一致按两份预注册修正）。
   遗留：轻量运行的通路 F1 几乎全为 0，没有信息量；要有意义的分数需在保真层对齐 SpaCCI 的论文配置
   （CellChat 库、校正 p、全部 spot）。SpatialDM 适配器不输出方法自身的显著性判定，暂不出分。
2. **RCTD 用于 MERFISH 下丘脑**：查询数据是归一化非整数值，按论文质控阈值找不到差异基因。部署配置能跑。
3. **SVG 适配器整组删掉 `mt-` 基础基因**：svg_06 的 1050 个基因只打分 861 个（9 个基础基因 × 21 级）。
4. **反卷积 Tangram**：真实路径（1000 轮）PCC 0.846，论文 0.898。
5. ~~Berglund / STdeconvolve 输出的是无名隐因子~~ **已修**：按 STdeconvolve 教程的做法，把每个主题 / 因子的基因谱
   （STdeconvolve 的 beta、std-poisson 的基因贡献矩阵）与参考各细胞类型的平均表达谱做 Pearson 相关，取最相关的类型命名，
   同名的比例相加；相关矩阵和映射写进结果。dataset14 真实路径：STdeconvolve 的 4 个主题对上 4 种胰腺细胞
   （相关 0.72 / 0.96 / 1.00 / 0.24），PCC 0.62；Berglund 的 3 个因子都最像 A 细胞（0.77–0.83），PCC 为 NaN（预测列是常数）。
   保真表补了条目（都对照过源码）：STdeconvolve 按教程 K = 2–9、perc.filt = 0.05（Tier-1，按规模门控）；
   Berglund 按 `std` 源码默认 20 个因子、2000 次迭代（Tier-2，只在 `--benchmark` 复现路径启用——吉布斯采样要数小时）。
   遗留：部署路径上 Berglund 仍是 10 次迭代 / 3 个因子，因子分不开；主题 / 因子数小于细胞类型数时，没对上的类型比例为 0。
6. **SpaTalk 很慢**：160 个细胞、5 种类型的最小有界配置下 `dec_cci_all` 每个细胞类型对约 3–4 分钟，
   一次约 1 小时以上；置换次数从 1000 降到 100 **不变快**，瓶颈在逐配对计算。超时后流水线正常回退。
7. **SpatialPCA / BASS / BayesSpace 耗时长**（单次重启 10–30 分钟），GPcounts 超过 40 分钟。
8. **轻量配置下的分数不可引用**：SVG 只对排过序的基因打分；反卷积默认只取 120 个 spot、600 个参考细胞、
   300 个基因（细胞类型多的数据集明显偏低，如 dataset1 的 128 类）；SDD 只跑一次重启。
9. **冒烟结果曾经过期**：SVG 检查逻辑修正后 `benchmark_dataset_smoke.json` 没有重新生成（50 条仍是旧的 FAIL），
   C 阶段的 SVG 通道因此拿到 0 个数据集。已重跑（104/104），并让编排脚本在清单为空时直接报错。
10. **单元测试**（E 阶段）：68 个既有失败的处理——
    - 修代码或路径：leaderboard10 源清单与 15 个存档派生 JSON 里的 `data/` 路径改到重组后的位置（共 388 处，
      只改能唯一定位新位置的；`outputs/`、`docs/` 下被清理的历史产物一律保持缺失）；core5 试验清单走统一的
      `resolve_unpacked_rel`；CCI 真值表按新位置重新抽取；leaderboard9 审计不再把列名当文件检查；
      leaderboard10 审计把 `excluded_estimate_only`、`benchmark_unavailable_gt_unpublished` 也算作注意事项；
      STARmap 知识库条目；数据分析智能体测试隔离网络；过时字面量改为断言行为（或写明变化来源）。
    - 依赖已清理历史运行产物的 26 个测试：用 `tests/_artifacts.py` 的 `requires_artifacts(...)` 标注，
      缺产物时显式跳过并在原因里列出缺的路径，不会被当成通过。没有删任何证据条目。
