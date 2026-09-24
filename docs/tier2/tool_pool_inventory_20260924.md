# 8 个功能的工具池盘点与分析（2026-09-24）

- 数据截至：2026-09-24 05:56（本机时钟）
- 做法：只读。读了代码、`docs/` 下的文档和 `outputs/` 里现成的 JSON 与日志；没有运行任何分析工具，没有联网。
- 我自己算的数只有一个：SEDR 在 DLPFC-12 上的单次重启 ARI 均值 0.4876，是把 `outputs/o3b_sdd_consensus.json` 里 12 个切片的值取平均。
- 优化阶段（O1–O3）还在跑，文中提到的相关格子数是查看时的快照，之后会变。

**之后的变化**（09-24 06:xx）：去留建议与执行情况见 `tool_pool_review_20260924.md`。nnSVG 已按基准脚本改为 10 线程、scran 归一化，回到 O2 池，不再算"太慢"；scGCO 已按基准方式多进程并行；GRN、反卷积、细胞类型、SVG 的名不副实或被取代条目已移出候选（适配器保留）。

**怎么读**：第一部分是通俗的分析报告，建议先看；第二部分是逐功能、逐工具的完整清单，每条都带代码或文档出处；第三部分是缩写和口径说明。行号引用写成 `缩写:行号`，缩写表在第三部分。

---

## 第一部分　通俗分析报告

### 1. 先说结论

- **名单很长**：8 个功能一共 92 个工具条目，其中 82 个登记在智能体的选择表里。
- **真正跑的很少**：在 core8 流水线里，每个功能只跑 1 个工具。例外只有两个：GRN 按顺序试 4 个，第一个成功就停；空间域识别固定跑 4 个再合并。
- 所以"池子太小"不是眼下的主要问题。主要问题有三个：
  1. 名单里混着占位、重复、名不副实的条目，细胞通讯最严重；
  2. 决定默认工具的是一张手写的打分表，这张表在质控、通路、空间域识别 3 个功能上实际不起作用；
  3. 空间域识别的运行时池被锁在 4 个工具，其中两个很弱（novae 0.138、BANKSY 0.323）；仓库里另外 16 个能跑的工具进不来。
- **和论文比**：细胞类型"超过"，SVG"达到"，反卷积和空间域识别"未达到"，细胞通讯"不可比"；质控、通路、GRN 没有基准。

### 2. 智能体现在怎么挑工具

1. 每个功能有一张预设打分表（代码里叫 BASE_PRIORS，SP:159-260）。分数是人手写的，跟数据无关。按数据集名、指标名加分的规则算泄漏，默认关掉了（SP:535-555）。
2. 流水线把分数最高的 4 个工具交给这一步（SP:580-627；core8 缺省 `top_n=4`，OR:1892）。
3. 这一步的代码模板一般只用第 1 个。第 1 个跑失败时，它不换第 2 个，而是退回一个简化的替身算法：SVG 退回简单的 Moran 统计，细胞类型退回"把空间域当类型"，反卷积只写一份"没跑"的说明，细胞通讯退回"数相邻的 spot"。只有 GRN 会依次试这 4 个。
4. 有 3 个功能打分表不起作用：
   - 质控永远用 scrublet：模板只看环境变量，缺省就是 scrublet（AA:688-696）。
   - 通路永远用 gseapy：模板会收到工具列表，但环境变量的缺省值 gseapy_dual 总排在最前（AA:1790,1803-1810）。
   - 空间域识别走另一套机制：按平台和数据规模，从 4 个"登记了耗时"的工具里推导出池子（AA:2787-2789,2819-2895）。打分表排第 4 的 SpaGCN 因此不会被用到，排第 13 的 novae 反而一直在池里。
5. 想换工具，目前只能手动设环境变量 `SPATIAL_EXPLORER_<功能>_TOOL`，模板会把它排到最前。

### 3. 八个功能一览

| 功能 | 名单 | 真正在用 | 是否组合 | 和论文比 | 最大的问题 | 建议方向 |
|---|---|---|---|---|---|---|
| 质控 | 6 | scrublet | 否 | 无基准 | 6 个全是单细胞液滴类工具；3 个在空间数据上没法按原意工作（缺空液滴或原始矩阵） | 可剪 |
| 空间域识别 | 24 个 runner，运行时只用 4 个 | GraphST、STAGATE、BANKSY、novae 合并 | 是（共识） | 未达到（0.4502 对 GraphST 0.5572） | 池子锁死在 4 个，其中 novae、BANKSY 很弱；SEDR、ADEPT 等较强的进不来 | 最该动，但扩池是你 9 月 16 日叫停的，需要你拍板 |
| SVG | 10 | SPARK-X | 可选，默认关 | 达到（就是论文最佳单方法） | 4 个工具太慢（SPARK、SpatialDE、nnSVG、GPcounts） | 默认不用动，慢的移出默认池 |
| 细胞类型 | 12 | STAMapper | 工具内部 5 个种子投票 | 超过（0.880 对 0.863） | 只有 1 个基准数据集；3 个名不副实（celldex、scType、CellTrek） | 默认不用动，这 3 个修或剪 |
| 反卷积 | 16 | SpatialDWLS | 可选，默认关 | 未达到（PCC 0.8061 对 Cell2location 0.8432） | SpiceMix 输出不是细胞比例；Berglund 部署配置下分不开；SPOTlight 版本与基准不符 | 剪掉输出不对的；重点看集成和默认工具 |
| 细胞通讯 | 9 个名字，7 个真方法 | SpaCCI | 否 | 不可比（F1 0–0.26 对 0.49–0.88） | 两个名字指向同一个占位适配器（8 对写死的配受体），还排第 3、第 6；真正的 COMMOT 排最后；SpaTalk 太慢；SpatialDM 打不了分 | 先清理名单 |
| 通路 | 7 | gseapy | 否 | 无基准 | 打分表不起作用；输入只有一列 SVG 排名，AUCell、GSVA 这类逐样本打分方法用在一列上意义不大 | 可剪到 2–3 个 |
| GRN | 8 个名字，7 种算法 | GRNBoost2 | 否（顺序兜底） | 无基准 | pySCENIC 只跑到 GRNBoost2 这一步，和第 1 名重复；Dictys、SCENIC+、SCRIPro 都只跑了 RNA 部分 | 可剪；扩充要先有多组学资源和基准 |

### 4. 发现的问题，分四类

**（1）名不副实：名单上的名字和实际跑的东西对不上**

