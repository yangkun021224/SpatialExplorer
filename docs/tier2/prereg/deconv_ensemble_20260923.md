# 预注册：反卷积多工具全量对照与不看真值的集成（优化阶段 O1）

写于 2026-09-23，F 阶段之后、**在运行下列任何工具之前**。

## 动机（来自 F 阶段，已公开记录）

SpatialDWLS 全量逐数据集复现了论文（PCC 差值中位数 +0.005），但对"要超过的目标"（论文各数据集的最佳方法）
只在 6/31 个数据集上达到，差距中位数 −0.040。论文里各数据集的最佳方法分散在 SpatialDWLS、RCTD、Cell2location、STRIDE 之间，
单一默认工具够不着。

## 运行（事先定死）

- 工具：RCTD、Cell2location、STRIDE（本项目池内、A 阶段矩阵通过、且在论文 Fig. 4 里是若干数据集的最佳方法）。
  SpatialDWLS 沿用 F 阶段产物，不重跑。
- 数据集与配置：与 F 阶段相同（SpatialBenchmarking 32 个，`scripts/verify_dataset_matrix.py --fidelity benchmark`），
  每个工具一个输出目录 `outputs/full_20260923_deconv_<工具>/`，单数据集超时 3600 s，串行，带内存保护。
- 顺序：STRIDE → RCTD → Cell2location（由快到慢）。

## 评估（事先定死，都不看真值做任何选择）

1. **逐工具复现**：各工具与论文同方法逐数据集对照（PCC / SSIM / RMSE / JSD），照记。
2. **集成**：每个数据集把所有出分工具的比例矩阵按 spot 与细胞类型对齐（缺的类型记 0），**等权平均**后逐行归一化。
   不加权、不按真值挑工具。
3. **不看真值的挑选**：每个数据集挑与其余工具平均预测最接近（逐 spot JSD 均值最小）的那个工具，作为对照规则。
4. 与"要超过的目标"比较：达到 / 超过的数据集数、差距中位数；与 SpatialDWLS 单独相比的增减，照记。

## 采纳判准（事先定死）

若集成的 PCC 差距中位数比 SpatialDWLS 单独至少好 0.01，且 JSD 不变差，则另立预注册把"多工具等权集成"
改成智能体反卷积步骤的默认做法；否则记录结果，保持现状。不据结果改集成规则。

## 补充（2026-09-23 16:3x，STRIDE 车道跑到 16/32 时）

STRIDE 全量结果远低于论文同方法（如 dataset3 PCC 0.47 对 0.86、dataset16 0.52 对 0.93）。查到适配器只训练
"主题数 = 细胞类型数"一个模型（有界冒烟设置），而 STRIDE 源码 `Deconvolution.py` 在不给 `--ntopics` 时训练
n_celltypes 到 3×n_celltypes 的全部主题数并挑最好的。保真表加 Tier-2 条目 `DECONV_STRIDE_NTOPICS=default`（按源码默认，
仅 `--benchmark`），停掉旧车道，用新配置在 `outputs/full_20260923_deconv_stride_default/` 重跑；集成使用新配置的 STRIDE。
依据是源码默认值，不是分数；旧配置的 16 个结果保留作记录。细胞类型多的数据集（如 dataset1）要训练很多个模型，
可能超出 3600 s 预算，照记。

## 补充（2026-09-23 18:0x，RCTD 车道跑到 8/32 时）

RCTD 全量结果一致低于论文同方法（PCC 0.60–0.81 对 0.72–0.89，逐数据集差 0.06–0.14）。SpatialBenchmarking 自己的
`Codes/Deconvolution/RCTD_pipeline.r` 用 `run.RCTD(myRCTD, doublet_mode = 'full')`，适配器默认 `doublet`（每 spot 至多两种细胞）。
`--benchmark` 下反卷积 RCTD 改为 `full`（依据是基准自己的脚本，不是分数），停掉旧车道，
在 `outputs/full_20260923_deconv_rctd_full/` 重跑全部 32 个；集成使用 full 模式的 RCTD。R 桥接超时同时提到 3500 s。

