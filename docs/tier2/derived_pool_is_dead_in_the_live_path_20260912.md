# 「工具池按声明推导」在实跑路径里没有生效——同一个坑，第二次

写于 2026-09-12，在共识验证跑完之后、盲跑之前。**这一条是对我自己先前汇报的更正。**

## 一、我先前说了什么

我在汇报里把「工具池不再是人写的名单，改为按每个工具自己声明的适用条件推导」
列为本次融合的**第一条优势**，并给了这张表：

```
visium  → graphst, stagate, banksy, novae
merfish → banksy, novae          (graphst 被拒绝)
starmap → banksy
```

这张表是真的。**但它是直接调用 `_fallback_verified_direct_tools` 得到的，
不是实跑路径产生的。**

## 二、实跑日志说了什么

`outputs/consensus_verify_20260912/dlpfc151673_visium/run_log.txt` 里：

- **`[TRACE-ST] tool pool derived from declared requirements:` 这一行一次都没有出现。**
- 空间域那一步的工具是 `Tools: graphst, banksy, stagate, spagcn`。

四个名字来自 ToolSelector / 计划文本，不是推导。

## 三、为什么没走到

`AnalystAgent._direct_tools_for_step`：

```python
selected  = cls._selected_direct_tool_ids(step)
mentioned = cls._mentioned_direct_tool_ids(step, selected)
if mentioned:
    return mentioned[:cls._DIRECT_TOOL_MAX_GENERIC]   # ← 在这里就返回了
platform_defaults = cls._fallback_verified_direct_tools(platform_context)  # 到不了
```

计划文本里写着工具名，`mentioned` 非空，函数**在算 `platform_defaults` 之前就返回了**。
推导池是死代码。

## 四、这是同一个坑的第二次

上一次是 `profiles_from_registry` 读 `entry["platforms"]`——150 条注册表里没有一条带这个键，
于是"按平台过滤"过滤了个寂寞。我修掉了它，还在测试文件开头写了一句：

> 「写的是行为而不是实现：一个只断言函数存在的测试，在平台过滤是死代码的那个分支上照样通过。」

**然后我自己犯了同一类错。** 我的测试直接调 `_fallback_verified_direct_tools` 和
`select_tool_pool`，它们当然通过；**没有一条测试走 `_direct_tools_for_step` 这个真入口。**
函数正确、被绕过，测试全绿。

## 五、这条依赖到底是什么

`mentioned` 里的工具名是**大模型写进计划文本的**。大模型知道 graphst 和 stagate，
是因为它们在 benchmark 排行榜上——**这正是 TRACE-ST 的 `tool_pool.py` 要拆掉的那个依赖**，
只是换了个入口重新进来。

## 六、现在怎么做（顺序是定死的，不因结果调整）

1. **盲跑照原样先跑。** 预注册四写死了「同片同命令，只多 `--treat-unlabeled`」，
   此刻改池会毁掉「唯一变量是 K 的来源」这个对照。盲跑测的是 K̂ 的代价，不是池。
2. 盲跑出数之后，**再修 `_direct_tools_for_step`**：推导池在前、计划文本提到的在后，
   去重后按上限截断。推导出来的工具**保证进池**，计划文本想要的也不丢。
3. 新测试必须打在 `_direct_tools_for_step` 上，**不许再打在 fallback 上**。
   并且要做变异测试：把合并改回早返回，测试必须失败。
4. 修完**单独再跑一次**，与盲跑对比，量出「池从 2 个变成 4 个」值多少分。

## 七、在这之前，先前那句汇报作废

在第 2 步完成并有实跑日志证明之前，**「工具池按声明推导」只成立于单元测试，
不成立于产品路径**。记分卡和任何对外材料都不得写它。

---

## 附：还有第二道闸，而且它卡在曲线最低点

写于同日，在读 `tool_pool.py` 的预算论证之后。

`_direct_tools_for_step` 的早返回只是第一道闸。第二道是：

```python
_DIRECT_TOOL_MAX_GENERIC = 2
```

**即使推导池走到了这一行，也会被截成 2 个。** 实测印证：

```
derived  = ['graphst', 'stagate', 'banksy', 'novae']     ← 推导出四个
live now = ['graphst', 'stagate']                         ← 实跑拿到两个
```

这个 `2` 是老设计「平台池 ≤2 工具」的残留，是一个写死的自由参数。

### 为什么这不是小事

TRACE-ST 在同一个文件的文档字符串里，给了按池大小的实测曲线（**真值只用于报告**）：

| 池大小 | 1 | 2 | **3** | 4 | 5 |
|---|---|---|---|---|---|
| 平均 ARI | 0.512 | **0.525** | **0.5725** | 0.5713 | 0.5697 |

**2 → 3 是 +0.047。** 这比本项目里任何一处的增益都大——共识对最好成员的 +0.0073、
对 run19 的 +0.0217，都不到它的一半。而 3 → 5 只有 −0.003，**在噪声里**。

也就是说：**我们的实跑路径恰好卡在这条曲线的最低段，而且是被一个写死的 2 卡住的。**

### 预算这个数本身站不站得住

TRACE-ST 自己的结论是**不 load-bearing**：

> 「无标注地做：按下面的顺序逐个加工具，每一步问「产出的划分是否动得比池自身的重采样抖动更远」，
> 八片设计集在 2, 2, 3, 3, 4, 4, 4, 5 处饱和，照这个停止规则得 0.5726，固定预算五得 0.5697。」

所以 5 不是调出来的，换成一条**只读数据的停止规则**结果几乎一样（+0.0029）。
**这条依赖是干净的。** 卡住我们的不是 5，是 2。

### 修法（顺序不变，仍在盲跑之后）

1. 推导池在前、计划文本在后，合并去重。
2. **推导出来的池不再二次截断**——预算已经由推导自己施加过一次，
   在外面再套一个更小的写死上限，等于把预算论证作废。
3. `_DIRECT_TOOL_MAX_GENERIC = 2` 只保留给「推导不可用、只能吃计划文本」的退路。
4. 新测试已写好并且**此刻是红的**（`tests/trace_st/test_pool_reaches_the_live_path.py`，
   2 失败 / 4 通过），打在 `_direct_tools_for_step` 真入口上。修完必须转绿，
   并做变异测试：改回早返回，测试必须重新变红。

### 一句必须写清楚的话

上面那张 0.512/0.525/0.5725/… 的表是 **TRACE-ST 在它自己的八片设计集上量的**，
不是我们的数。它给的是「值得修」的理由，**不是我们修完会得到的数字**。
我们的数字要靠第 4 步之后单独跑一次拿到。