- 细胞通讯 `commot` 和 `commot_lr_coexpression`：实际都是同一个占位适配器，拿 8 对写死的配受体算共表达，代码自己写明"不是完整的 COMMOT"（CCa:1036-1045,1095）。
- GRN `pyscenic`：只跑 GRNBoost2 这一步（GRa:1431-1436），和 `arboreto_grnboost2` 是同一个算法。
- 细胞类型 `celltrek`：给出的是"单细胞映射到哪个坐标"，不是每个 spot 的类型（AA:853-867）。
- 细胞类型 `celldex`：不用你给的参考，用的是内置的小鼠参考 MouseRNAseqData（CTa:1734-1735）。
- 细胞类型 `sctype`：组织类型缺省写死成 "Brain"（CTa:159-160）。
- 反卷积 `spicemix`：输出没有名字的潜因子，不是细胞类型比例（DCa:3278）。
- 反卷积 `nmfreg`：按教程用 sklearn 重写，不是原作者的包（DCa:3013,3173）。
- 空间域识别 `stlearn`：没有图像，实际是 PCA 加 k-means；`spagcn` 没用组织图像；`spacel` 用 Leiden 聚类造一份伪细胞组成当输入（RN 各自的文件头）。
- 质控 `soupx`：没有空液滴谱，只能用固定污染率 0.05，代码自述只是"路由/格式证据"（QCa:661-667）。

**（2）能跑，但拿不出能和论文比的结果**

- SpatialDM：不输出方法自己的显著性判定，所以不出分（IN:272）。
- Berglund：部署配置只迭代 10 次、3 个因子，因子分不开；dataset14 上 PCC 是 NaN（IN:279-282）。
- SPOTlight：本机是 1.13.2 版，基准用的是 0.1.7 的 nsNMF，算法已经不同（PR/deconv_ensemble_20260923.md:135）。
- CellNEST：部署只训 1 轮，代码自述只是 route/schema 证据（CCa:2430）。

**（3）太慢**

- SpaTalk：每个细胞类型对要 3–4 分钟，一次跑 1 小时以上，降低置换次数也不会变快（IN:283-284）。
- GPcounts：超过 40 分钟（IN:285）。
- SpatialPCA：单次重启超过 30 分钟；BayesSpace 约 17 分钟；BASS 在矩阵里单次重启 1147 秒。
- SPARK：一张 1937 个基因的切片跑了 67 分钟没结束（AA:2799-2803）；SpatialDE 的计算量同样随点数立方增长；nnSVG 单核运行。
- STAligner：1728 秒，贴着 1800 秒的上限。

**（4）能跑但到不了（空间域识别特有）**

- 矩阵里 20 个能跑，运行时只用 4 个。
- ADEPT 连进程内模板都写好了，但推导成功时会被过滤掉（AA:2749-2751）。
- 环境变量 `SPATIAL_EXPLORER_SDD_EXTRA_TOOLS` 本来是用来往池里加工具的（OR:263-274，注释里举的例子就是 adept），推导成功时同样会被过滤，实际不生效。

### 5. 剪枝：哪些可以删

先说一条约束：项目自己的规则不允许"按分数选池"。扩池预注册写明，不得回头挑选"只留下有帮助的工具"，那是按分数选池，属于红线（PR/pool_expansion.md:86）。主表口径也规定，只要挑工具时用到了任何真值信息，包括论文在同一基准上的排名，主表就只能报留一交叉验证的结果（headline_methods_draft.md:19-20）。所以下面的建议只用和分数无关的理由：名不副实、输出不对、重复、太慢。

**A. 可以直接删或降级**

| 功能 | 工具 | 理由 |
|---|---|---|
| 细胞通讯 | `commot`、`commot_lr_coexpression` | 同一个占位适配器，不是 COMMOT。建议删掉这两个名字，或改名为"配受体共表达基线"，把 `commot` 这个名字留给真正的 COMMOT（现在叫 `commot_native_spatial_communication`，排最后） |
| GRN | `pyscenic` | 和 `arboreto_grnboost2` 是同一个算法，留一个就够 |
| 反卷积 | `spicemix` | 输出不是细胞类型比例，没法和真值比 |
| 细胞类型 | `celltrek` | 不出每个 spot 的类型；它是映射工具，不该放在注释池里 |
| SVG | `gpcounts` | 已经不在选择表里，矩阵里 40 分钟没跑完，可以正式移除 |
| 质控 | `soupx`、`dropletutils`、`cellbender` | 都需要空液滴或原始液滴矩阵，空间数据的分析矩阵里没有：SoupX 只能用固定污染率；DropletUtils 拿到的是已过滤矩阵；CellBender 要原始 10x h5，缺省只训 2 个 epoch，矩阵里只评到 27% 的 spot。代码可以保留，移出默认池 |

**B. 修好再决定**

- celldex：改成用你给的参考，或者明确标成"无参考注释"。
- sctype：组织类型要从数据推断，不能写死 Brain。
- berglund：部署配置分不开因子；完整配置要几个小时。
- spotlight：版本问题，除非装回旧版，否则没法按基准复现。
- spatialdm：要让它输出显著性判定才能打分。
- cellnest：部署只训 1 轮，完整配置 6 万轮只在 `--benchmark` 下生效（FR:140）。
- nmfreg：重写版可以接受，报告里注明即可。

**C. 太慢，移出默认池，只保留代码**（按计算预算，不看分数）

- SVG：SPARK、SpatialDE、nnSVG、GPcounts。O2 已按预算排除前三个（PR/svg_ensemble_20260923.md:46）。
- 空间域识别：SpatialPCA、BayesSpace、BASS。O3b 已按预算排除 BayesSpace 和 SpatialPCA（PR/sdd_v2_consensus_20260923.md:70）。
- 细胞通讯：SpaTalk。

**D. 不建议按分数删**

空间域识别的 novae（0.138）和 BANKSY（0.323）确实弱，v1 和最强基线的差距几乎全部来自 PAS 在 6 片上挑中了 BANKSY（SDF:91-117）。但按 ARI 把它们踢出去，正好就是上面说的红线。合规的办法是 O3 预注册里的"留一供体"选择：只用另外两个供体的切片给工具排序、决定用几个，再在留出的供体上计分（PR/sdd_v2_consensus_20260923.md:60-66）。

### 6. 扩充：往哪里加

