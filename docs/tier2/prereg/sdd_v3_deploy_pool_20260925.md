# 预注册：空间域识别 v3——新部署池上的训练式共识（O3c）

写于 2026-09-25 05:22：在运行 CellCharter 的任何一格、BASS 其余 11 片之前，也在计算任何 v3 共识分数之前。

## 背景与决定

- **v2 定稿**（09-24 13:11）：7 工具池上 S4+ 留一供体 0.5361。对 GraphST 0.5572 差 −0.021，未达到。
- **用户决定**（2026-09-25）：智能体 SDD 运行时池去掉 Novae，换上 CellCharter，再加 BASS，即 GraphST、STAGATE、BANKSY、CellCharter、BASS。
  - 依据是外部证据（`tool_pool_review_20260924.md` §4）：
    - BASS 跨基准泛化最好（BST 全集 NMI 第 1、SDMBench 靠前、Canzar 真实数据第 1）；
    - CellCharter（Nat Genet 2024）属第二梯队，速度快；
    - Novae 没有外部基准证据。
  - 同时参考了 Novae 在本项目 DLPFC 上的弱表现（0.138）。这是主表同一批数据，在此照实说明。
- **已看过的数**：09-16 的矩阵扩展跑过 BASS 在 151507 上的一格（5 次重启，用时 1492 s）。本次核对格式时看到了其中两次重启的 ARI（0.559、0.458）和交付值 0.558。
  - 没看过 CellCharter 在 DLPFC 上的任何分数。
  - 没看过 v3 的任何共识分数。

## 数据与运行（事先定死）

- DLPFC-12，协议与 v1 矩阵、O3b 相同：
  - `matrix_cell.py`，输入为 run20 的缓存；
  - 5 个重启种子 0–4，K = 真值类数；
  - 每格一个新进程。
- 驱动：`scripts/optimization/o3b_sdd_pool_driver.py`，经车道调度器运行。
- 新跑：BASS 151508–151676（11 片）；CellCharter 全部 12 片。其余工具的格子沿用已有产物，不重跑。
- **计算预算**：沿用 O3b 的格子预算（22:4x 第 1 条后半）。
  - 首片 151507 的 5 次重启超过 1800 s 即不入池；其余切片每格 7200 s。
  - BASS 的首片已在预算内（1492 s）。
  - O3b 另有一条筛选规则："A 阶段单次重启超过 15 分钟不入池"（BASS 曾因此出局）。它依据的是 A 阶段轻量配置的单次计时，v3 不再使用：BASS 已由部署决定纳入，矩阵协议下的实测也在格子预算之内。
- 一个工具要 12 片齐全、且每片至少 3 次成功重启，才可被选（同 v2）。缺失如实记录，不补跑替代。

## 工具池

- **主池 P3** = GraphST、STAGATE、BANKSY、CellCharter、BASS，即新的运行时池。主表衡量的是智能体能部署的行为，所以评测池取部署池本身。
- **次要池 P3u**（照记）= v2 最终 7 工具 ∪ {CellCharter, BASS}，共 9 个。只用来说明池子选择的影响，不进主表，不用于部署。

## 规则（与 v2 相同，不改）

- **S4+ 留一供体**：
  - 对每个供体，只用另外两个供体的 8 片训练：工具按单次重启平均 ARI 排序；k 按"平滑后的前 k 工具共识"的训练平均 ARI 选，并列取较小的 k。
  - 在留出供体的 4 片上计分，报告 12 片平均。
  - 共识 = 全部重启分区的共协矩阵 + 平均连接，在 K 处切分（同 `AnalystAgent._consensus_domain_lines`）。
  - 平滑 = GraphST 的 `refine_label`，50 近邻。
- S3+（不平滑）、S2+（全池等权）照记。
- 评估：`o3_sdd_consensus_eval.py` 增加 `--pool` / `--tag`，与 O2 相同。
  - 主池与次要池各跑一次 `--final`，写入单独文件，不覆盖 v2 的 `outputs/o3b_sdd_consensus.json`。
  - 只在两个新工具的车道都结束后运行。

## 主表与采纳

- 主表 SDD 增加 **v3 行** = P3 上的 S4+ 留一供体，按主表规则对 GraphST 0.5572 判定：超过 ≥ +0.005，达到 ≥ −0.01。
  - v1、v2 行保留，并注明 v3 定义于 v2 结果之后、依据 09-25 的部署池决定。
- 部署池的更换按用户决定执行，不取决于 v3 分数。
- **训练式共识是否设为运行时默认**：若 v3 ≥ v1 0.4502 + 0.005（12 片平均），则在 Visium 数据上采用 P3 全部 12 片训练出的前 k 工具计划 + 平滑。
  - 这与 O2 的部署计划同理：同一规则用在全部基准数据上。
  - 其他平台维持现有运行时共识。
  - 不满足则不采用，运行时共识不变。

## 结果（2026-09-25 07:25 记；`--final` 于 07:20 运行，两条 BASS 车道结束之后；按上文执行）

**运行**：
- CellCharter 12 / 12，首片 131 s，每片 104–142 s。
- BASS 12 / 12，151507 为 09-16 的格子，其余每片 853–1199 s。
- 两者每片都是 5 次重启全部成功，都在预算内，都入池。