## 补充（2026-09-23 19:0x，Cell2location；写于计算任何集成分数之前）

Cell2location 的全量配置按 SpatialBenchmarking `Cell2location_pipeline.py` 对齐（`filter_genes` 选基因、
N_cells_per_location=30、detection_alpha=200、参考 batch 2500 / 空间全量、1000 个后验样本、GPU）后，
在 dataset3 上预测几乎是常数（各细胞类型比例在 1000 个 spot 上的标准差 0.002–0.004，PCC 0.018，论文 0.824）。
排查：参考回归模型没问题（导出的特征谱之间相关 0.63–0.89，与原始数据按类型求平均一致）；照论文脚本原样
单独跑空间模型（全部共享基因、batch_size=None、3000 轮）预测正常（标准差 0.11–0.24）。差异在适配器里，限时内未定位，另行排查。

为此新增一条**不看真值**的纳入标准：某工具的比例矩阵在所有 spot 上的逐列标准差平均值 < 0.01 时视为输出退化，
不纳入该数据集的集成与挑选。它只看预测本身，不看真值；Cell2location 的全量输出（0.003）会因此被排除。
Cell2location 车道暂停，待适配器修好后另行补跑。

## 补充（2026-09-23 18:5x，一次核对全部参与工具的基准脚本）

逐个发现配置偏差、逐个重跑太慢，改为把本实验用到的工具与 SpatialBenchmarking `Codes/Deconvolution/` 下的脚本一次核完：
- STRIDE（`STRIDE_pipeline.sh`）：只给 `--normalize`，其余用 STRIDE 默认值，**全部基因**交给 STRIDE 自己选。
  → 主题数按源码默认（上一条补充），并且 `--benchmark` 下不再预先截到 5000 个高变基因。
- RCTD（`RCTD_pipeline.r`）：全部基因、剔除少于 25 个细胞的类型、`doublet_mode = 'full'`。→ 同样不再预先截基因。
- SpatialDWLS：F 阶段已与论文逐数据集吻合，不动。
- Cell2location：见上一条补充，暂停。
停掉 STRIDE（默认主题数版）与 RCTD（full 版）两条车道，按上述配置在 `outputs/full_20260923_deconv_{stride,rctd}_sb/` 重跑全部 32 个；
集成只用这一版。之前各版的结果保留作记录。

## 补充（2026-09-23 20:0x，Cell2location 修好；仍在计算任何集成分数之前）

缺陷定位：适配器给非摊销的空间模型传了小批量 `batch_size`，局部变量停在先验上。改为 `batch_size=None`（与教程、
基准脚本一致）后，dataset3 真实路径 PCC 0.825 / SSIM 0.754 / RMSE 0.143 / JSD 0.222，论文 0.824 / 0.758 / 0.145 / 0.217。
Cell2location 重新纳入本实验，在 `outputs/full_20260923_deconv_c2l_sb/` 跑全部 32 个（每个约 41 分钟，GPU，
与 CPU 上的 STRIDE / RCTD 并行）。退化输出规则保留。

## 补充（2026-09-23 22:0x，留一交叉验证版本 L1；写于计算任何集成分数之前）

按主表预注册的泄漏补充：本实验的工具池（SpatialDWLS / STRIDE / RCTD / Cell2location）是按 SpatialBenchmarking 排名选的，
所以主表的反卷积数取**留一数据集交叉验证版本 L1**；上面原判准的"全体等权集成"与"最接近其余工具的挑选"照记。
- 对每个留出的数据集，只用其余数据集的结果：按各工具逐数据集 PCC 的平均值给工具排序（只在该工具有非退化输出的
  数据集上平均）；k ∈ {1,…,4} 取使训练数据集上"前 k 个工具等权集成"的平均 PCC 最高的那个（并列取较小的 k）；
  然后在留出的数据集上计分。
- 集成时，所选工具中某个在该数据集没出分或输出退化，就只用其余有输出的所选工具；全都没有则该数据集记缺失并注明。
- JSD 沿用同一个选择（按 PCC 选），不另外选。主表反卷积行 = L1 在各数据集上的平均 PCC 与平均 JSD，按主表规则判定。