- **空间域识别**：最有必要，而且不用新装工具。仓库里已经有 16 个能跑、却进不了运行时池的 runner：ADEPT、SEDR、DeepST、SpaGCN、CCST、CellCharter、MENDER、PRECAST、CONST、SpaceFlow、SPACEL、Spatial-MGCN、stLearn、STAligner、BASS、BayesSpace。接入一个工具要同时做两件事：在 `_TOOL_COST_SECONDS` 里登记耗时，并给它写进程内模板。代码注释专门说明两者必须一致，否则共识会悄悄失效（AA:2771-2786）。这就是 9 月 16 日叫停的扩池，重开需要你决定（IN:261-264,305）。已有的中间数：加入 SEDR 后，5 工具池的留一供体结果是 S3+ 0.5350、S4+ 0.5361（IN:154），仍低于 GraphST 的 0.5572。
- **反卷积**：论文里 PCC 最好的单方法是 Cell2location（0.8432），它已经在池里（打分表第 4），只是不是默认工具。先看 O1 集成的结果再决定要不要改默认，比加新工具更直接。
- **细胞通讯**：先清理名单，再解决打分器和论文不可比的问题。不然新加的工具同样没法和论文比。
- **SVG、细胞类型**：默认工具就是论文里最好的单方法，加新工具收益有限。SVG 的逐数据集上限 0.9095 高于 SPARK-X 的 0.8848，说明合并排名还有空间，这由 O2 在做。
- **质控、通路、GRN**：没有基准，加进来的工具没法证明比现有的好。按之前定的"每个功能有数据集加已发表基线即可"，这 3 个先不扩。
- **具体补哪些新方法**要等你按文献定。清单里"文献"一栏只抄了仓库自己写的年份和期刊，仓库没写的留空，没有用我自己的记忆补。

### 7. 需要你拍板的事

1. 是否重开空间域识别扩池（决策 2 冻结，IN:261-264）。重开的话，仓库里现成的 16 个 runner 可以直接用。
2. 细胞通讯的 `commot` 占位是删掉还是改名。改名会牵动打分表和相关测试。
3. 第 5 节 A 类（名不副实、输出不对）能否直接删；C 类（太慢）是否移出默认池、只保留代码。
4. 质控和通路要不要让打分表真正生效。如果不打算让它们换工具，可以直接承认它们各只有一个默认工具，名单里的其余工具只作备用。

---

## 第二部分　完整清单

### 0. 选择机制：决定池子在运行时实际包含哪些工具

- 8 个功能全部走确定性模板，不让 LLM 写代码（OR:41-53）。
- core8 流水线里，每一步的 `selected_tools` 是 BASE_PRIORS 加资源惩罚后的前 4 名（SP:159-337,580-627；`src/spatial_explorer/agent_runtime/core8_pipeline_blueprint.py:246-286`；`src/spatial_explorer/agent_runtime/core8_pipeline_runner.py:55`；OR:1892 `top_n=4`，`run_agent.py:2985-2992` 调用时不传这个参数）。
- 按数据集、按指标加分的先验属于泄漏，默认关闭（SP:535-555）。
- 模板怎么用这 4 个工具：
  - SVG、细胞类型、反卷积、细胞通讯：只跑第 1 个。失败时不换下一个工具，而是退到内置替身：SVG 退到启发式 Moran（AA:1658-1720），细胞类型退到域代理标签（AA:898-926），反卷积写"无参考"报告（AA:2586-2599），细胞通讯退到空间接触代理（AA:1457-1523）。
  - GRN：按顺序试，第一个成功就停（AA:1999-2160），是唯一真正在工具之间兜底的功能。某个工具报"缺资源被挡"时也会停止往下试（AA:2125-2141）。
  - 质控：模板不读 `selected_tools`，由环境变量决定，缺省 scrublet（AA:596,688-696）。
  - 通路：模板接收 `selected_tools`，但环境变量缺省值 gseapy_dual 总排第一（AA:1790,1803-1810），所以实际不起作用。
  - 空间域识别：见第 2 节。步骤没产出任何聚类列时，自动补一个 Leiden 结果（AA:386-449）。
- 前 4 名以外的工具，只能用 `SPATIAL_EXPLORER_<FN>_TOOL` 环境变量跑到，模板会把它放到最前。
- 步骤不带工具列表时（非 core8 路径可能出现），模板用自己的缺省列表，首位分别是：SVG sparkx（AA:1543-1544），细胞类型 rctd（AA:809-810），反卷积 tangram（AA:2240-2241），细胞通讯 commot_lr_coexpression，也就是那个占位适配器（AA:1066-1067），GRN arboreto_grnboost2（AA:1962-1972）。
- 非 core8 的辩论路径里，Planner 从 TJ 的 150 条里挑工具。挑出的 id 如果不在模板的已知集合里（例如 SVG 的 `squidpy`），会被过滤；全被过滤时直接走替身算法（例如 AA:1568,1649-1650）。
- C 阶段逐数据集跑通所用的"默认工具"写死在脚本里（`scripts/verify_dataset_matrix.py:43-45`），与打分表第 1 名一致。

### 汇总

| 功能 | 工具数 | 今天的默认 | 是否组合多个工具 | 矩阵通过 |
|---|---|---|---|---|
| 质控 | 6 | scrublet | 否 | 6/6 |
| 空间域识别 | 24 个 runner；选择表登记 15 个；运行时池 4 个 | graphst、stagate、banksy、novae 四个合并 | 默认就组合：共同归属共识 | 20/24 |
| SVG | 10 个适配器；选择表 9 个 | sparkx | 可选按排名合并，环境变量打开，默认关 | 9/10 |
| 细胞类型 | 12 | stamapper | 只在工具内部组合：5 个种子多数投票 | 12/12 |
| 反卷积 | 16 | spatialdwls | 可选跨工具等权集成，默认关；DSTG、SD2 内部固定 5 次运行取平均 | 16/16 |
| 细胞通讯 | 9 个 id，8 个适配器，其中 7 个是真方法 | spacci | 否 | 8/9 |
| 通路 | 7 个 id，6 个软件包 | gseapy_dual（prerank + ORA） | 否 | 7/7 |
| GRN | 8 个 id，7 种算法 | arboreto_grnboost2 | 否，只有顺序兜底 | 8/8 |

### 1. 质控：6 个工具；默认 scrublet；不组合

- 先验（SP:160-167）在运行时不起作用。
- 这一步只往 adata 加注释列，不删细胞；不论用哪个工具，双细胞列名都固定叫 `scrublet_*`（AA:766-771）。
- 6 个都是单细胞液滴类工具，没有面向空间数据的质控，也没有基准。