**主池 P3**（GraphST、STAGATE、BANKSY、CellCharter、BASS）：

| 规则 | 12 片平均 ARI |
|---|---:|
| **S4+ 留一供体（主表 v3）** | **0.5345** |
| S3+ 留一供体 | 0.5345 |
| S3+ 留一切片 | 0.5510 |
| S2+ 全池等权 | 0.5315 |

- 各供体选中：Br5292 {GraphST}；Br5595 {GraphST, STAGATE, BASS}；Br8100 {GraphST, STAGATE}。
- 单次重启平均：GraphST 0.5505、STAGATE 0.487、BASS 0.4533、CellCharter 0.3468、BANKSY 0.3228。
- **主表判定**：对 GraphST 0.5572 差 −0.0227，未达到（达到需要 ≥ 0.5472）。与 v2（0.5361）基本持平。
  - 逐切片配对：3 片更好、9 片更差；95% 自助法区间 [−0.063, +0.017]。
- **采纳**：0.5345 ≥ v1 0.4502 + 0.005，满足。
  - 全部 12 片训练出的计划为 GraphST + STAGATE，共识后平滑。
  - 计划打包为 `src/spatial_explorer/resources/sdd/ensemble_plan_o3c.json`，只在 Visium 上生效。
  - `SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN=off` 可关闭。

**次要池 P3u**（9 工具，照记，不进主表、不用于部署）：
- S4+ 0.5351、S3+ 留一供体 0.5340、S3+ 留一切片 0.5481、S2+ 0.5363。
- Br5595 折选中 6 个工具；全部 12 片训练出的计划为 GraphST + SEDR。
- 结论：池子里多出的 SEDR、DeepST、SpaGCN、Novae 对 S4+ 几乎没有影响（+0.0006）。

**解读**：
- BASS 按单次重启平均排池内第三，被一个供体折选中；CellCharter 在 DLPFC 上偏弱，从未被选中。
- 在给定 K 的 DLPFC-12 协议下，前 k 工具共识加平滑稳定在 0.535 左右，比 GraphST 单独低约 0.02。
  - v2、v3 和次要池都一样，说明换池子不是限制所在。
  - 限制在于其余工具与 GraphST 的差距（最好的 STAGATE 也低 0.06），共识难以超过池内最强的成员。
- SDD 的主表行按事先写定的规则为"未达到"，照实报告。

## 更正与补充（2026-09-25 12:12，BASS 配置与 BenchmarkST 脚本不一致；写于运行任何对齐后的格子之前）

**发现**：v3 `--final` 之后读 BenchmarkST 仓库的 `run_BASS/BASS_clustering.rst`，发现我们的 BASS 与基准脚本有 5 处不同。依据只有脚本本身，与分数无关。v3 的 BASS 格子用的是包默认值；运行前我只核对了包默认值，没有对照基准脚本，这是本应先做的一步。

| 项 | v3 所用 | BenchmarkST 脚本 |
|---|---|---|
| 初始化 | kmeans | mclust |
| 特征缩放 `scaleFeature` | TRUE | FALSE |
| 采样数 `nsample` | 5000 | 1000（burnin 同为 2000） |
| 坐标 | 像素坐标 `obsm['spatial']` | Visium 阵列坐标 `row`、`col` |
| 基因 | 去掉在少于 50 个 spot 中表达的基因 | 全部基因 |

**处理（事先定死）**：
1. `baselines/runners/bass.R` 与 `bass_runner.py` 的默认配置改为基准脚本的配置。
   - 基因改为只去掉全零基因：全零基因不改变文库大小，也进不了 SPARK-X 的前 3000，结果与"全部基因"等价，I/O 减半。
   - 旧配置可用环境变量完整复现：`SE_BASS_INIT_METHOD=kmeans SE_BASS_SCALE_FEATURE=TRUE SE_BASS_NSAMPLE=5000 SE_BASS_COORDS=spatial SE_BASS_MIN_CELLS=50`。
   - 智能体运行时的 BASS 随之对齐。
2. 对齐后的 BASS 在 DLPFC-12 上按同一矩阵协议重跑（5 个重启种子，给定 K）。
   - 以独立的工具名 `bass_bst` 存放；v3 的 `bass` 格子保留不动。
3. **次要分析 v3a**：主池中的 BASS 换成 `bass_bst`，其余不变（GraphST、STAGATE、BANKSY、CellCharter、bass_bst）。
   - 规则与 v3 完全相同（S4+ 留一供体），写入 `outputs/o3b_sdd_consensus_v3a.json`。
   - 按 O2 中 SpatialDE2 GPU 补跑的先例：v3 已定稿，这是看到结果之后的改动，**主表 v3 行与部署计划不变**，v3a 只作次要结果报告。
4. 计算预算同前：首片 5 次重启超过 1800 s 就不入池，其余切片每格 7200 s。
- 复现核验（12:18）：用旧配置的环境变量，经 `matrix_cell.py` 在 151508 上以种子 0 重跑 BASS，得到的标签与 v3 该格的 restart_0 **逐个相同**（4381 个 spot，0 处不同）。改动只换了默认值，v3 的 BASS 格子可以原样复现；BASS 在固定种子下是确定性的。
