# 预注册：细胞通讯通路 F1 打分器与论文对齐

写于 2026-09-23，**在按新规则计算任何分数之前**。

## 起因

`core5/cci_metrics.score_pathway_f1` 与 Benchmarking-CCI（Ku et al., Genome Biology 2026）有两处不一致：

1. **IPMN 真值没有分病变等级。** Additional file 2 Table S1 分三节——IPMN Associated Cancer（7 条）、
   IPMN High Grade（8 条）、IPMN Low Grade（3 条）——每节是该等级的文献支持通路（正文：cAMP 主要见于低级别，
   TGF-β 见于高级别与相关癌）。现有 `table_s1_pathway_truth.v1.json` 把三节合成一张 18 行、全部阳性的表，
   LG1 / HG1 / PDAC3 都用它打分。
2. **误报只在表内阴性行里数。** 打分器只遍历真值表的行，表外的预测通路完全不计；S1 没有阴性行，
   于是 IPMN 的精确率恒为 1。论文方法部分（Evaluation metrics, eq. 1）的定义是：
   "FP (false positives) are predicted interactions that … lack biological support in real datasets"，
   "In real datasets, true positives are defined as literature-supported pathway-level interactions"。

## 规则（数字出现之前定死）

记方法预测出的通路集合为 P（KEGG 富集后判为阳性的通路，产生方式不变），
表中标为支持的集合为 S⁺（S1：该等级那一节的全部通路；S2–S4：Indicator 为 Yes），
标为不确定的集合为 S?（Indicator 为 Unknown / Unkown / Not Directly）。

| 量 | 定义 |
|---|---|
| TP | \|P ∩ S⁺\| |
| FN | \|S⁺ \ P\| |
| FP | \|P \ S⁺ \ S?\|——预测了、没有文献支持的通路，**包括表外的**；表中明确标为不确定的两边都不计 |
| F1 | 2PR/(P+R)，P=TP/(TP+FP)，R=TP/(TP+FN)；TP=0 时 F1=0（论文同样处理） |

IPMN 样本与节的对应：`ipmn_lg1` → Low Grade，`ipmn_hg1` → High Grade，`ipmn_pdac3` → Associated Cancer。

**不确定项不计**这一点是本方的选择：论文没有写 Unknown 怎么算。两种替代口径（Unknown 记误报；表外不计）
都比本规则更依赖猜测，因此不采用，也**不会在看到分数后改选**。

## 判准与处置

- 这是打分器的正确性修复，不是调参：规则来自论文正文与表格结构，与任何方法的得分无关。
- 修复后对已有产物重新打分（C 阶段 9 个 CCI 数据集、D1），新旧数字并列记入进度文档，旧数字标注作废。
- 若新规则下某方法的 F1 与论文同方法数值差距变大或变小，都如实记录，不据此回改规则。
