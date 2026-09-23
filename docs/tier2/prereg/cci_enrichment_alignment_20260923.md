# 预注册（补充）：细胞通讯通路 F1 的富集步骤与论文对齐

写于 2026-09-23，**在按本规则计算任何分数之前**。承接 `cci_scorer_alignment_20260923.md`，
那份的计数口径（TP / FN / FP、不确定项不计、表外富集通路计误报）不变。

## 发现经过（如实记录）

第一份预注册只改计数口径，并写明"P 的产生方式不变"。按它重打分后，IPMN 的 F1 掉到 0.04–0.19，
原因是每个样本富集出 34–87 条通路。为了在进度文档里写清原因，回读论文方法段 *Pathway enrichment*，
发现 P 的产生方式本身就与论文不同。**发现的契机来自分数，但下面每一条改动都由论文原文决定，
与分数升降无关**；改动后分数可能升也可能降（见"预期"）。

## 论文原文（Ku et al., Genome Biology 2026, Methods: Pathway enrichment）

> For a given dataset–method combination, the input gene set was the union of ligands and receptors
> from L-R pairs meeting the method's significance threshold; the background set comprised all ligand
> and receptor genes that the method evaluated on that dataset. Gene identifiers were standardized to
> the appropriate human or mouse reference before testing. P-values were adjusted using the
> Benjamini–Hochberg procedure, and pathways with adjusted p-value smaller than 0.05 were retained.

官方仓库（`Benchmarking-CCI-main.zip`）只有各工具的运行教程，没有富集代码，因此以方法段为准。

## 现状与差异（只看方法输出，未碰真值）

| 环节 | 论文 | 现状 |
|---|---|---|
| 输入基因 | 全部达到方法显著阈值的配受体对 | 适配器输出表的前 50 行。显著的不足 50 行时用不显著的补齐（xenium5k_lung：27 行显著 + 23 行不显著）；高保真配置不截断时是全部行（D1：6111 行，其中 3538 行不显著） |
| 背景 | 该方法在该数据集上评估过的全部配体、受体基因 | 固定 20000（全基因组） |
| 基因名 | 标准化为人 / 小鼠基因符号 | CellChat 库的受体列是复合体名（`TGFbR1_R2`、`ACVR1_TGFbR`），被拆成 `TGFBR1`、`R2`、`TGFBR` 等；真正的符号在 `ligand.symbol` / `receptor.symbol` 列（MOSTA 44 个互作里 13 个受影响） |
| 校正与阈值 | BH，校正 p < 0.05 | 相同，不改 |

## 规则（数字出现之前定死）

1. **被评估集合**：方法在该数据集上检验过的全部配受体行。SpaCCI 取原始 `spacci_raw_pvalue_df.csv` 的全部行，
   经适配器同一套规范化（`_spacci_result_rows`），不截断。
2. **输入基因**：被评估集合里方法判为显著的行（适配器的 `significant` 列，即方法自己的阈值）
   的配体、受体基因并集。
3. **背景**：被评估集合全部行的配体、受体基因并集。
4. **基因符号**：有 `ligand.symbol` / `receptor.symbol` 时用它们，否则用配体 / 受体列；复合体拆成组成基因。
5. **富集**：现有 KEGG GMT，超几何检验；查询基因与通路基因集都限制在背景内（gseapy 以基因列表为背景时的做法）；
   BH 校正，校正 p < 0.05 的通路记为预测阳性。
6. **计数**：沿用第一份预注册。
7. 拿不到被评估集合的方法**不出通路 F1**，并写明原因，不退回全基因组背景。目前 SpatialDM 属于这种情况：
   适配器只给 z 检验 p 值，不输出方法自身的显著性判定。

## 预期（打分前写下，不据结果修改）

- 背景从 2 万缩到几十到两百个基因后，富集变得保守，每个样本富集出的通路数会大幅减少。
- 输入基因几乎等于背景时，没有通路能富集，F1 为 0。MOSTA 轻量运行接近这种情况：按旧的拆分方式，
  被评估的 52 个基因全部出现在显著对里。这是论文口径在轻量配置下的真实结果，照记。
- IPMN 可能因误报减少而回升，也可能因富集不出支持通路而仍然偏低；DLPFC 可能下降。都照记。

## 处置

- 修复后对同一批存档产物（C 阶段 9 个、D1）重新打分，三列并列：原口径 / 第一次对齐 / 本次对齐，前两列标作废。
- 不据结果回改任何一条规则。
- 两条**方法配置**差异不属于打分器，留到优化阶段在保真层对齐，这里只记录：
  论文的 SpaCCI 用 CellChat 库、显著性看校正 p；我们用 CellPhoneDB（人）、原始 p ≤ 0.05。
  轻量配置（160 个细胞、2000 个基因）下的分数本来就不可引用。
- 残余不确定：论文没写富集软件和 KEGG 版本。本方沿用 gseapy 与 Enrichr KEGG_2016（人），
  小鼠基因大写后映射到人类通路基因集。
