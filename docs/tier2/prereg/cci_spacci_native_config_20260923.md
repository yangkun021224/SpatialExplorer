# 预注册：SpaCCI 按论文的 native-DB 配置运行

写于 2026-09-23，**在按新配置运行和打分之前**。打分规则沿用 `cci_scorer_alignment_20260923.md` 与
`cci_enrichment_alignment_20260923.md`，本文件不改打分。

## 依据（论文原文与官方教程，与分数无关）

- 正文："In the native-DB setting, each method was evaluated using its original, method-specific L–R database"；
  S36B / Fig 3B / Fig 4C 等基线值是 native-DB 的结果。
- Methods，SpaCCI 一段："Ligand–receptor interactions were evaluated using the CellChat reference database …
  identified using a p-value threshold of 0.05"。
- 官方仓库 `docs/source/SpaCCI.rst`：`LRDB <- LR_database("Human", "CellChat", gene_spot_df)`，
  结果表取 `adjusted.PValue` 列作为 `pvalue`。

## 改动

| 项 | 现状 | 改为 |
|---|---|---|
| 人类数据的配受体库 | CellPhoneDB（代码注释称"与 IPMN 基准一致"，与原文不符） | CellChat |
| 显著性 | 原始 p ≤ 0.05 | 校正 p ≤ 0.05 |

小鼠数据已经在用 CellChat，不变。用户显式设置的环境变量仍然优先。

## 验证与处置

- 用同一轻量配置重跑 C 阶段 9 个细胞通讯数据集（`scripts/verify_dataset_matrix.py`，输出到新目录，旧产物保留），
  流水线打分钩子打分，与现行口径下的旧产物分数并列记录。
- 方向不预设。若显著基因仍几乎覆盖被评估基因、F1 仍接近 0，照记；剩余差异（"被评估集合"的范围、规模）另行处理，
  不在本预注册里改。
- 不据分数回改本文件的任何一项。

## 补充（2026-09-23，全量细胞通讯车道之后、按新配置运行之前）

全量车道暴露出第三处配置差异：适配器把**原始计数**直接交给 SpaCCI（DLPFC 每个 spot 总数 534–8724），
而官方教程 `SpaCCI.rst` 在调用前先做库大小归一化：`gene_spot_df <- t(t(gene_spot_df)/library.size) * 10000`。
改为与教程逐字相同的归一化（库大小按交给 SpaCCI 的表计算；该表最多 1 万个基因且保留全部配受体基因，
与教程用全部基因算库大小略有不同，记为残余差异）。依据是教程代码，不是分数；
用同一全量配置重跑细胞通讯车道，新旧并列记录，不据结果回改。
