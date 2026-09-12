# 流程讲解：从一个 h5ad 到一套分析产物

写于 2026-09-12。所有数字来自一次真实运行（`outputs/freeze_verify_20260912/dlpfc151673_visium_v2`，
耗时 1702 秒，6/6 步完成），不是设计意图的复述。

---

## 输入

一个 `.h5ad` 文件，里面只有两样东西：

- **表达矩阵** 3611 个点 × 33538 个基因
- **空间坐标** 每个点在切片上的物理位置

没有任何标注。**系统不知道哪里是第几层皮层。**

---

## 第一阶段 认识数据（约 30 秒）

### 平台与物种识别

从点数、密度、基因数推断 → `platform=visium`，`species=human`。

### 拓扑判断（DataScout）

算空间自相关，判断组织的整体形态：

```
Topology: layered (high confidence)
```

大脑皮层是分层的，肿瘤是分块的。这个判断会影响后面的工具选择和绘图几何。**全程不看标注。**

DataScout 同时给工具打分：

```
#1 STAGATE 7.90   #2 BANKSY 7.80   #3 SEDR 7.60   #4 CCST 7.30   #5 GraphST 7.00
```

**这里有一个必须写明的事实**：这个排名**不是最终的选择依据**。实际的工具池由平台先验硬编码决定
（Visium → graphst + stagate），DataScout 的排名只作为参考。2026-07-08 的定位修正已经把这一点
写进全部 tier-2 文档：**11/12 = oracle 的结果是平台先验带来的，不是 PAS 排序带来的**——
纯 PAS-argmin 跨全部工具反而输给固定默认值（iSTBench 0.4288 < Banksy 0.5718，p = 0.0036）。

---

## 第二阶段 规划（几秒）

分析拆成 6 步，每步配一组候选工具：

| 步骤 | 任务 | 候选工具 |
|---|---|---|
| 1 | 质量控制 | scrublet, scDblFinder, DropletUtils, SoupX |
| 2 | 空间域检测 | graphst, banksy, stagate, spagcn |
| 3 | 空间可变基因 | SPARK-X, Moran's I, Spanve, nnSVG |
| 4 | 通路富集 | GSEApy |
| 5 | 细胞通讯 | SpaCCI |
| 6 | 基因调控网络 | GRNBoost2, pySCENIC, GENIE3, CellOracle |

---

## 第三阶段 执行（约 25 分钟）

每一步同一个套路：

1. **大模型生成分析代码**（gpt-5.6-sol，xhigh 推理强度）
2. **真开一个 Jupyter 内核执行** —— 不是模拟，是真跑
3. **执行过程存成 ipynb** —— `sub_notebooks/step2_spatial_domain_detection.ipynb`，可逐格复查

### 第 2 步：工具怎么选（系统的核心）

**先跑，两个都跑。** GraphST 跑 5 次（种子 0–4），每次算一个 PAS：

```
GRAPHST_RESTART: seed=0 pas=0.0186 n_dom=7
GRAPHST_RESTART: seed=1 pas=0.0188 n_dom=7
GRAPHST_RESTART: seed=2 pas=0.0152 n_dom=7
GRAPHST_RESTART: seed=3 pas=0.0213 n_dom=7
GRAPHST_RESTART: seed=4 pas=0.0100 n_dom=7
GRAPHST_SELECTED: seed=4 pas=0.0100 of 5 restarts (blind PAS-best)
```

**PAS 是什么**：空间不一致度——相邻点被分到不同域的比例。越低说明域在空间上越连贯。
**算 PAS 只需要标签和坐标，不碰真值。**

**然后盲选：**

```
[Context] domain PAS (lower=better): graphst_domains=0.010, stagate_domains=0.031
[Context] Best domain col: 'graphst_domains'
```

真实场景里没有标准答案，只能靠「哪个结果更像真的组织结构」来选。这就是**盲选**。

事后对答案：graphst ARI = 0.6477，stagate ARI = 0.6198。**盲选选对了。**

> 五次重启按 PAS 取优**不是**被禁止的 best-of-N。禁止的是按真值挑。PAS 只读标签和坐标，
> 真值在这个环节根本不可达。但配置必须如实写成
> **"GraphST, 5 restarts, blind PAS-best"**，写成 "GraphST" 会误导复现者。
> 详见 `graphst_restart_reproduction.md`。

---

## 第四阶段 诚实性检查（TRACE-ST 融合进来的部分）

跑完不直接下结论，先过两道自我怀疑。

### 关卡一 秩否决

问：**这个结果会不会只是运气？**

做法：用同样的数据生成 20 个自造对照（随机重排标签、同尺寸随机几何切分），
要求真实结果**打败全部 20 个**才算通过。

如果结果纯属运气，它打败全部 20 个的概率恰好是 **1/21 = 0.0476**。