| 工具 | 适配器 | 先验·名次 | 环境 | 矩阵（MX:104-109） | 行为 / 已知问题 | 文献（仓库自述） |
|---|---|---|---|---|---|---|
| scrublet | QCa:328 | 7.0·1，缺省 | 主 | PASS 35.8 s | 面板少于 200 个基因时退到兜底（D3 的 MERFISH 只有 160 个基因，IN:61） | Cell Systems 2019（TJ:4088） |
| scdblfinder | QCa:971 | 6.7·2 | QC-R | PASS 55.9 s | — | F1000 2021（TJ:3900） |
| dropletutils | QCa:804 | 6.3·3 | QC-R | PASS 40.0 s | 输入是已过滤的分析矩阵，不含空液滴（emptyDrops 原本要原始液滴矩阵）；矩阵日志里 scored=None | Genome Biology 2019（TJ:2265） |
| soupx | QCa:652 | 5.8·4 | 宿主 Rscript（QCa:722） | PASS 61.9 s | 没有空液滴谱，用固定污染率 0.05；代码自述只是"路由/格式证据"（QCa:661-667） | GigaScience 2020（TJ:4499） |
| cellbender | QCa:429 | 5.3−0.3=5.0·5 | 主（`python -m cellbender`，QCa:465） | PASS 466.2 s | 需要原始 10x h5（AA:704-706）；缺省只训 2 个 epoch（AA:712）；矩阵里只评到 27% 的 spot | Nature Methods 2023（TJ:1570） |
| singlecelltk | QCa:1079 | 4.8·6 | QC-R | PASS 53.0 s | 逐细胞 QC 指标 | Genome Biology 2022（TJ:4326） |

### 2. 空间域识别：24 个 runner；运行时实际用 4 个；默认就是共识

**运行时池怎么来**

- 候选只来自 `_TOOL_COST_SECONDS = {graphst: 20, stagate: 30, banksy: 40, novae: 60}`（AA:2787-2789）。
- 先按注册表声明的平台和 spot 数范围过滤（TP:86-114），再在方法家族之间轮流取、同一家族内按耗时排，最多 5 个（TP:117-198；AA:71,2745-2751）。DLPFC 上推导结果是 `[graphst, stagate, banksy, novae]`（PR/tool_pool_adjudication.md:70）。
- graphst 和 stagate 只声明支持 visium / slide_seq / stereo_seq，spot 上限分别是 2.5 万和 2 万（TJ:2783,5000）。所以 MERFISH 上池子只剩 banksy + novae（IN:61）。
- 打分表（SP:168-184）只影响 `selected_tools`。之后以推导池为准，`selected_tools` 里的工具只有落在推导池内才会追加（AA:2749-2751）。结果是：打分表第 4 的 spagcn 没有进程内模板，直接被丢；第 13 的 novae 因为推导一直在池里。
- ADEPT 有进程内模板（AA:3233-3334），但不在耗时表里，推导成功时被过滤。`SPATIAL_EXPLORER_SDD_EXTRA_TOOLS`（OR:263-274）同样会在这一步被过滤掉，推导成功时实际不生效。
- 推导失败时，退到一张硬编码的平台表（AA:2898-2929；OR:230-241）。

**组合方式**

- 每个工具在粒度阶梯的每一级都跑（AA:2961-2975）。graphst、stagate、banksy 每级 5 次重启，全部保留（AA:3382-3408,4257-4272）；novae 每级 1 个分区。
- 分区不少于 3 个时，用共同归属矩阵加平均连接切到 K，得到 `consensus_domains`（AA:3072-3156）。
- 最终交给下游哪一列，由 PAS 在各工具列和共识列之间挑（OR:1515-1526,2607-2627）；PAS 接近时用生物标记打平局（OR:2591-2596）。

**现有结果**

- 冻结的 v1：4 个工具里按 PAS 挑一个，DLPFC-12 平均 ARI 0.4502，在 21 个方法中排第 7（SDF:39-53）。
- v2：S2（全体共识）0.4921，S3（留一切片选工具再共识）0.5510，都没有被采纳（PR/sdd_v2_consensus_20260923.md:41-46）。O3b 5 工具池（+SEDR）S3+ 留一供体 0.5350、S4+ 0.5361（IN:154）。
- 扩池已冻结，是否重开需要你决定（IN:261-264,305）。

**更正**：矩阵里失败的是 nicheformer、spado、graphst_with_paste（FAIL）和 spatialpca（超时）。staligner 已经通过，用了 1727.9 s，接近 1800 s 的上限（IN:37,238）。

