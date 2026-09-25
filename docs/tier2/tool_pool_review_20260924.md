# 工具池审查（2026-09-24）

用户问：各功能的工具池要不要扩充、要不要删掉效果差或很老的工具，只留主流和新的。本文逐功能给出去留建议。

**依据**有三类：
- 两份只读盘点：代码与现有产物；本地各基准的原始表。
- 近两年的外部评测，见文末链接。
- 本项目自己的运行记录。

**使用限制**：
- 空间域的外部评测也用 DLPFC，SVG、反卷积的论文均值就来自主表用的同一批数据集。这些数只能作为"是否主流、有没有人维护、跑得多快、实现对不对"的参考，**不能用来决定主表的工具池**，否则是泄漏（见第 1 节）。
- 通路、GRN、QC 三个功能本地没有任何多方法基准。
- STAMapper 和 CCI 这两篇基准是方法作者的自评，排名不中立。

## 0. 结论

1. **问题不在"工具太老"，而在"池子名义上很大，实际只跑第一名"。**
   - core8 每个功能只跑选中的第 1 个工具。GRN 例外，按顺序试 4 个。
   - QC、通路、SDD 的先验在运行时不起作用（盘点 §0）。
   - 所以真正要紧的是三件事：
     - 默认工具对不对；
     - 需要组合时，池里有没有强而互补的成员；
     - 名不副实的条目不会被选中。
2. **要删或要修的条目约 15 个。** 类型有：名不副实（跑的不是那个方法）、重复、功能不对口、被同组新版本取代、多个独立基准一致垫底。清单见各节。
3. **真正缺的新主流工具不多**：
   - SVG 的 nnSVG：已恢复，见 §3。
   - 注释：scANVI 已有；TACCO 可选。
   - QC：缺空间感知质控，建议加 SpotSweeper（Nat Methods 2025）。
   - 通讯：LIANA+ 可选。
4. **"老"本身不是删的理由。** SingleR（2019）、RCTD（2022）、Moran's I 至今仍是强基线。

## 1. 原则：部署池和主表评测池分开

| | 部署池（智能体面对新数据） | 主表评测池（O1 / O2 / O3） |
|---|---|---|
| 可以用的证据 | 一切外部证据：其它基准、年代、维护、速度，以及本项目运行中暴露的实现问题 | 只能用**不看真值**的理由：计算预算、同组新版本取代、实现不忠实（和基准脚本对不上） |
| 弱工具怎么办 | 直接移出候选，或降低先验 | 不删，交给留一选择自然淘汰。弱工具只花算力，很少被选中 |
| 何时定 | 随时，改了要重跑受影响的验证 | 必须在看任何集成分数之前写进预注册 |

例如：按 SVG 论文的均值把 SOMDE 从 O2 删掉，就等于用测试集的答案挑工具。O2 里 SOMDE 照跑，由 R3 的留一选择决定用不用它。

## 2. 反卷积：16 个适配器；部署默认 spatialdwls；跨工具集成可选

**外部证据**：
- SpatialBenchmarking，Nat Methods 2022，32 个模拟集（SB32）：
  - PCC 均值：Cell2location 0.836、RCTD 0.811、SpatialDWLS 0.787、STRIDE 0.785、Tangram 0.779、SPOTlight 0.770、DestVI 0.738、stereoscope 0.704、Seurat 0.683、DSTG 0.553。
  - JS 最好的是 SpatialDWLS 0.313。
  - RCTD 在 610 个细胞类型格里有 162 格没有输出，把这些格记 0 后 PCC 只有 0.740。
- Li H. et al., Nat Commun 2023（NC2023）：
  - 摘要推荐 CARD、Cell2location、Tangram，讨论部分加上 RCTD。
  - Visium 上 CARD 最好（0.760）。
  - SpatialDWLS 的原话是 "performed well with simulated datasets but poorly with all real-world datasets"，真实数据 PCC −0.027。
  - 模拟数据上垫底的是 SpiceMix 0.545、novoSpaRc、SpaOTsc、NMFreg；DSTG、SD2 的方差大。
