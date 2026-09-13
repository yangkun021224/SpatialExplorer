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