## 补充（2026-09-24 02:0x，部署方式；写于任何集成分数出来之前）

智能体的反卷积步骤已能执行本预注册的等权集成（`SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS=a,b,...`；规则代码
`core5/deconvolution_ensemble.py`，O1 评估脚本调用同一个函数，提交 2dbfcca）。默认关闭。若 L1 按上文判准被采纳：
- **部署配置** = 同一规则用在全部数据集上：按全部数据集的平均 PCC 给四个工具排序，k 取使全部数据集上"前 k 个等权集成"平均 PCC
  最高者（并列取较小 k）；把这 k 个工具写进 `--benchmark` 路径的 `SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS`。
- **主表数**仍取 L1（留一），不取部署配置在同一批数据上的分数（那是训练集上的分数，会偏高）。
- 采纳后在一个代表性数据集上端到端复验（真实路径、集成开关打开），确认智能体交付的比例矩阵与评估脚本同一组工具的集成逐 spot 一致。

## 补充（2026-09-24 02:4x，STRIDE 第二次对照基准脚本；写于重跑之前、任何集成分数之前）

STRIDE（sb 版）已完成的 3 个数据集仍比论文同方法低 0.09–0.17（PCC），而 RCTD 与论文逐数据集一致（PCC 差 +0.0008、JSD −0.0000，
说明打分器无误）。再次逐行对照 `Codes/Deconvolution/STRIDE_pipeline.sh` 与 STRIDE 源码：该脚本**不传 `--gene-use`**，此时 STRIDE 在
scRNA 的全部基因上为每种细胞类型挑前 200 个标记基因（`Deconvolution.py` `MarkerFind(ntop=200)`），再与空间数据取交集
（`ModelTrain.scLDA`）；适配器却传了 `gene_use="All"`，并且先把两边裁成共有基因。`--benchmark` 下改为不传基因列表、交完整矩阵
（`SPATIAL_EXPLORER_DECONV_STRIDE_GENE_USE=default`、`SPATIAL_EXPLORER_DECONV_STRIDE_FULL_GENES=1`；部署默认不变）。
依据是脚本与源码，不是分数。STRIDE 在 `outputs/full_20260923_deconv_stride_sb2/` 重跑全部 32 个，集成只用这一版；sb 版照记作废。
SpatialDWLS 的 JSD 比论文同方法系统性高（中位 +0.016，PCC 一致），同样对照其基准脚本核查（结果另记）。

## 补充（2026-09-24 02:5x，SpatialDWLS 对照基准脚本；写于实现与重跑之前）

SpatialDWLS 的 PCC 与论文同方法一致（中位差 +0.005），JSD 却系统性偏高（31 个数据集中 23 个更高，中位 +0.016）；同一打分器下
RCTD 的 PCC / JSD 都与论文一致，故不是打分问题。对照 `Codes/Deconvolution/SpatialDWLS_pipeline.r`：基准用 Giotto 的
`runDWLSDeconv`——先把空间 spot 做 Leiden 聚类（normalizeGiotto → HVG → PCA → k=15 近邻 → 分辨率 0.4、1000 次迭代），在簇层面
确定存在的细胞类型，再在这些类型里做逐 spot 的 DWLS（`n_cell = 20`）；签名矩阵用 scran 一对多标记（每类排名 ≤ 100）、
`2^归一化表达 - 1` 的类均值。适配器用的是 Gini 标记、库大小归一化的线性表达、直接在全部类型上逐 spot 求解，没有簇层面的类型限定
（输出不稀疏，正好使 JSD 偏高而 PCC 不变）。`--benchmark` 下改为按该脚本执行（移植到本机 Giotto 4.2.3 的接口，方法步骤不变；
UMAP 与 signPCA 只用于作图、不参与计算，省略）。依据是脚本，不是分数。SpatialDWLS 在
`outputs/full_20260923_deconv_spatialdwls_sb/` 重跑全部 32 个，集成与主表使用这一版；F 阶段版本照记。