| 工具 | 先验·名次 | 运行时状态 | 环境 | 矩阵（MX:18-41，1 次重启） | DLPFC-12 单次重启 ARI 均值（5 次重启，rep0）/ O3b 格子数（查看时） | 证据 / 已知问题 | 家族（TP:203-215）· 文献 |
|---|---|---|---|---|---|---|---|
| graphst | 7.0·1 | 池内第 1 | 主，进程内运行 + r_spatial 的 mclust（AA:4178-4194） | PASS 72.4 s | 0.5505 | 论文 DLPFC 最佳单方法 0.5572（headline:12） | graph_contrastive · Nat Commun 2023 |
| stagate | 6.0·3 | 池内第 2 | 主 + R mclust | PASS 113.5 s | 0.487 | 代码注释记载同一切片两次跑出 0.3102 和 0.5748（AA:3158-3164），之后加了统一的随机种子前置代码（AA:3169-3201） | graph_attention · Nat Commun 2022 |
| banksy | 6.5·2 | 池内第 3 | 主 | PASS 259.4 s | 0.323 | v1 里 PAS 在 6/12 片选中它，拉低 −0.1067（SDF:91-117） | neighborhood_augmentation · Nat Genet 2024 |
| novae | 1.8·13 | 池内第 4 | 主，零样本预训练模型 | PASS 29.2 s | 0.138 | 池内最弱；15 个数据集平均 0.117（PR/pool_expansion.md:27） | foundation_model · Nature 2025 |
| adept | 1.5·14 | 有模板，推导成功时被过滤，实际到不了 | legacy_pyg，只能用 CPU（AA:3309） | PASS 450.2 s | O3b 0/12 | 文献 DLPFC 排第 2，0.5300（SDF:45） | differential_augmented · 仓库未写年份 |
| spagcn | 5.4·4 | 选择表有，但没有进程内模板，运行时被丢 | 主 | PASS 718.9 s | O3b 12/12，文档未报均值 | 只用 xy 坐标、不用组织图像（RN/spagcn_runner.py:2-6） | histology_gcn · Nat Methods 2021 |
| bass | 5.2·5 | 到不了 | r_spatial | PASS 1146.5 s | O3b 1/12 | 单次重启 10–30 min（IN:285） | bayesian_mrf · Genome Biol 2022 |
| sedr | 4.8·6 | 到不了 | modern_pyg | PASS 209.3 s | 0.4876（我从 o3b JSON 求的均值） | 加入后 5 工具池 S3+ 0.5350（IN:154） | autoencoder · Nat Commun 2022 |
| deepst | 4.6·7 | 到不了 | modern_pyg | PASS 137.7 s | O3b 6/12 | — | autoencoder · NAR 2022 |
| spatialpca | 4.2·8 | 到不了 | r_spatial | 超时 >1800 s | 按计算预算不入池（PR/sdd_v2_consensus_20260923.md:70） | — | spatial_dimension_reduction · Nat Commun 2022 |
| mender | 4.0·9 | 到不了 | mender_env（CPU） | PASS 19.9 s | — | — | multirange_neighborhood · Nat Commun 2024 |
| ccst | 3.8·10 | 到不了 | legacy_pyg（CPU） | PASS 913.5 s | O3b 0/12 | 文献 0.4672（SDF:47） | graph_contrastive · Nat Comput Sci 2022 |
| stlearn | 3.2·11 | 到不了 | 主 | PASS 13.3 s | — | 没有图像特征，实际是 PCA + k-means（RN/stlearn_runner.py:2-6） | normalisation_clustering · bioRxiv 2020 |
| spatialmgcn | 3.0·12 | 到不了 | 主（runner 文件头写的是 legacy_pyg） | PASS 644.0 s | — | — | graph_attention · 2023（runner 文件头） |
| nicheformer | 2.0−2.0=0·15 | 到不了 | nicheformer_env | FAIL | — | 缺预训练权重（`docs/tier2/download_todo_20260922.md:192-202`） | foundation_model · bioRxiv 2024 |
| bayesspace | 不在选择表 | 只在评测脚本里跑 | r_spatial | PASS 1048.6 s | O3b 0/12；单次重启约 17 min，按预算不入池（PR/sdd_v2_consensus_20260923.md:70） | — | bayesian_mrf · Nat Biotech 2021 |
| precast | 不在选择表 | 只在评测脚本里跑 | r_spatial | PASS 173.1 s | — | — | bayesian_mrf · Nat Commun 2023 |
| cellcharter | 不在选择表 | 只在评测脚本里跑 | cellcharter_env | PASS 122.9 s | — | — | variational_neighborhood · Nat Genet 2024 |
| const | 不在选择表 | 只在评测脚本里跑 | legacy_pyg | PASS 342.3 s | — | — | graph_contrastive · Nat Commun 2022 |
| spaceflow | 不在选择表 | 只在评测脚本里跑 | legacy_pyg | PASS 174.1 s | — | — | autoencoder · Nat Commun 2022 |
| spacel | 不在选择表 | 只在评测脚本里跑 | legacy_pyg | PASS 63.9 s | — | 用 Leiden 造伪细胞组成喂给 Splane（RN/spacel_runner.py:6-9） | graph_attention · 2024（runner 文件头） |
| staligner | 不在选择表 | 只在评测脚本里跑 | modern_pyg | PASS 1727.9 s | — | 本身是多切片整合工具（TJ 分类为 batch_correction） | 未分族 · Nat Comput Sci 2023 |
| spado | 不在选择表 | 只在评测脚本里跑 | 主 | FAIL | — | 需要反卷积比例作输入（RN/spado_runner.py:2-8） | 未分族 · 仓库未写年份 |
| graphst_with_paste | 不在选择表 | 只在评测脚本里跑 | 主 | FAIL | — | 需要 `obs['slices']`，至少 2 张切片（RN/graphst_with_paste_runner.py:56-57） | 未分族 · 仓库未写年份 |

### 3. SVG：10 个适配器；默认 sparkx；可选组合，默认关

- core8 的前 4 名是 sparkx、moran_i、spanve、nnsvg，只跑第一个（AA:1624-1627）。
- 排名合并用 `SPATIAL_EXPLORER_SVG_ENSEMBLE_TOOLS` 打开（AA:1573-1623），默认关；主表仍是 SPARK-X（headline:9-10）。
- 死代码：`_SVG_TOOL_COST_SECONDS` 和 `_COST_BY_FUNCTION['spatial_variable_genes']` 定义了（AA:2797-2816），但 `_derived_tool_pool` 只有空间域识别在调用。
- 所有适配器默认删掉 MT-、MTRNR、MALAT1 基因（SVa:257-285），svg_06 因此只评了 861/1050 个基因（IN:274）。

| 工具 | 适配器 | 先验·名次 | 环境 | 矩阵（MX:42-51） | 证据 / 问题 | 文献（仓库自述） |
|---|---|---|---|---|---|---|
| sparkx | SVa:568 | 7.0·1，默认 | 宿主 Rscript | PASS 8.3 s | 全量 50/50，与论文差 ≤0.004（IN:130）；主表"达到" | SPARK-X：Zhu 2021（写在 spark 条目 TJ:4749） |
| moran_i | SVa:342 | 6.7·2 | 主（squidpy） | PASS 7.2 s | 修过重复取 log；O2 50/50，与论文差 0.0000（IN:153） | squidpy：Nat Methods 2022（TJ:4962；映射见 SP:136） |
| spanve | SVa:394 | 6.1·3 | 主 | PASS 8.3 s | O2 48/50；在两个 STARmap 数据集上计算异常（PR/svg_ensemble_20260923.md:69） | 仓库未写年份（TJ:5756） |
| nnsvg | SVa:469 | 5.9·4 | 宿主 Rscript；本机 R 缺 nnSVG 时才退到 docker（SVa:455-466） | PASS 560.5 s | 单核运行；O2 按计算预算排除（PR/svg_ensemble_20260923.md:46） | 不在 TJ |
| spark | SVa:666 | 5.0−0.5=4.5·5 | 宿主 Rscript | PASS 564.9 s | 一张 1937 基因的切片 67 min 没跑完（AA:2799-2803）；计算量随点数立方增长，O2 排除 | Nat Methods 2020（TJ:4749） |
| somde | SVa:1242 | 3.7·6 | 主 | PASS 79.0 s | 部署用 k=3，基准用 k=10；svg_22、svg_47 无有效输出（PR/svg_ensemble_20260923.md:41,77） | Bioinformatics 2021（TJ:4434） |
| scgco | SVa:1308 | 3.5·7 | 主 + vendored 源码 | PASS 131.6 s | O2 排队中（查看时 3 个数据集里 2 个出分） | 不在 TJ |
| spatialde | SVa:726 | 4.3−0.8=3.5·8 | 主 | PASS 334.9 s | 计算量随点数立方增长，O2 排除 | Nat Methods 2018（TJ:4851） |
| spatialde2 | SVa:880 | 3.3·9（09-23 加入） | `.venvs/paperbest_tf_py310`（SVa:927-928） | PASS 93.7 s | 点数超过 1 万时内存不足，正在补跑（IN:153）；查看时 48 个里 43 个出分 | 仓库未写年份（TJ:5718） |
| gpcounts | SVa:1099 | 不在选择表，core8 选不到 | 同一个 TF venv（SVa:1146） | 超时 >2400 s | 超过 40 min（IN:285） | 仓库未写年份（TJ:5679） |