```
[Context] rank veto on 'graphst_domains': passed
          (2/7 domains individually supported; false-pass 0.047619)
```

**这个 0.0476 不需要任何校准集就能知道**——它由交换性直接推出。这是 TRACE-ST 最值钱的性质。

**但它目前只报告、不干预。** 实测它与真实质量的相关性：

- DLPFC 十二片上，axis-2 超出量 vs ARI 的 Spearman ρ = **−0.427**（p = 0.167，n = 12）——**符号是反的**
- 它否决了两片健康切片：151674（ARI 0.602）、151675（ARI 0.600）

> **一个没被证明能识别好坏的检查，没有资格否掉结论。**

所以 `VETO_GATING_DOMAIN` 是空集。证据在 `trace_st_veto_gating_evidence.md`，
空集本身是可审计的测量结果，不是遗漏。

### 关卡二 τ 适用域

置信度门槛 τ = 0.0226 是在**七个**数据集上拟合的：DLPFC、STARmap、her2st、MOSTA、
MERFISH s7/s8/s9。拟合时**明确排除**了三个：

| 排除的数据集 | 原因 |
|---|---|
| retina | 真值是细胞类型标注，不是域划分 |
| hypothalamic | 同上 |
| ipmn | 真值语义不明，宁可排除也不猜 |

把 τ 用到没拟合过的数据上，那不叫校准，叫**外推**。所以系统会先查适用域：

- **在域内**（如 DLPFC）→ 正常使用 τ，不输出任何提示
- **在域外**（如 retina / hypothalamic / ipmn）→ **置信度封顶在 medium**，理由写明：
  「这里没有任何东西被校准过来为它背书」

这就是 **框架拒绝为自己背书**。

> ⚠️ **重要**：正因为设计成「域内静默」，**这个特征在任何 DLPFC 运行里都不会打印**。
> 要看到它真的工作，**必须跑 retina / hypothalamic / ipmn**。
> 截至 2026-09-12，该特征已通过 10 个单元测试，但**尚未在真实运行中观察到触发**。

---

## 第五阶段 出图与报告（约 3 分钟）

**7 张 4K 图**，全部原生 3840×2160，无放大、无二次加工：

| 文件 | 来源 |
|---|---|
| `00_analysis_card.png` | PIL 确定性渲染（精确文字，无 AI 错别字） |
| `01_overview.png` | gpt-image-2 |
| `02_domains.png` | gpt-image-2 |
| `03_genes.png` / `04_genes_b.png` | gpt-image-2 |
| `05_pathway.png` | gpt-image-2 |
| `06_grn.png` | gpt-image-2 |

每张都带诚实声明：**"AI-generated from analysis findings - not raw microscopy"**。

> 出图档位是**网关相关的**，不能硬编码。实测本网关：`quality=high` 全部 503；
> `low` / `medium` / 不传都返回**真正的原生 4K**。现用 `medium`——它是本网关实际提供的最高档。

---

## 输出

```
<output-dir>/
├── main_notebook.ipynb          总 notebook
├── analysis_report.md / .json   分析报告
├── result.json                  结构化结果
├── predicted_visualization.png  顶层封面
├── predicted_visualizations/    7 张 4K 图 + manifest.json
├── sub_notebooks/               step1–step6，每步可复查
├── csv/                         qc / svg / pathway / cci / grn 五个 adapter_bridge
├── data/adata_cache.h5ad
├── figures/  scout_report.json  fidelity_resolution.json
└── run_log.txt                  完整日志
```

---

## 真值在哪里出现

**只在最后一步，只用来打分，从不参与任何决定。**

```
[4/4] Accuracy verification...
graphst_domains (7 domains): ARI=0.6477, NMI=0.7404, PAS=0.00997
stagate_domains (7 domains): ARI=0.6198, NMI=0.7215, PAS=0.031016
```

这是项目第一条红线。上面每一个选择——用哪个工具、哪个种子、信不信这个结果——
**全部在不知道答案的情况下做出**。真值只在最后打开信封对答案。

---

## 可复现性的真实边界（必须如实写明）

同一代码版本、同一环境下连跑两次：

| 量 | 第一次 | 第二次 | |
|---|---|---|---|
| graphst ARI | 0.6477 | 0.6477 | 逐位相同 |
| graphst PAS | 0.00997 | 0.00997 | 逐位相同 |
| stagate ARI | 0.6042 | 0.6198 | **有波动** |
| 盲选结果 | graphst | graphst | 不受影响 |

与 run19（2026-06-25）对比，同一片 graphst ARI 是 0.6333 vs 0.6477。

**结论**：可以冻结的是**代码与配置**，不是**数字**。跨环境重跑会得到一套新的基线数字，
这不是缺陷，但任何「复现 run19 原始数值」的说法都必须先说明环境。
