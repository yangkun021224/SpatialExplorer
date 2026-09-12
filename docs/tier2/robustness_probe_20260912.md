# 四路径健壮性探测 — 2026-09-12

在铺完整 19 片之前跑的四个数据集，每个覆盖一条十二片 DLPFC 从未触及的代码路径。
产物在 `outputs/robustness_probe_20260912/`，脚本 `scripts/robustness_probe_20260912.sh`。

**结果：4/4 全部 rc=0，22 张 4K 图零失败，零崩溃。**

## 为什么必须先跑这个

τ 的适用域判定**设计成域内静默**——DLPFC 全部在拟合域内，所以**任何 DLPFC 运行都无法证明它工作**。
该特征当时有 10 个通过的单元测试，却**从未在真实运行里被观察到触发**。
retina 和 ipmn 正是 τ 拟合时被明确排除的三个数据集中的两个。

## 逐片结果

| 数据集 | 耗时 | 平台池 → 盲选 | ARI | τ 适用域 | 秩否决 | 整体置信度 | 图件 |
|---|---|---|---|---|---|---|---|
| `celltype_merfish_retina` | 2247s | banksy | 0.3401 | **`excluded_at_fitting`** | passed 0/6 | low | 5 / 0 失败 |
| `starmap_benchmarkst` | 1231s | banksy+graphst → banksy | **0.5734** | 域内（静默） | passed 1/6 | low | 5 / 0 失败 |
| `seqfish_plus_deconv` | 1572s | graphst+stagate → stagate | — | **`unseen`** | **FAILED** 0/4 | low | 6 / 0 失败 |
| `ipmn_hg1_cci` | 1860s | graphst+stagate → graphst | 0.0426 | **`excluded_at_fitting`** | passed 1/5 | **medium** | 6 / 0 失败 |

对照基准：`starmap` ARI 0.5734 vs 论文目标 0.307（STAGATE, BenchmarkST STARmap），**+0.2664**。

## 一、τ 适用域：三种状态全部实战触发

| 状态 | 数据集 | 日志中给出的理由（逐字来自校准脚本 `GT_TAG`） |
|---|---|---|
| `in_domain` | starmap | （静默，无输出） |
| `excluded_at_fitting` | retina | 真值是细胞类型标注，不是域划分 |
| `excluded_at_fitting` | ipmn | **真值语义不明，宁可排除也不猜** |
| `unseen` | seqfish+ | 不匹配校准集中任何一项，阈值未被证明可迁移 |

两点值得单独记下：

**① `unseen` 与 `excluded_at_fitting` 措辞不同，因为它们是两种不同的无知。**
一种是「看过它、判断它不该进」，另一种是「根本没见过」。系统没有把两者压成一句笼统的「不适用」。

**② 校准时的克制被原样带到了使用现场。**「宁可排除也不猜」是当初做校准时的一个决定，
一年后它未经改写地出现在运行日志里，成为最终用户看到的解释。

## 二、封顶逻辑的精确性：ipmn 的 `medium` 是指纹

τ 的设计是**封顶在 medium**，不是**强制降到 low**。四片里：

- retina / seqfish+ → 证据本身弱，独立落到 low
- **ipmn → 证据足以支撑更高，被封顶挡在 medium**

若该特征是一刀切降级，ipmn 也会是 low。**`medium` 这个值本身就是封顶逻辑真正在起作用的证据。**

## 三、秩否决判 FAILED，且未越权

`seqfish_plus_deconv` 上出现了第一次真实的 FAILED：

```
[Context] rank veto on 'stagate_domains': FAILED (0/4 domains individually supported)
...
Steps: 6/6 completed        ← 流程照常完成
```

`VETO_GATING_DOMAIN` 为空集，所以否决只报告、不干预。这正是
`trace_st_veto_gating_evidence.md` 记录的实测结论（axis-2 超出量 vs ARI 的
Spearman ρ = −0.427，p = 0.167，n = 12，**符号为负**；并误判 151674/151675 两片健康切片）
所要求的行为。**保留它的声音、收回它的权力**，在这一片上第一次显出价值。

seqfish+ 只有 71 个点、4 个域，统计功效本就极低，打不过 20 个对照是合理的。

## 四、附带发现：OPT-17 退化过滤首次实战

`seqfish_plus_deconv` 上 graphst 输出了**单域平凡解**：

```
graphst_domains: n_domains=1   最大域占比=100%（全部 71 个点）→ PAS = 0.000
stagate_domains: n_domains=4   最大域占比=70.4%          → PAS = 0.155
[Context] Best domain col: 'stagate_domains'
```

**PAS 存在一个已知失效模式：退化划分拿到数学上的完美分数。** 只有一个域时不存在跨域邻居对，
PAS 必然为 0。`orchestrator.py:2503` 的 OPT-17 先过滤掉 `n_domains < 2` 再取最小 PAS，
挡下了这个假满分。该防线此前只有代码与注释，**这是第一次被观察到实际拦截**。

## 五、starmap 为何整体是 low（查证结果，非推测）

整体置信度取各功能的最低值。starmap 的六项：

| 功能 | 置信度 | 原因 |
|---|---|---|
| quality_control | 🟡 Medium | bounded/smoke-scale |
| **spatial_domain_detection** | **🟢 High** | 域内，正常放行 |
| spatial_variable_genes | 🟢 High | — |
| **pathway_enrichment** | **🔴 Low** | **无通路通过 FDR<0.05 — 空富集** |
| cell_communication | 🟡 Medium | proxy 路由 |
| gene_regulatory_network | 🟢 High | — |

**降级来自通路富集的空结果，与 τ 无关。** STARmap 是靶向 panel（约 1000 基因），
通路富集找不到显著项是该平台的真实限制。系统如实报告了这一点，没有粉饰。

## 已验证的路径矩阵

| 路径 | 覆盖 |
|---|---|
| Visium 域检测（graphst+stagate） | DLPFC ×2 次运行 |
| MERFISH 细胞类型（banksy） | retina |
| STARmap（banksy+graphst） | starmap |
| 反卷积 | seqfish+ |
| 细胞通讯 | ipmn |
| τ 三种状态 | 全部 |
| 秩否决 passed / FAILED | 全部 |
| OPT-17 退化过滤 | seqfish+ |
| 4K 图件（quality=medium） | 22 张，0 失败 |

## 一个未处理项

`ipmn_hg1_cci` 的日志里有一条 LiteLLM 报错，出现在图件 VLM 解读阶段。该片仍
`rc=0`、6/6 步完成、6 张图全出（`vlm=4` 表示 4 张完成解读）。未阻断流程，
**未进一步定位**；记在此处而非略过。