### 4. 细胞类型注释：12 个；默认 stamapper；只在工具内部组合

- core8 的前 4 名是 stamapper、rctd、tangram、singler，只跑第一个（AA:838）。
- STAMapper 默认跑 5 个种子，按细胞多数投票（CTa:505-620）。
- 整个功能只有 1 个基准数据集（MERFISH 下丘脑）。

| 工具 | 适配器 | 先验·名次 | 环境 | 矩阵（MX:68-79） | 证据 / 问题 | 文献（仓库自述） |
|---|---|---|---|---|---|---|
| stamapper | CTa:505 | 7.0·1，默认 | `.venvs/stamapper`（CTa:137-138），只有 CPU 版 torch（IN:296） | PASS 343.2 s | 全量准确率 0.880，论文 0.863，主表"超过" | 仓库未写年份（TJ:5824） |
| rctd | CTa:1879 | 6.4·2 | R 桥，单核 | PASS 31.4 s | 在 MERFISH 上按论文 QC 阈值找不到差异基因（IN:273） | Nat Biotech 2022（TJ:3777） |
| tangram | CTa:2274 | 6.0·3 | 主 | PASS 9.9 s | cluster 模式，取投影概率最大的类型 | Nat Methods 2021（TJ:5281） |
| singler | CTa:1659 | 5.5·4 | R 桥 | PASS 31.4 s | — | Nat Immunol 2019（TJ:4362） |
| celltypist | CTa:2007 | 5.0·5 | 主 | PASS 11.4 s | 当场在参考上训练模型 | Science 2022（TJ:1857） |
| scanpy | CTa:2189 | 4.6·6 | 主 | PASS 40.5 s | 用 ingest 做标签迁移 | Genome Biol 2018（TJ:3868） |
| scanvi | CTa:2079 | 4.4·7 | 主 | PASS 32.3 s | 完整 epoch 数只在 `--benchmark` 下生效（FR:152-153） | 不在 TJ |
| sctype | CTa:1357 | 4.2·8 | R 桥 | PASS 6.8 s | 用标记库打分，不用参考；组织缺省写死 "Brain"（CTa:159-160） | 不在 TJ |
| seurat | CTa:898 | 4.0·9 | R 桥 | PASS 19.5 s | — | 不在 TJ |
| celldex | CTa:1742 | 3.8·10 | R 桥 | PASS 52.9 s | 不用你给的参考，用内置的 MouseRNAseqData（CTa:1734-1735） | 不在 TJ |
| spatialanno | CTa:1541 | 3.6·11 | R 桥 | PASS 14.0 s | 从参考推导标记基因 | 不在 TJ |
| celltrek | CTa:1143 | 3.0·12 | R 桥 | PASS 21.1 s | 只把 scRNA 细胞映射到空间坐标，不给 spot 标签（AA:853-867） | 不在 TJ |

### 5. 反卷积：16 个；默认 spatialdwls；跨工具集成可选、默认关

- core8 的前 4 名是 spatialdwls、rctd、card、cell2location，只跑第一个。
- 跨工具等权集成用 `SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS` 打开（AA:2325-2335,2526-2550），默认关。主表 PCC 0.8061，论文最佳单方法是 Cell2location 0.8432，判为"未达到"（headline:7）。
- 历史回放捷径：设了 `SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV` 时，有 7 个工具不真跑，只回放旧预测（AA:2242,2283-2320）。默认不设，`--benchmark` 会主动清掉（`run_agent.py:2696`）。
- 部署路径对不超过 5 万 spot 的数据自动套第 1 档论文配置；Cell2location、stereoscope、DestVI、Berglund、STRIDE 的完整配置只在 `--benchmark` 下生效（FR:80-99,141-151）。

| 工具 | 适配器 | 先验·名次 | 环境 | 矩阵（MX:52-67） | 证据 / 问题 | 文献（仓库自述） |
|---|---|---|---|---|---|---|
| spatialdwls | DCa:2260 | 7.0·1，默认 | R 桥（Giotto） | PASS 26.0 s | 全量 31/32，PCC 与论文差 +0.005；dataset17 超过 1 小时；JSD 系统性偏高，正按基准脚本重跑（PR/deconv_ensemble_20260923.md:109） | 不在 TJ |
| rctd | DCa:1639 | 6.6·2 | R 桥，单核 | PASS 50.3 s | 按平台自动选 full 或 doublet 模式（AA:2197-2206）；O1 30/32 复现论文，128 个细胞类型的数据集超时 | Nat Biotech 2022（TJ:3777） |
| card | DCa:1881 | 6.2·3 | R 桥 | PASS 42.6 s | — | Nat Biotech 2022（TJ:1421） |
| cell2location | DCa:495 | 5.8−0.3=5.5·4 | 主，GPU | PASS 82.5 s | 修过 batch_size 缺陷和内存暴涨（IN:163-166）；每个数据集约 41 min | Nat Biotech 2022（TJ:1529） |
| tangram | DCa:1398 | 5.4·5 | 主 | PASS 111.4 s | 按基准协议运行后 32/32 复现（IN:152） | Nat Methods 2021（TJ:5281） |
| spotlight | DCa:3987 | 5.0·6 | R 桥（1.13.2 版） | PASS 34.4 s | 基准用 0.1.7 的 nsNMF，本机复现不了，未纳入 O1（PR/deconv_ensemble_20260923.md:135） | 不在 TJ |
| spatialdecon | DCa:2550 | 4.6·7 | R 桥 | PASS 77.7 s | — | 不在 TJ |
| destvi | DCa:296 | 4.2·8 | 主（scvi） | PASS 571.6 s | 完整 epoch 数只在 `--benchmark` 下生效 | 不在 TJ |
| stdeconvolve | DCa:3767 | 3.9·9 | R 桥 | PASS 7.5 s | 无参考的 LDA 主题，按与参考的相关性命名；dataset14 PCC 0.62（IN:276-282） | Nat Commun 2022（TJ:5174） |
| stereoscope | DCa:2835 | 3.4·10 | 主 + vendored 源码 | PASS 8.0 s | 部署时 epoch 极少 | 不在 TJ |
| stride | DCa:2686 | 3.2·11 | 主 + vendored 源码 | PASS 11.2 s | 主题数和基因设置曾与源码不一致，正在重跑（PR/deconv_ensemble_20260923.md:34,97-100） | 不在 TJ |
| spicemix | DCa:3206 | 3.6−0.5=3.1·12 | 主 + vendored 源码（CPU，不用空间信息） | PASS 10.5 s | 输出未命名的潜因子，不是细胞类型比例（DCa:3278） | 仓库未写年份（TJ:5862） |
| nmfreg | DCa:3000 | 3.0·13 | 主 | PASS 10.6 s | 用 sklearn 按教程重写的算法，不是原包（DCa:3013,3173） | 不在 TJ |
| dstg | DCa:3468 | 2.8−0.4=2.4·14 | 主（TF1 兼容层） | PASS 10.4 s | 固定跑 5 次取平均（DCa:3374-3426） | 不在 TJ |
| berglund | DCa:3542 | 2.6−0.4=2.2·15 | 编译的 C++ 二进制 `std` | PASS 10.3 s | 部署只迭代 10 次、3 个因子，分不开；dataset14 上 PCC 为 NaN（IN:279-282） | 不在 TJ |
| sd2 | DCa:3505 | 2.4−0.4=2.0·16 | 主（TF1 兼容层） | PASS 10.3 s | 同样固定跑 5 次取平均 | 不在 TJ |