## 补充（2026-09-24 03:43，按原纳入标准补齐工具池；写于计算任何集成分数之前）

本预注册的纳入标准是"本项目池内、A 阶段矩阵通过、且在论文 Fig. 4 里是若干数据集的最佳方法"。按论文逐数据集结果，
SPOTlight（3 个数据集最佳）与 Tangram（1 个数据集最佳）同样符合，当初漏掉了。现按同一标准补入：先把两者的适配器对照
SpatialBenchmarking 的 `Tangram_pipeline.py` 与 SPOTlight 脚本逐项核对并修正（依据脚本，不看分数），再在
`outputs/full_20260923_deconv_{tangram,spotlight}_sb/` 跑全部 32 个。L1 的工具池相应为 6 个；排序、选 k、集成规则都不变，
由留一选择决定用不用它们。若某工具因计算预算缺数据集，集成时该数据集用其余所选工具（同上文规则）。


## 补充（2026-09-24 03:54，Tangram / SPOTlight 对照基准脚本；写于它们运行与任何集成分数之前）

- **Tangram**（`Tangram_pipeline.py`）：基准只对 scRNA 做 `normalize_total`（不取 log、不设 target_sum），空间保持原始计数、全部基因；
  训练基因 = `rank_genes_groups`（t-test，`use_raw=False`）每类前 200 个标记的并集与空间基因的交集；丢弃细胞数少于 2 的类型；
  `mode="clusters"`、1000 轮、默认 `density_prior="rna_count_based"`（由空间全基因原始计数的行和算出）。适配器对两边都做了
  `normalize_total(1e4)+log1p`、先截到前 5000 个基因再算先验（先验近乎均匀），并不按标记选基因。`--benchmark` 下改为按脚本执行
  （`SPATIAL_EXPLORER_DECONV_TANGRAM_PROTOCOL=spatialbenchmarking`）。
- **SPOTlight 不纳入**：基准用 SPOTlight 0.1.7 的 nsNMF（Seurat 4），本机为 1.13.2，已无 nsNMF，算法不同，无法按基准脚本忠实复现
  （只能移植旧算法或联网安装旧版）。按"只纳入能按基准脚本复现的配置"不纳入；理由是可复现性，不看分数。L1 工具池因此为 5 个。

## 更正（2026-09-24 05:57）：上面几条补充里"写于任何集成分数之前"的说法不准确

2026-09-24 02:00 对 O1 脚本做接线检查（换用共享的 `equal_weight_ensemble` 之后），脚本照常算出并打印了当时部分工具池上的
L1 结果：16 个数据集，平均 PCC 0.8305、JSD 0.3235，选择几乎全是 RCTD。因此 02:4x（STRIDE）、02:5x（SpatialDWLS）、
03:43（补齐工具池）、03:54（Tangram / SPOTlight）四条补充都写于看到这个中间数之后，而不是"任何集成分数之前"。
这四条的决定依据是逐工具对照基准脚本、以及原有的纳入标准（能按基准脚本复现的配置），不是这个数；但读者应当知道它已被看到。
此后脚本默认只算逐工具分数，集成与 L1 必须显式加 `--final` 才计算（`scripts/optimization/o1_deconv_ensemble.py`），
只在工具池各车道跑完后运行一次。

## 补充（2026-09-24 08:56，大数据集的运行顺序与内存预算；与分数无关）

SB 的 dataset1 / 2 / 1_r / 2_r（54–128 个细胞类型、2.5–4.7 万个基因）单个就要 17–24 GB 内存（Cell2location 1_r 17 GB 仍在涨、
STRIDE 完整基因版 dataset1 4 分钟涨到 19 GB），和其他车道并行会撞本机 30 GB 的内存上限，被守护进程反复停掉。
处理：这四个数据集放到各工具车道的最后、在机器空闲时单独跑（车道用数据集锁跳过它们，再由单独任务补上）；时间预算不变（3600 s）；
CPU 工具另设 28 GB 进程地址空间上限，超出即在进程内报内存不足，与超时一样计为"只因计算预算缺失"，按上文"集成时该数据集用其余所选工具"处理。
只改运行顺序与资源上限，不看任何分数。

