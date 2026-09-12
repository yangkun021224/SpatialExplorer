# PAS 到底能不能挑对工具 —— 在我们自己的数据上量一遍

测于 2026-09-12，在决定是否拆掉 min-PAS 选择之前。

## 动机

TRACE-ST 的 `routing/tool_pool.py` 写着一句很强的话，它是整个「停止挑选、改用共识」
设计的依据：

> Selection by expected accuracy is not available. No truth-free criterion ranks
> tool quality -- **measured at |rho| < 0.12 within a slice**.

如果这句话在我们的数据上也成立，那 min-PAS 就是在读一个不存在的信号，应当拆掉。
所以先量，再动手。

## 做法

把手上每一次 ≥2 个工具跑成功的运行拿出来，配对该工具的**盲选 PAS**与它**实际拿到的 ARI**，
问两件事：PAS 最低的那个是不是 ARI 最高的那个；以及池内两两比较的方向一致率。
真值只用于回答这个问题，不进入任何决定。

## 结果（与 TRACE-ST 的说法不一致）

| run | section | PAS 选 | 实际最好 | 对? | 代价(ARI) |
|---|---|---|---|---|---|
| freeze_verify | dlpfc151673_visium | graphst | graphst | ✓ | 0.0000 |
| freeze_verify | dlpfc151673_visium_v2 | graphst | graphst | ✓ | 0.0000 |
| probe | celltype_merfish_retina | banksy | banksy | ✓ | 0.0000 |
| probe | ipmn_hg1_cci | graphst | graphst | ✓ | 0.0000 |
| probe | starmap_benchmarkst | banksy | banksy | ✓ | 0.0000 |
| **run19_frozen** | **dlpfc151507_visium** | **graphst** | **stagate** | **✗** | **0.0132** |
| run19_frozen | dlpfc151508_visium | graphst | graphst | ✓ | 0.0000 |

- PAS 选中实际最优：**6/7 = 85.7%**
- 累计代价 0.0132 ARI，平均每片 **0.0019**
- 池内成对比较 7 对：一致 6、相反 1，**Kendall tau-b = +0.714**

## 怎么读这个结果（不要过度解读任何一边）

**这不能推翻 TRACE-ST 的 |rho| < 0.12。** 三个理由：

1. **n = 7 对，太小。** 7 次里对 6 次，在「纯随机二选一」零假设下的单尾 p = 0.0625，
   **不显著**。
2. **我们的池只有 2 个工具。** 二选一时随机也有 50% 命中；TRACE-ST 的测量来自 5 工具池，
   成对数量高一个量级，分辨力完全不同。
3. **它测的可能不是同一个量。** `|rho|` 未注明是哪个统计量、在哪个池上、多少片。
   在拿到它的原始定义之前，把 +0.714 和 −0.12 直接对立是错的。

**能说的只有一句：在我们目前 7 次可比较的运行里，PAS 没有表现出「读不存在的信号」的样子。**

## 因此，拆掉 min-PAS 的理由必须重新陈述

不能再说「PAS 挑不准所以要拆」——手上的数据不支持这句话。真正站得住的理由是另外三条：

1. **平台池是硬编码的**（visium→graphst+stagate），来源是人看 benchmark 结果定的。
   **这是一条确凿的外部真值依赖**，与 PAS 准不准无关。
2. **τ = 0.0226 是在 7 个带标注数据集上拟合的。** 同样确凿。
3. **共识不受最好成员的上界约束。** 即使挑得很准，挑出来的也只是池里已有的某一个；
   共识合成的是池里任何成员都没有的划分。这是一条独立于「挑得准不准」的收益论证。

**第 1、2 条才是这次改造的根据；第 3 条是收益假设，需要按预注册去验。**

## 一条必须保留的观察

唯一挑错的那片（151507）也是十二片里**唯一一片盲选 ≠ oracle** 的（run19 口径同样如此），
代价 0.0132。它是真实存在的失败例，不该被 85.7% 的总体命中率盖住。