### 6. 细胞通讯：9 个 id；默认 spacci；不组合；整体与论文"不可比"

- core8 的前 4 名是 spacci、cellphonedb、commot、spatialdm，只跑第一个。
- 步骤不带工具列表时，模板缺省列表的第一个是 LR 共表达占位适配器（AA:1066-1067）。
- SpaCCI 全量通路 F1 为 0–0.26，论文是 0.49–0.88，判为不可比（IN:106-109）。其余工具都没有做过全量打分。

| 工具 | 适配器 | 先验·名次 | 环境 | 矩阵（MX:80-88） | 证据 / 问题 | 文献（仓库自述） |
|---|---|---|---|---|---|---|
| spacci | CCa:1101 | 7.0·1，默认 | 宿主 Rscript | PASS 16.3 s | 已按论文 native 配置对齐：CellChat 库、校正 p、每 spot 缩放到 1 万 | 仓库未写年份（TJ:5899） |
| cellphonedb | CCa:2706 | 6.4·2 | 主（内置 v5 库） | PASS 12.8 s | 部署用 1000 次置换（FR:74） | Nat Protoc 2020（TJ:1737） |
| commot | 走 CCa:1004 | 6.1·3 | 主 | PASS 8.9 s | 不是 COMMOT：只 import 了 commot，用 8 对写死的配受体做共表达打分（CCa:1036-1045,1095）。选择表里有一条特例把它映射到真 COMMOT，但只对一个旧排行榜生效；core8 传的是 tool_id，这条映射用不上（SP:564-577） | Nat Methods 2023（TJ:1916） |
| spatialdm | CCa:2032 | 5.8·4 | 主 | PASS 20.8 s | 不输出方法自己的显著性判定，所以不出分（IN:185,272） | Nat Commun 2023（TJ:4889） |
| spatalk | CCa:1337 | 5.5·5 | 宿主 Rscript | FALLBACK 1849 s | 很慢：每个细胞类型对 3–4 min，降低置换次数也不变快（IN:283-284） | 仓库未写年份（TJ:5932） |
| commot_lr_coexpression | CCa:1004 | 5.4·6 | 主 | PASS 33.1 s | 和 `commot` 是同一个占位适配器 | — |
| cellchat | CCa:2438 | 4.8·7 | 宿主 Rscript | PASS 31.3 s | 缺省只看 Secreted Signaling，nboot=50（AA:1178-1179） | Nat Commun 2021（TJ:1647） |
| cellnest | CCa:2182 | 4.2·8 | 主 + vendored 源码，子进程运行 | PASS 21.1 s | 部署只训 1 个 epoch，代码自述只是 route/schema 证据（CCa:2430） | bioRxiv 2024（TJ:1669） |
| commot_native_spatial_communication | CCa:1872 | 3.8·9 | 主 | PASS 20.7 s | 这才是真正的 COMMOT 最优传输，却排最后 | 同 COMMOT |

### 7. 通路富集：7 个 id；默认 gseapy_dual；不组合

- 运行时由环境变量缺省值决定，永远是 gseapy_dual，先验（SP:241-249）不起作用。
- 所有工具的输入都是 SVG 排名；基因集默认 Hallmark h.all v7.0（PWa:16-19）。
- 部署用 1000 次置换（FR:68）。没有基准。

| 工具 | 适配器 | 先验·名次 | 环境 | 矩阵（MX:89-95，含前置 SVG） | 行为 | 文献（仓库自述） |
|---|---|---|---|---|---|---|
| gseapy → gseapy_dual | PWa:174 | 7.0·1，默认 | 主 | PASS 135.7 s | 同时跑 prerank 和 ORA | Bioinformatics 2023（TJ:2858） |
| decoupler → decoupler_ora | PWa:597 | 6.5·2 | 主 | PASS 87.8 s | 取前 100 个基因做 ORA | Bioinformatics 2022（TJ:2091） |
| clusterprofiler → clusterprofiler_gsea | PWa:527 | 6.0·3 | R 桥 | PASS 90.2 s | GSEA。调用时没有指定 `by`（PWa:462-472），按该包缺省走的是 fgsea 引擎，那就和下一行底层相同——这一点出自我对该 R 包的了解，仓库里没写，需要核实 | Innovation 2021（TJ:1880） |
| fgsea | PWa:386 | 5.7·4 | R 桥 | PASS 87.0 s | prerank | 不在 TJ |
| aucell | PWa:836 | 5.2·5 | R 桥 | PASS 87.0 s | 把逐细胞活性打分套在一列 SVG 排名上（PWa:859-860 的警告自述） | 不在 TJ |
| gsva | PWa:992 | 4.8·6 | R 桥 | PASS 81.1 s | ssGSEA，同样只作用于一列 | 不在 TJ |
| decoupler_activity | PWa:670 | 4.5·7（09-23 加入） | 主 | PASS 107.8 s | ulm 方法 | 同 decoupler |

### 8. GRN：8 个 id；默认 arboreto_grnboost2；只有顺序兜底

- core8 只轮得到 arboreto、pyscenic、genie3、celloracle；另外 4 个只能靠环境变量。
- 没有基准，输出都标为 interpretation_contract（矩阵各工具的 `grn_result.v1.json`）。