- 2026 年的跨平台评测：SpatialDecon 与 cell2location 最稳。

| 处理 | 工具 | 理由 |
|---|---|---|
| 核心保留 | Cell2location、RCTD、CARD、Tangram | 两个以上独立基准都靠前；都是主流 |
| 保留，但**不宜作部署默认** | SpatialDWLS | 只在模拟数据上强，NC2023 所有真实数据都差 |
| 保留（次一档） | SpatialDecon、DestVI、stereoscope、STRIDE、SPOTlight | 中游。SPOTlight 本机版本（1.13）和基准用的 0.1.7 nsNMF 不同，已不入 O1 |
| 专用 | STdeconvolve（没有参考时用）、CytoSPACE（单细胞映射，不给比例） | 用途不同 |
| **移出候选** | SpiceMix | 输出的是未命名的潜因子，不是细胞类型比例；NC2023 模拟垫底 |
| **移出候选** | Berglund | 部署配置下三个因子分不开，dataset14 上 PCC 为 NaN |
| **移出候选** | DSTG、SD2 | SB32 四个指标都垫底（DSTG）；NC2023 靠后且方差大 |
| **移出候选** | NMFreg | 是用 sklearn 重写的教程算法，不是原包 |

**主表（O1）**：池子仍是预注册的 SB 五个工具。CARD 不在 SB 基准里，没法做逐工具复现检查，按 O1 的纳入标准进不来，本文**不建议**为了主表改标准。

**部署默认（需要你定）**：
- O1 若被采纳，部署默认按预注册改为集成。
- 若不采纳，建议依据外部证据改为 RCTD（CPU）或 Cell2location（有 GPU 时）。
- 改默认前要先写预注册再重跑，因为主表"智能体"一行来自默认工具。

## 3. SVG：10 个适配器；默认 SPARK-X；排名合并可选

**外部证据**：Li et al., Genome Biol 2025，14 个方法、50 个模拟集的 Kendall 均值。

| 方法 | Kendall |
|---|---|
| SPARK-X | 0.885 |
| SpatialDE2 | 0.812 |
| nnSVG | 0.800 |
| Moran's I | 0.780 |
| Spanve | 0.773 |
| SpatialDE | 0.710 |
| SpaGFT | 0.697 |
| GPcounts | 0.680 |
| SOMDE | 0.591 |
| scGCO | 0.521 |
| SPARK | 0.385 |
| SpaGCN | 0.080 |
| Sepal | 0.055 |
| BOOST-GP | 0.006 |

- 用 SVG 做下游聚类时，SpaGCN、scGCO、BOOST-GP、SOMDE、Sepal 都不如直接用 HVG。
- 论文推荐：综合用 SPARK-X，初筛用 Moran's I，为空间域识别服务用 Moran's I、SpatialDE2 或 nnSVG。

| 处理 | 工具 | 理由 |
|---|---|---|
| 核心保留 | SPARK-X（默认）、nnSVG、SpatialDE2、Moran's I、Spanve | 前五名，都是主流 |
| **移出部署候选** | SPARK | 被同组的 SPARK-X 取代：Kendall 0.385 → 0.885；2 万点要 266 GB 内存 |
| **移出部署候选** | SpatialDE | 被 SpatialDE2 取代；4 万点要 155 GB |
| **移出部署候选** | GPcounts | 在 A100 上仍要约 40 h；本机矩阵超时 |
| 降级（只作备选） | SOMDE、scGCO | 准确度低，下游不如 HVG。SPARK-X 本身就能以 0.25 GB 跑 4 万点，所以 SOMDE 作为"大数据快速备选"也已多余 |
| 可选新增 | SpaGFT（Nat Comput Sci 2024） | 论文综合排名第 2，auPRC 9 胜；Kendall 只有 0.697，对主表口径帮助有限 |

