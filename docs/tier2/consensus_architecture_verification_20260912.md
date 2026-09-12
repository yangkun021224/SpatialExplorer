# 共识架构首次端到端验证（进行中）

写于 2026-09-12。记录 TRACE-ST 去依赖架构接入后的第一次真实运行。

## 运行

`dlpfc151673_visium --core8-pipeline --benchmark`，代码为 `bb2d6f6`。
分析流水线 **6/6 完成，2186 秒**。

## 确认在真实流程里工作的部分

```
GRANULARITY_LADDER: [6, 7, 8]
DIRECT_TOOL_START: graphst (k=6) / (k=7) / (k=8)
DIRECT_TOOL_START: stagate (k=6) / (k=7) / (k=8)
CONSENSUS_DOMAINS: from 6 partitions over 2 tools and 3 granularities at k=7
[Context] Produced columns: ['graphst_domains', 'stagate_domains', 'consensus_domains']
[Context] Best domain col: 'consensus_domains'
CCI_CELLTYPE_WIRED: col=consensus_domains -> cell_type (n=3611)
```

**共识列不只是产出了，它成了下游全部功能的输入。** 门控：ready 5 / proxy 1 /
blocked 2（细胞类型与反卷积因缺参考数据被正确阻断）。整体置信度 medium。

## 一个此前不理解的决策，已查清

共识的 PAS 是 0.012，比 graphst 的 0.010 **差**，却被选为报告列。
这不是我漏写的规则，也不是偏袒共识的特判，而是 `orchestrator` 既有的
**PAS 平局条款（分支 1a）**：两者相差 0.002，落在平局容差内，再由生物学标记一致性破平。

该条款自带实测依据，注释记录了它从「覆盖 PAS」收窄为「只破平局」的原因：

> The live DLPFC-151673 run showed biology overriding a clearly-more-coherent tool
> (graphst PAS 0.015) for a marker-consistent but worse one (stagate PAS 0.033).
> So biology now only refines among PAS-indistinguishable candidates.

**这条规则是先于本次改动存在的，不是为共识加的。** 记在这里是因为
「为什么 PAS 更差的列赢了」必须有答案，不能当成理所当然。

## 这次运行没有验证到的东西（重要）

**K̂ 估计器在 `--benchmark` 下根本没执行。** `ground_truth_n_classes=7` 存在
→ `n_classes_source="ground_truth"` → K̂ 分支的条件是 `in (None, "blind_silhouette")`，
主动跳过。这是**正确**的设计（不覆盖真值分支，上游注释写明
"the ground-truth branch above is untouched"），但后果是：

- 梯级 `[6,7,8]` 是回退算的 `{k-1,k,k+1}`，**不是 gap 曲线给的**
- 本次之前的所有跑批**都没有验证过 K̂**

要验证它必须走 `--treat-unlabeled` 或离线调用。已离线验过一次，结果与自检
详见 `khat_estimator_status_20260912.md`；十九片的偏差分布正在测
（`scripts/khat_vs_truth_probe.py`）。

## 一次自我更正

跑到 `Steps: 6/6 completed` 时我一度判定「ARI 没算、第四阶段没跑」。**那是错的**——
6/6 指的是分析流水线，之后还有出图与准确性验证两个阶段，当时进程仍在运行。
教训：进程未退出前读尾部日志，看到的是中间态。

## 待填

| 量 | 值 |
|---|---|
| run19 graphst | 0.6333 |
| 冻结前验证 graphst / stagate | 0.6477 / 0.6198 |
| **本次 consensus** | **（跑完后填入，不预判）** |

共识若低于成员最好值，按预注册判据如实记录并不采纳。架构是搬来的这件事
不构成为它说话的理由。