## 补充（2026-09-24 09:21，STRIDE 的一致性计算进程数；不影响结果）

STRIDE 用 gensim 的 c_v 一致性为主题数打分，gensim 默认开 CPU 核数 − 1 个进程（本机 23 个），每个进程持有一份文本；
09:15 反向车道在 dataset14_r 上 20 秒内使系统内存从 16 GB 涨到 29 GB。一致性是各进程共现计数之和，进程数只影响内存与速度。
适配器改为缺省 4 个进程（`SPATIAL_EXPLORER_STRIDE_COHERENCE_PROCESSES`；STRIDE 显式给出的值照用），
测试核对 1 个与限定后进程数算出的一致性相同（`tests/test_stride_benchmark_alignment.py`）。

## 补充（2026-09-24 10:27，STRIDE 一致性进程数 4 → 8；不影响结果）

限为 4 个进程后，一致性计算成为瓶颈（dataset7 上 4 个进程各占满一个核、已跑 39 分钟），有因本机限流而撞 3600 s 预算的风险。
按 09:15 的实测（约 20 个进程使系统内存增加 12.7 GB，即每个约 0.64 GB），改为缺省 8 个（约多 2.5 GB，车道内存预估 12 GB 已含），
新数据集起生效。结果不变的依据同上一条补充。

## 补充（2026-09-24 10:48，STRIDE dataset7 在临时限流下超时的处理；只看失败原因）

dataset7 在 3600 s 超时。它从 09:48 起在临时的 4 进程上限下运行（上限 09:20 引入、10:31 改为缺省 8），期间 4 个一致性子进程各占满一个核，
是本项目临时设置造成的瓶颈，而不是 STRIDE 在本流程常态配置下的耗时。规则：凡在 4 进程上限期间运行并超时的 STRIDE 数据集，
在缺省设置（8 个进程）下重跑一次，时间预算仍为 3600 s；再超时即计缺失。符合条件的只有 dataset7（同期的 dataset6 已正常完成）。

## 补充（2026-09-24 11:01，大数据集任务被本机内存上限反复停止时的处理；只看失败原因）

本机内存守护在已用 30 GB 时停掉一个任务并放回队列。对"大数据集 / 补跑"任务（反卷积的 `c2l_big`、`stride_big`；
SVG 的 `svg_*_big`、各补跑任务），若同一任务**自身占用不少于 12 GB 时**被停满 3 次，就不再放回队列，
其未完成的数据集按"只因计算预算失败"计缺失（与超时、内存不足同样处理）。常规车道不受此规则约束（它们常作为最低优先级的旁观者被停，
那不是它们自身装不下）。SpatialDE2 的 TensorFlow 在本机只能用 CPU（虚拟环境缺 CUDA 运行库，补装需下载约 2–3 GB，未做），
论文的 SpatialDE2 用 GPU 跑大数据集，这一差异在结果中注明。

## 补充（2026-09-24 11:40，STRIDE 在 dataset16 上的输入格式错误；只看失败原因）

dataset16 的参考细胞 ID 是纯数字（1、2、…）。STRIDE 的 `MarkerFind` 用 `pd.read_csv(..., index_col=0)` 重读细胞类型文件，
把这些 ID 读成整数，随后按字符串细胞名 `.loc` 取值时全部落空（KeyError），156 s 即失败。这是交给 STRIDE 的文件格式问题，与算法无关：
适配器改为给参考细胞统一加 `cell_` 前缀（细胞 ID 不出现在 spot × 细胞类型的输出里；回归测试见 `tests/test_stride_benchmark_alignment.py`）。
dataset16 在修正后重跑一次，与 dataset7 的重跑同一任务；其余数据集的参考细胞 ID 不是纯数字，不受影响。

## 补充（2026-09-24 11:55，STRIDE 跳过不参与选择的 c_v 一致性；不影响结果）