**今天为主表（O2）已做的两件事**。两件事的依据都是对照基准脚本，不是分数；预注册 05:47 条，另有更正条。
- **scGCO**：
  - 基准脚本 `identify_spatial_genes` 把基因分给多个进程并行；我们的适配器是单进程，比论文表 S3 慢几十倍（9 千点超过 3600 s，论文里 1 万点约 38 s）。
  - 改为按基因分给 8 个进程。测试核对了结果与单进程逐项相同；变异测试（丢掉一个分块）会让测试失败。
- **nnSVG 回到 O2 池**：
  - 当初排除它只因"本流程单核运行、必然超时"。
  - 现在按基准脚本改为 scran 文库因子 log2 归一化、`n_threads = 10`，和其他工具一样先做逐工具复现检查。
  - 它是论文第 3 名，也是 Bioconductor 的主流方法。

## 4. 空间域识别：24 个 runner；运行时池 4 个（GraphST、STAGATE、BANKSY、Novae）

**外部证据**（五个基准，证据等级不同）：
- 各基准一致偏强：
  - GraphST：限于 Visium。BST 的 DLPFC ARI 0.557、NAR 0.545，都排第 1。
  - BASS：泛化最好。BST 全集 NMI 第 1，SDMBench 两组都靠前，Canzar 真实数据第 1。
  - STAGATE：各基准中上，可扩展性最好。
- 第二梯队：ADEPT、SpatialPCA、SCAN-IT、CellCharter。
- 结论不一致：
  - BANKSY：BST、iSTBench 里是顶级，Canzar 的 DLPFC 只有 0.176。
  - DeepST：BST 的 DLPFC 最后，SDMBench 却是第 1。
- 偏弱：
  - conST：BST 全集 ARI 最低。
  - SEDR：BST 全集 0.231，Canzar 第 29/30。
  - SpaceFlow：Visium 上靠后，成像数据上尚可。
  - 非空间基线（Leiden、Louvain）。
- 规模：
  - BayesSpace、SCAN-IT、SPIRAL、MERINGUE 慢。
  - GraphST、CCST、DeepST 在大切片上内存不够。
  - BANKSY、STAGATE、CellCharter、MENDER、PRECAST 快。

**本项目运行中暴露的问题**：
- Novae 是零样本预训练模型，本地没有外部基准证据，在我们的 DLPFC 运行里 ARI 0.138，是池内最弱。
  - 注意：这是主表同一批数据，只能用于部署决策，不能用于主表。
- 我们的 stLearn runner 没有用图像特征，实际只是 PCA + k-means，名不副实。
- nicheformer 缺预训练权重，跑不起来。
- spado 需要反卷积比例作为输入。
- graphst_with_paste 需要至少 2 张切片；iSTBench 里它相对 GraphST 也没有增益。

| 处理 | 工具 |
|---|---|
| 核心保留 | GraphST、STAGATE、BANKSY、BASS、SpaGCN、CellCharter |
| 保留（按平台） | CCST、SpaceFlow、MENDER（成像、单细胞分辨率）；SpatialPCA、BayesSpace、DeepST、ADEPT（Visium，但慢或耗内存） |
| **移出候选** | stLearn（名不副实）、conST（多基准偏弱）、graphst_with_paste（单切片不适用）、spado（需要外部输入）、nicheformer（缺权重）、SpatialMGCN（Canzar 预印本 83 个真实样本里缺 19 个结果，其余偏弱） |

**已定（2026-09-25，用户）**：Novae 换成 CellCharter，并加 BASS。运行时已接入，v3 评估见 `prereg/sdd_v3_deploy_pool_20260925.md`。

**原提问**：
- 部署运行时池是否把 Novae 换成 CellCharter（Nat Genet 2024，快，第二梯队），并把 BASS 作为时间允许时的高准确度成员。
- 决策 2（2026-09-16）冻结了 SDD 扩池，v1 的 0.4502 靠这个池子复现，所以这一改动要你决定。
- 主表 v2（O3 / O3b）已按预注册在补 DeepST、ADEPT、CCST，不再加工具。

## 5. 细胞类型注释：12 个；默认 STAMapper（主表"超过"）

