# SpatialExplorer — 核心创新点陈述(Innovation Statement)

> 定位文档 · 2026-06-27 · 经 run19 官方基准 + opus-4-8 消融实验确证。
> 配套证据:`run19_final_results.md`、`benchmark_9_datasets.md`、`phase24_three_capability_scorecard.md`。

## 0. 一句话
**一个自主 LLM Agent,在陌生数据、无 ground truth、无排行榜的条件下,端到端完成 8 个空间转录组功能,并能盲态做出专家级的"选工具 + 配参数 + 估信心"决策,达到 SOTA 水平。**
指标只是能力的"合格证",不是目标本身——真实部署里根本没有参照答案。

## 1. 核心创新 = 盲态三能力(均经 run19 实证)

### ① 盲选工具(blind tool selection,按数据特征)
DataScout 先分析数据特征(拓扑/尺度/稀疏度/平台),Agent 据此**在无 GT 的情况下为每个功能选出 SOTA 级工具**。
- 实证:SDD 在 12 片 DLPFC 上 **11/12 片盲选即 oracle**;**oracle 恢复率 95.9%**;graphst/banksy/stamapper/spatialdwls/commot 全部自主选对。
- 这是"现实部署"真正缺的能力:没有真值时,谁来替你选对方法。

### ② 自适应配置 + 自我验收(零下行,zero-downside)
按数据规模套用论文级配置;**只有当一个"校准过的盲态信号"确证更优时才偏离默认,否则退回默认——保证永不变差。**
- 实证:SDD **12/12 退默认**(盲调参存在天花板,诚实承认);cell_type / deconv **3/3 正确接受论文配**。
- 关键:这不是"暴力调参刷分",而是"安全地只采纳被验证的改进"。

### ③ 校准(calibration)
盲态自信与真实质量对齐,并能识破不可信信号。
- 实证:抓住"池化相关性陷阱"(emb_sil 池化 0.77→within-slice 0.13)与"跨数据集 Goodhart"(js_align 在 retina 失效被拒)。

## 2. 不是什么(边界澄清,防止误解 claim)
- **不是**"用 AI 把算法调到超越所有 SOTA"。盲态调参超越 SOTA 存在天花板,且对着 benchmark 目标硬调 = GT 泄露/刷分(红线),**刻意不做**。
- **不是**"靠更强的大模型刷高分"——见 §3 消融。
- **是**"无 GT 下,盲态选对 + 安全自适应 + 校准 = 达到 SOTA 水平"。复现 GraphST 是靠**运行** GraphST = match,不吹成 beat。

## 3. opus-4-8 消融:负结果反而强化卖点
把编排大脑 sonnet-4-6 → claude-opus-4-8,在两个最弱数据集重跑:
- CCI-MOSTA 0.4638→0.4333(略降);cell_type-hypo 0.8578→0.8637 Acc 但 macro-F1 0.6385→0.5841(净持平);**盲选工具/ SVG 完全不变**——全在 run-to-run 噪声内。
- 结论:**指标由生物工具 + 确定性论文配 + PAS 盲选决定,换更强的 LLM 撬不动。**
- 意义:证明产品价值**不来自"堆一个更强大脑暴力刷分",而来自盲态方法学纪律**——这恰好排除了审稿人最警惕的"换大模型即刷分"水分。

## 4. 诚实主张(headline claim)
> *A blind LLM agent that, with no ground truth and no leaderboard, reliably selects the SOTA-level tool for each spatial-transcriptomics function, safely adapts its configuration with zero downside, and is calibrated about its own confidence — reaching SOTA-level performance across 8 functions.*

run19 合格证:9 基准 **5 超/平 · 3 可辩护落后 · 1 deferred**;盲跑**匹配 SOTA、信息允许处可超**(SDD DLPFC-12 0.5814>0.557),不行处**安全退默认**。

## 5. 真正的提升杠杆(给下一步定方向)
弱项(deconv/CCI-MOSTA)的天花板在**方法/生物层**(marker 选择、发育数据召回),**不在换模型、也不在盲调参**;对着 benchmark 硬提 = 刷分红线。
→ 让创新更有说服力的方向 = **R3 校准广度**:在 5+ 数据集/功能上证明盲选+校准可泛化(NM 的 money figure),而非追单点分数。