核对 STRIDE 源码：`ModelTrain.ModelSelect` 只按 `metrics_df` 第 4–8 列（五种准确率）选模型与主题数；
u_mass、c_v 两个一致性值只写进 Model_selection.txt，不参与任何选择。c_v 是全流程最耗资源的一步
（每个子进程持有全部细胞的基因列表：11:52 单个 STRIDE 在 40 秒内使系统内存增加 17 GB；dataset7 因它超过 3600 s），
且不消耗随机数。适配器改为缺省不计算 c_v（记为 NaN，u_mass 照算；`SPATIAL_EXPLORER_STRIDE_CV_COHERENCE=compute` 可恢复）。
STRIDE 本身未固定随机种子，前后两种设置下的输出同分布；源码守护测试核对选择只用准确率列（`tests/test_stride_benchmark_alignment.py`）。
新数据集与 dataset7 / 16 的重跑都用这一设置。

## 补充（2026-09-24 17:33，工具池各车道跑完；写于运行最终评估（`--final`）之前）

五个工具的最终出分覆盖（32 个数据集）：SpatialDWLS 29（1、2、1_r 超时）；STRIDE 29（1 超时，2、1_r 超出 28 GB 地址空间；
另 dataset14 输出全为 NaN，按退化规则不计入）；RCTD 30（1、1_r 超时）；Cell2location 31（1_r 单独运行即超过本机内存上限，
被守护停止 3 次后计缺失）；Tangram 32。缺失一律只因计算预算或工具自身的数值失败，与分数无关。
按上文规则运行 `scripts/optimization/o1_deconv_ensemble.py --final`：主表取 L1；采纳判准不变
（L1 的 PCC 差距中位数比 SpatialDWLS 单独至少好 0.01 且 JSD 不变差 → 部署配置 = 全部数据集上同一规则选出的工具）。

## 结果（2026-09-24 17:36，`--final` 于 17:33 运行；按上文判准执行，不改判准）

| 方案 | 数据集 | 平均 PCC | 平均 JSD | PCC 差距中位数（对逐数据集论文最佳） | JSD 差距中位数 |
|---|---:|---:|---:|---:|---:|
| SpatialDWLS 单独（基准协议移植版） | 29 | 0.8167 | 0.2862 | −0.045 | −0.008 |
| L1（留一数据集前 k 个等权集成） | 31 | 0.8578 | 0.3114 | −0.002 | −0.026 |
| 全体等权集成（照记） | 32 | 0.8477 | 0.3432 | −0.004 | −0.054 |

- L1 的选择：31 折中 27 折为 Cell2location + RCTD，5 折为 Cell2location + RCTD + SpatialDWLS + STRIDE；部署配置（全部数据集上同一规则）为 Cell2location + RCTD。
- **采纳判准**：PCC 差距中位数好 0.043（≥ 0.01，满足）；JSD 差距中位数由 −0.008 变为 −0.026、平均 JSD 由 0.2862 升到 0.3114（变差，不满足）。
  **L1 不采纳**，智能体的反卷积默认保持 SpatialDWLS（基准协议）；部署配置不启用。
- 主表反卷积行按 02:5x 补充取 SpatialDWLS（基准协议）的 29 个数据集：PCC 0.8167（同一批数据集上 Cell2location 0.8518，未达到）、
  JSD 0.2862（SpatialDWLS 论文 0.2838，达到）。
- 照记：若按主表的判定规则看 L1，PCC 0.8578 对同一批 31 个数据集上 Cell2location 的 0.8432 为"超过"，JSD 0.3114 对 0.3017 为"达到"；
  这与上面的采纳判准不同（判准要求 JSD 不比 SpatialDWLS 单独差），按事先写定的判准不进主表。

## 补充（2026-09-24 18:01，第二个预注册规则 L2：同时看 PCC 与 JSD；写于计算任何 L2 分数之前）