**外部证据**：
- STAMapper 论文（方法自评，81 个数据集）：
  - STAMapper 在 75/81 个数据集上最好，scANVI 第二。
  - RCTD 在基因数大于 200 的数据集上 25/34 胜过 scANVI，但单个数据集最长要 41 h。
  - Tangram 最差。
- 2026 年的注释评测：scANVI、TACCO 在各谱系上最稳，Tangram、DestVI、SpatialDWLS、SPOTlight 在部分谱系上掉得明显。

| 处理 | 工具 | 理由 |
|---|---|---|
| 核心保留 | STAMapper（默认）→ scANVI → RCTD、SingleR | 建议按这个顺序作为兜底 |
| 保留 | CellTypist、Seurat、scanpy ingest、SpatialAnno | 主流的参考映射方法 |
| **修正或移出** | celldex | 忽略用户给的参考，改用内置的 MouseRNAseqData |
| **修正或移出** | scType | 不用参考，组织类型写死为 "Brain"。只应在没有参考时使用，组织要从元数据推断 |
| **修正或移出** | CellTrek | 只把细胞映射到坐标，不输出 spot 标签，不属于注释 |
| 降级 | Tangram | STAMapper 评测里最差，2026 年的评测里在部分谱系上掉得明显 |
| 可选新增 | TACCO | 2026 评测里和 scANVI 同为最稳 |

## 6. 细胞通讯：9 个 id，其中 7 个是真方法；默认 SpaCCI；主表不可比

**外部证据**：Ku et al., Genome Biol 2026（作者即 SpaCCI 开发者），通路 F1 的 7 集均值：

| 方法 | F1 |
|---|---|
| SpaCCI | 0.606 |
| CellPhoneDB v3 | 0.589 |
| CellNEST | 0.573 |
| SCOTIA | 0.519 |
| COMMOT | 0.517 |
| CellChat v2 | 0.477 |
| SpaTalk | 0.379 |
| NicheDE | 0.343 |
| SpatialDM | 0.270 |

计算量上，CellPhoneDB 和 CellChat 高效，SpaTalk 跑不了完整的 Xenium 数据。

| 处理 | 工具 | 理由 |
|---|---|---|
| **修正（名不副实）** | `commot`、`commot_lr_coexpression` | 两者其实是同一个 8 对配受体的共表达冒烟适配器，还占着先验第 3 和第 6；真正的 COMMOT 最优传输（`commot_native_spatial_communication`）却排最后。应让 `commot` 指向真 COMMOT，并删除冒烟条目 |
| **修正** | CellNEST | 部署只训 1 个 epoch，代码自述只作路由证据。应按论文配置训练，否则移出候选 |
| 降级 | SpatialDM | 外部最弱（Xenium 上 0.160）；我们的适配器不输出它自己的显著性判定 |
| 降级 | SpaTalk | 太慢，只适合小数据 |
| 核心保留 | SpaCCI、CellPhoneDB v5、CellChat v2、COMMOT（真版本） | |
| 可选新增 | LIANA+（Nat Cell Biol 2024） | 多方法共识框架，主流、快；已在注册表里，但没有适配器 |

## 7. 通路富集：7 个 id；默认 gseapy_dual；没有基准

- 保留：gseapy、decoupler、clusterProfiler、fgsea，都是主流。
- **修正用法**：AUCell、GSVA、decoupler 的 ulm 都是逐样本或逐 spot 的活性打分，现在却套在一列 SVG 排名上，不符合它们的设计。
  - 要么改成对每个 spot 打分（这才是它们的用途）；
  - 要么移出"富集"候选。

## 8. GRN：8 个 id，7 种算法；默认 GRNBoost2；没有基准，输出只作解释

- **修正（重复）**：`pyscenic` 只跑到 GRNBoost2 这一步，和 `arboreto_grnboost2` 是同一个算法。
  - 要么补全 pySCENIC 的 cisTarget 修剪和 AUCell（需要 motif 库）；
  - 要么合并成一个条目。
