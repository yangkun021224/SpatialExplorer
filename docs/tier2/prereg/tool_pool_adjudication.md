# 预注册：工具池裁定（2026-09-21）

**在重算任何 ARI 之前写定。**

## 一、要裁的是什么

`tool_pool_leak_20260920.md` 记录：DLPFC-12 的 0.5786 依赖工具池 `{graphst, stagate}`，
该池来自 `analyst_agent.py:2780` 的硬编码表，其 docstring 自述
"partly by ARI measured on this project's own slices … the selection leak the protocol exists to prevent"。
而合法推导（`analyst_agent.py:2701` → `trace_st.routing.tool_pool`）给出 4 个工具，重算为 0.4502。

**差 0.1284，跨越"高于/低于文献单方法基线 0.55"。**

## 二、裁定规则（本次唯一依据）

**合法工具池 = `_derived_tool_pool()` 的返回值，不作任何人工覆盖。**

理由是**机制层面可证**，不是偏好：

1. `ToolProfile`（`tool_pool.py:52`）的 docstring 明写：
   > "Deliberately carries no accuracy, score or rank: a field of that kind would let a
   > quality judgement -- which cannot be made without labels -- back into a decision
   > that has to be made without them."
   该数据结构**在类型层面就不承载精度**。

2. `applicable()`（`tool_pool.py:86-114`）的全部判据：
   平台支持 / `min_spots` / `max_spots` / `requires_he_image` / `requires_reference_scrna`。
   **无一涉及精度。** GPU 需求被明确降级为成本因子而非否决项，并注明理由
   （"an observation of the tool completing here outranks it"）。

3. `select_tool_pool()`（`:117`）的排序依据是 **family + 实测 `cost_seconds`**，
   并支持 `cost_ceiling_seconds` 按**实测耗时**拒绝（注释举了 SPARK 跑 67 分钟不返回的实例）。
   同样不涉及精度。

4. 相对地，硬编码兜底表**自述**含 ARI 泄漏。两者不在同一可信层级。

## 三、禁止事项

1. **不得**在裁定过程中查看、引用或推理任何 ARI / NMI / 逐片分数。本文写定时尚未重算。
2. **不得**因推导结果"看起来不合理"而人工增删工具。推导给几个就是几个。
3. **不得**调 `budget`、`cost_ceiling_seconds` 等参数去改变池的大小。一律用生产默认值。
4. 若推导结果与 0.5786 的池不同（预期如此），**必须**按推导结果重算并对外更新，
   即使数字变差、即使由此低于文献基线。
5. 重算只换池，**其余一切不变**：同一份 180 格矩阵、同一 min-PAS 规则、同一 rep 范围。

## 四、预先写下的预期（对错都留档）

- **预期 1**：推导池 = `[graphst, stagate, banksy, novae]`（依据 run20 日志中 12 片 DLPFC 全部打印该结果）。
- **预期 2**：重算后的 DLPFC-12 均值 ≈ 0.4502（依据 `tool_pool_leak_20260920.md` 已做的同口径重算）。
- **预期 3**：该数**低于**文献单方法基线 0.55，也低于逐片最佳 0.5790 / 0.5961。

若预期 1 被证伪（推导给出别的池），以推导为准，本文原样保留。

## 五、产出

1. 推导池的逐工具 `explain` 记录（保留/剔除及理由），落盘为证据。
2. 按该池重算的 DLPFC-12 逐片与均值。
3. 据此更新 `SDD_DLPFC12_FINAL.md`：撤下待复核警示，换成裁定结论。

---

# 裁定结果（2026-09-21，执行后写入）

## 一、裁定池

调用**生产函数本身**（`AnalystAgent._derived_tool_pool`，不复刻逻辑），
输入 DLPFC 151673 真实剖面（visium / 3639 spots / 33538 genes / 有 H&E / 无 GPU / 无参考 scRNA）：

```
★ 推导池            = ['graphst', 'stagate', 'banksy', 'novae']
  可容许集(budget=99) = ['graphst', 'stagate', 'banksy', 'novae']   （同上，未被预算截断）
  硬编码兜底表返回     = ['graphst', 'stagate', 'banksy', 'novae']   （因其先试推导，推导成功）
```

**预期 1 证实。**

## 二、一个比预期更强的发现

硬编码兜底表 `_fallback_verified_direct_tools` 的返回值**也是这 4 个**——因为它
第一步就调 `_derived_tool_pool`，而推导对 Visium 成功了。

**这意味着：在当前生产代码里，那份自述含泄漏的硬编码表，对 Visium 根本走不到。**

那么 `{graphst, stagate}` 从哪来？——写死在**分析脚本** `scripts/blind_vs_truth_k.py:19`
的 `POOL = ("graphst", "stagate")`。

> **定稿的 0.5786 所用的工具池，生产流水线在任何代码路径下都不会给出。**
> 它只存在于那一行分析脚本里。

## 三、按裁定池重算（真值 K 口径）

同一份 `outputs/tool_dataset_matrix/`（180 格）、同一 min-PAS 规则、同一 rep0-2，**只换池**：

| 切片 | ARI | 选中 |
|---|---:|---|
| 151507 | 0.4064 | banksy |
| 151508 | 0.3525 | banksy |
| 151509 | 0.5100 | graphst |
| 151510 | 0.4819 | graphst |
| 151669 | 0.2489 | banksy |
| 151670 | 0.2830 | banksy |
| 151671 | 0.6429 | graphst |
| 151672 | 0.6706 | graphst |
| 151673 | 0.2998 | banksy |
| 151674 | 0.5577 | graphst |
| 151675 | 0.3760 | banksy |
| 151676 | 0.5733 | graphst |

**均值 0.4502 ｜ 中位数 0.4441 ｜ 最差 0.2489**

**预期 2、3 均证实**：0.4502 低于文献单方法基线 0.55，也低于逐片最佳
（BenchmarkST 0.5790 / Descoeudres 0.5961）。

## 四、机制

PAS 在 12 片中有 **6 片**选中 banksy，而 banksy 在这些片上是 0.2489–0.4064，
graphst 是 0.5577–0.6706。这与仓库既有实测一致
（`_derived_tool_pool` docstring：**"|rho| < 0.12 for every truth-free criterion tried
against tool quality"**）——盲态判据本来就无法预测工具好坏。

## 五、盲态 K 口径尚不能重算（如实记录）

`outputs/blind_k_dlpfc12/` 只有 graphst 与 stagate 两个工具，**缺 banksy 与 novae 全部 12 片**。
故 0.5027 这个数同样建立在 2 工具池上，**在补齐之前不得引用**。
已启动 `scripts/blind_k_pool_supplement.py` 补 24 格（12 片 × 2 工具 × rep0，
K 用已存档 K̂，口径与既有格一致）。补齐后一并更新。

## 六、结论

**裁定：合法工具池 = `[graphst, stagate, banksy, novae]`。**
**DLPFC-12 真值 K 口径 = 0.4502**，此前的 0.5786 作废。

本裁定全程未查看任何 ARI：池由生产推导给出，推导的判据（`applicable()`）只含
平台 / spot 上下界 / H&E / 参考 scRNA 需求，排序只用 family 与实测耗时，
`ToolProfile` 在类型层面即不承载精度。