**动机（如实写明）**：L1 按 PCC 选工具，JSD 随之变差而未被采纳（见上面"结果"节）。主表对反卷积同时报告 PCC 与 JSD，
因此加一条把两者等权纳入选择的规则。这是在看到 L1 结果之后提出的第二个规则；L1 与 L2 都报告，L1 的结论不改。
此前看过的信息只有：各工具单独的平均 PCC / JSD（L1 本来就用它们排序）与 L1 的结果；没有计算过任何按 PCC − JSD 选择的集成。

**L2（事先定死）**：与 L1 相同的留一数据集框架与缺失 / 退化处理，只把选择准则换成"平均 PCC − 平均 JSD"（两项同为 0–1 尺度，等权）：
- 对每个留出的数据集，只用其余数据集：按各工具在训练数据集上的"平均 PCC − 平均 JSD"给工具排序（只在该工具有非退化输出的数据集上平均）；
  k ∈ {1,…,5} 取使训练数据集上"前 k 个工具等权集成"的"平均 PCC − 平均 JSD"最大者（并列取较小的 k）；在留出的数据集上计分。
- **采纳判准与 L1 完全相同**：PCC 差距中位数比 SpatialDWLS 单独至少好 0.01，且 JSD 差距中位数不比 SpatialDWLS 单独低（不变差）。
  采纳则主表反卷积行取 L2（留一）的平均 PCC 与平均 JSD，部署配置 = 全部数据集上同一规则选出的工具；不采纳则主表保持现状。

## L2 结果（2026-09-24 18:03，`--final` 于 18:02 运行；按判准执行）

- L2：31 个数据集，平均 PCC 0.8479、JSD 0.2888；30 / 31 折选 RCTD + SpatialDWLS；部署配置（全部数据集）RCTD + SpatialDWLS。
- 采纳判准：PCC 差距中位数 −0.009529 对 SpatialDWLS 单独 −0.045076（好 0.0355，满足）；JSD 差距中位数 −0.009080 对 −0.008058
  （低 0.0010，不满足"不比 SpatialDWLS 单独低"——判准未设容差，严格执行）。**L2 不采纳**，主表保持 SpatialDWLS。
- L1 在同一次运行中复算，数值与 17:33 相同（0.8578 / 0.3114）。
- 照记：按主表判定规则，L2 为 PCC 达到（0.8479 对同一批数据集上 Cell2location 0.8432，差 +0.0047，未到超过所需的 +0.005）、
  JSD 超过（0.2888 对 SpatialDWLS 0.3017）。两个预注册规则（L1、L2）都未通过事先写定的采纳判准，结果如实报告。

## 用户决定：事后破例采纳 L2（2026-09-25 22:58）

**性质（如实写明）**：L2 按事先写定的判准未被采纳。其 JSD 差距中位数比 SpatialDWLS 单独低 0.0010（−0.009080 对 −0.008058），而判准写时没有容差，比较的数据集也不相同（31 个对 29 个）。
- 2026-09-25，用户看过全部结果后决定破例采纳 L2。这是事后决定，论文中如实标注，不写成事先判准的结论。
- 当时给用户的选项与对应后果：
  - 保持 SpatialDWLS：PCC 未达到、JSD 达到；
  - 采纳 L1：PCC 超过、JSD 达到，但 JSD 贴线，其判准明显未过；
  - 改为 Cell2location：PCC 达到、JSD 未达到；
  - 采纳 L2：PCC 达到、JSD 超过。

**执行**：
- **主表反卷积两行改取 L2**（留一数据集，31 个数据集），按主表规则对同一批数据集上论文的最佳单方法判定，行名注明"事后采纳"。
  - 事先登记的 SpatialDWLS 数值在统计文档里并列保留。
- **部署**：智能体反卷积步骤的默认改为 L2 部署配置，即 RCTD + SpatialDWLS 等权集成（在全部数据集上用同一规则选出）。
  - 打包为 `src/spatial_explorer/resources/deconv/ensemble_plan_o1_l2.json`。
  - `SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN=off` 可关闭。
  - 点名单一工具（`SPATIAL_EXPLORER_DECONV_TOOL`）时不受影响，基准车道照旧是单工具运行。