- **修正（功能不对口）**：SCENIC+ 与 Dictys 的核心是染色质可及性数据，这里只跑了 RNA 层，不是那两个方法。没有多组学数据时应移出默认候选。
- 注册表把 DeepLinc 归到 gene_network，它其实是细胞互作景观重建工具，应改类。
- 保留：GRNBoost2、GENIE3、CellOracle、SCING。

## 9. QC：6 个；默认 scrublet；没有基准

- 6 个都是液滴 scRNA 工具。
  - 对 Visium 这类 spot 级数据，一个 spot 本来就含多个细胞，双细胞检测和空液滴检测没有意义。
  - SoupX 用的是固定污染率 0.05。
  - CellBender 要原始 10x h5 和 GPU。
- **建议新增空间感知质控 SpotSweeper**（Nat Methods 2025）：
  - 按空间邻域找局部离群 spot，还能识别 dryspot、hangnail 两类区域伪影；
  - 有 Bioconductor 版和 Python 版 spotsweeper-py。
- spot 级数据上不跑双细胞工具。SoupX、DropletUtils 只在有原始矩阵时才可选。

## 10. 执行顺序建议

1. **已完成（主表 O2）**：scGCO 按基准方式并行；nnSVG 回到 O2 池。
2. **不影响主表的部署池清理**（**09-24 已做一部分**）：
   - 已从候选名单（`selection_policy` 的 `RUNNER_SUPPORTED_TOOLS` / `BASE_PRIORS`）移出：
     - 反卷积：SpiceMix、Berglund、NMFreg、DSTG、SD2；
     - 注释：celldex、scType、CellTrek；
     - SVG：SPARK、SpatialDE；
     - GRN：pyscenic（重复）、Dictys、SCENIC+（只跑 RNA 层）。
   - 适配器都保留，仍可用 `SPATIAL_EXPLORER_<功能>_TOOL` 手动指定。
   - 各功能默认工具不变。只有 GRN 的兜底顺序变为 GRNBoost2 → GENIE3 → CellOracle → SCRIPro。策略相关测试 220 个全部通过。
   - 细胞通讯的 `commot` 别名涉及 20 多个测试与审计报告，SDD 受决策 2 约束，这两项留待单独处理。
   - 原计划清单：
   - 移出或修正名不副实、重复、功能不对口的条目：
     - 反卷积：SpiceMix、Berglund、NMFreg、DSTG、SD2；
     - 注释：celldex、scType、CellTrek；
     - 通讯：commot 两个条目、CellNEST；
     - GRN：pyscenic 重复；
     - SDD：stLearn、conST、graphst_with_paste、spado、nicheformer。
   - SVG：移出 SPARK、SpatialDE、GPcounts。
   - 每项配测试，确认默认选择不变。
3. **需要你定**：
   - SDD 部署运行时池是否把 Novae 换成 CellCharter（另可加 BASS），见 §4；
   - 反卷积部署默认在 O1 不被采纳时改成什么，见 §2。
4. **可选新增**（按主流程度排序）：
   - SpotSweeper（QC，填补空白）；
   - LIANA+（通讯）；
   - TACCO（注释）；
   - SpaGFT（SVG）。

## 外部链接

- SVG：Li et al., Genome Biol 2025，<https://genomebiology.biomedcentral.com/articles/10.1186/s13059-025-03731-2>
- 空间域：Chen et al., iMeta 2025，<https://pmc.ncbi.nlm.nih.gov/articles/PMC12747554/>
- 细胞通讯：Ku et al., Genome Biol 2026，<https://link.springer.com/article/10.1186/s13059-026-04063-5>
- 注释：STAMapper，Genome Biol 2025，<https://genomebiology.biomedcentral.com/articles/10.1186/s13059-025-03773-6>
- 注释：2026 预印本，<https://pmc.ncbi.nlm.nih.gov/articles/PMC13320944/>
- 反卷积：2026 预印本，<https://www.biorxiv.org/content/10.64898/2026.01.13.699379v1>
- QC：SpotSweeper，Nat Methods 2025，<https://www.nature.com/articles/s41592-025-02713-3>
- 逐工具的完整清单与代码出处：`tool_pool_inventory_20260924.md`（盘点快照，09-24 05:56）。