| 工具 | 适配器 | 先验·名次 | 环境 | 矩阵（MX:96-103） | 行为 / 问题 | 文献（仓库自述） |
|---|---|---|---|---|---|---|
| arboreto_grnboost2 | GRa:1204 | 7.0·1，默认 | 主 | PASS 35.2 s | 13306 条边 | 不在 TJ |
| pyscenic → pyscenic_grnboost2 | GRa:1419 | 6.5·2 | 主 | PASS 35.9 s | 只跑到 GRNBoost2 这一步（GRa:1431-1436），和上一行是同一算法 | Nat Protoc 2020（TJ:3732） |
| genie3 | GRa:1284 | 6.2·3 | 宿主 Rscript（GRa:1342） | PASS 47.3 s | — | 不在 TJ |
| celloracle | GRa:1530 | 5.7·4 | 主环境导入失败时转到 `~/envs/celloracle_env`（GRa:253-260；IN:236） | PASS 104.9 s | 修过物种不匹配（IN:237） | Nature 2023（TJ:1701） |
| dictys | GRa:1805 | 5.0−0.5=4.5·5 | 主 | PASS 27.3 s | 只做 RNA 网络重建，没有染色质部分（GRa:1818-1822） | Nat Methods 2023（TJ:2231） |
| scripro | GRa:2000 | 4.5−0.4=4.1·6 | `.venvs/scripro_uv310`（GRa:66） | PASS 160.8 s | 只跑 LISA 的 RNA 参考阶段 | 仓库未写年份（TJ:3976） |
| scing | GRa:1700 | 3.8·7（09-23 加入） | 主 + vendored 源码 | PASS 17.8 s | — | 不在 TJ |
| scenicplus | GRa:2153 | 4.0−0.8=3.2·8 | `~/envs/scenicplus_env`，缺失时用 `.venvs/scenicplus`（GRa:67-70） | PASS 53.4 s | 只做 RNA 层的 TF–靶基因，不含增强子全流程（GRa:2169-2176） | Nat Methods 2023（TJ:3936） |

### 9. 与剪枝、扩池直接相关的原始要点

1. 在 core8 里每个功能实际只跑 1 个工具，GRN 例外（按顺序试 4 个）。质控、通路、空间域识别的先验在运行时不起作用，所以只改先验不会改变默认工具。
2. 重复或名不副实的条目：
   - 细胞通讯的 `commot` 和 `commot_lr_coexpression` 是同一个 8 对配受体的占位适配器，还占着先验第 3 和第 6；真正的 COMMOT 排第 9。
   - GRN 的 `pyscenic` 和 `arboreto` 跑的是同一个 GRNBoost2。
3. 空间域识别：24 个 runner 里 20 个能跑，但运行时池只有 4 个，其中 novae 的 ARI 只有 0.138、BANKSY 0.323；而 SEDR（约 0.49）、ADEPT 等较强的工具运行时到不了。扩池被决策 2 冻结，要不要重开需要你决定。
4. 跑得通但没法按比例或标签打分：SpiceMix（输出未命名的潜因子）、Berglund（部署配置下因子分不开）、CellTrek（不给标签）、SpatialDM（没有显著性判定）。
5. 不用你给的参考：celldex、sctype。重写版而非原包：NMFreg。本机版本和基准不同：SPOTlight。
6. 太慢：spatalk、gpcounts、spatialpca 在矩阵里没跑完；SPARK、SpatialDE、nnSVG、BayesSpace 因计算预算被优化阶段排除；staligner 刚好卡在上限附近。

---

## 第三部分　缩写与口径

### 路径缩写（统一前缀 `/mnt/f/Resource/SpatialExplorer_Standalone/`）

| 缩写 | 路径 |
|---|---|
| SP | `src/spatial_explorer/agent_runtime/selection_policy.py` |
| AA | `src/spatial_explorer/agents/analyst_agent.py` |
| OR | `src/spatial_explorer/agents/orchestrator.py` |
| TP | `src/trace_st/routing/tool_pool.py` |
| FR | `src/spatial_explorer/agent_runtime/fidelity_resolver.py` |
| QCa / SVa / CTa / DCa / CCa / PWa / GRa | `src/spatial_explorer/core5/{qc,svg,cell_type,deconvolution,cci,pathway,grn}_adapters.py` |
| RN | `baselines/runners/` |
| TJ | `src/spatial_explorer/tool_registry/tools.json` |
| IN | `docs/tier2/integration_20260923.md` |
| SDF | `docs/tier2/SDD_DLPFC12_FINAL.md` |
| headline | `docs/tier2/headline_table.md` |
| headline_methods_draft.md | `docs/tier2/headline_methods_draft.md` |
| PR | `docs/tier2/prereg/` |
| MX | `outputs/tool_matrix_20260923/SUMMARY.md`（不入库） |

### 环境缩写

| 缩写 | 含义 |
|---|---|
| 主 | `~/envs/spatial-explorer` |
| R 桥 | 宿主 PATH 上的 `Rscript`，可用 `SPATIAL_EXPLORER_RSCRIPT` 覆盖（`src/spatial_explorer/bridges/r_bridge.py:30`） |
| QC-R | 在 R 4.6 专用库、bioconda2、`conda run -n r_spatial` 三者中自动选一个（QCa:23-27,175-290） |
| r_spatial | conda 里的 R 4.3（RN/r_tool_runner.py:24-31） |
| legacy_pyg / modern_pyg / mender_env / nicheformer_env / cellcharter_env | `~/miniforge3/envs/` 下的独立 conda 环境（`scripts/verify_tool_matrix.py:224-230`） |

### 口径说明

- **矩阵**：`scripts/verify_tool_matrix.py`。每个功能只用一个小基准，`--fidelity none`，即模板自带的冒烟默认值，比部署路径还轻。PASS 的意思是适配器产出了结果、没有触发兜底，不代表结果好（`scripts/verify_tool_matrix.py:4-12`）。
- **矩阵计时**包含数据加载和缓存写入；通路的计时还包含前置的 SVG 步骤（`scripts/verify_tool_matrix.py:157-178`）。
- **空间域识别的矩阵**只跑 1 次重启（`scripts/verify_tool_matrix.py:256-257`），单工具超时 1800 s；正式测量是 5 次重启。
- **先验·名次**：BASE_PRIORS 加上 RESOURCE_RISK_PENALTIES 后的分数和排名（SP:159-260,324-337）；同分时按工具名字母序。
- **"文献"一栏**只抄 TJ 或 runner 文件头里自己写的年份和期刊；没写的标"仓库未写年份"或"不在 TJ"，留给文献核对时补。
- **O1–O3 的格子数**是 2026-09-24 05:56 前后查看 `outputs/` 的快照，那些车道还在跑。
