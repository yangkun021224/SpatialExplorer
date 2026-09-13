# 盲跑验证：不知道类数值多少分，以及共识有没有赢过 PAS 选择

写于 2026-09-13 凌晨。命令与 k=7 已知那次**完全相同，只多一个 `--treat-unlabeled`**，
所以唯一变量是 **K 从哪来**。

---

## 一、先确认这次是真盲的

两条泄漏通道都在实跑日志里确认关闭：

```
[treat-unlabeled] 'dlpfc151673_visium': deployment mode. ground_truth_col='original_domain'
nulled AND dropped from obs; paper_summary replaced by tissue_context ...
...
obs columns: ['barcode', 'row', 'col', 'imagerow', 'imagecol', 'slices']
```

`original_domain` **不在模型看到的摘要里**，`paper_summary` 里也没有「7 manually annotated regions」。
真值只存在于源文件，流程一次都没打开它。打分在跑完之后按 barcode join 回来。

## 二、K̂ 在实跑管线里第一次被验证

```
[TRACE-ST] domain count from gap statistic: k=4 ladder=[3, 4, 5] (was 2 from blind_silhouette)
```

`khat_estimator_status_20260912.md` §四③ 说过：`--benchmark` 模式下 K̂ 分支主动跳过，
**此前所有跑批都没验证过它**。这一行是第一次实跑证据。

**括号里那句是意外收获**：这一片上，原来的盲路径（DataScout silhouette）给的是 **k=2**。
TRACE-ST 说「silhouette 规则几乎处处返回 2」，**在我们的数据上现场复现了**。

## 三、结果

```
column                 k_pred  k_truth      ARI      NMI
consensus_domains           4        7   0.5728   0.6953
graphst_domains             4        7   0.5531   0.6940
stagate_domains             4        7   0.3102   0.5189
```

与 k=7 已知那次对照（同片、同池、同共识算法、同种子）：

| | k=7 已知 | 盲跑（K̂=4） | 差 |
|---|---|---|---|
| **consensus** | **0.6550** | **0.5728** | **−0.0822** |
| graphst | 0.6477 | 0.5531 | −0.0946 |
| stagate | 0.5850 | 0.3102 | −0.2748 |

**知道类数值 0.0822 ARI。** 这是这次要量的数，量到了。

## 四、共识赢过了 PAS 选择——而且是在盲条件下

流程自己报的 PAS（越低越好）：

```
graphst_domains=0.006   stagate_domains=0.021   consensus_domains=0.012
```

**PAS 排 graphst 第一。** 老的「池内 min-PAS 选一个」规则会交出 **graphst = 0.5531**。
新架构交出的是 **consensus = 0.5728**。

**盲条件下，共识比 min-PAS 选中的那个高 +0.0197。**

这正是 TRACE-ST 那句话的现场版：选择有天花板，共识不受这个天花板约束。
而且这一片把机制显示得很清楚——stagate 在 k=4 处塌到 0.3102，
比 graphst 低 0.24，**共识没有被这个坏成员拖下去，反而高于两者**。

### 但 n=1，这不是验证

**更正一处我先前的说法。** 我多次用「stagate 的运行间波动 0.0156」来说明 +0.0197 落在噪声里。
那个数**在仓库里找不到出处**，而且与实测矛盾：`freeze_verify` 对同一片跑了两次
（2026-09-12 02:46 与 03:56，相隔 70 分钟），**ARI 逐位相同，都是 0.6477**。

**同配置重跑的波动是零，不是 0.0156。** 所以 +0.0073 和 +0.0197 不是"噪声里的数"，
它们是这一片上精确可复现的差值。

**不确定性在切片之间，不在运行之间。** n=1 仍然证明不了共识优于选择——
需要十二片看它是否稳定成立，而不是看它是否大于重跑抖动。

## 五、按预注册走

`prereg/khat_response_rule.md` §四 的表（写于看到这个数**之前**）：

| 盲跑 consensus ARI | 结论 | 动作 |
|---|---|---|
| ≥ 0.6550 | 偏差没伤到共识 | 进 19 片基线 |
| **0.55 – 0.6550** | **有代价但可接受** | **如实记录代价，进 19 片基线** |
| < 0.55 | K̂ 是瓶颈 | 仍照跑 19 片并如实报告 |

**0.5728 落在中间一档。动作是：记录 −0.0822 这个代价，进 19 片基线。**
**不动估计器。** 这是预注册定的，不是我看到数字之后选的。

## 六、还没量的、以及下一步

**① silhouette 的 k=2 值多少分？** 括号里那句说明老盲路径会在 k=2 上跑。
这一片的 k=2 成绩**没有量**——要量必须真的在 k=2 上跑一遍两个工具再打分。
在说「K̂ 比 silhouette 好多少」之前，这个数必须先有。**不许估。**

**② 下游用的是 graphst，不是共识。** 日志里：
```
CCI_CELLTYPE_WIRED: col=graphst_domains -> cell_type (n=3611)
```
共识列产出来了，**但下游细胞通讯那一步接的是 graphst_domains**。
这可能是第三个「函数正确、被绕过」的例子。**待查**，查清之前不下结论。

**③ 池的两道闸还没修。** 见 `derived_pool_is_dead_in_the_live_path_20260912.md`。
本次盲跑仍然是 2 个工具 × 3 个梯级 = 6 个划分。修完要单独再跑一次量差值。
