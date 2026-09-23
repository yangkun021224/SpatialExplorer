# 待下载清单（2026-09-22）

来源均已查证：SDMBench 条目出自其论文 *Nat Methods* 2024（`10.1038/s41592-024-02215-8`）参考文献 64–71；
Descoeudres 条目出自网络检索到的 bioRxiv 预印本。**未查证的一律标注，不给猜测的链接。**

---

## 一、SDMBench 的 `mouse_VISp`

| 项 | 内容 |
|---|---|
| 是什么 | SDMBench 的 **Dataset21**，平台 **SeqFISH**，小鼠初级视觉皮层 |
| 基线 | 88 条（ASW/CHAOS/COM/GearyC/HOM/MoranI/NMI/PAS × 11 个方法），占 SDMBench 2.5% |
| 为什么本地没有 | SDMBench 指标表 `00_README` 原话："…1x SeqFISH 'mouse_VISp' (Dataset21). **They have no sdmbench_NN.**" —— 它不在论文原始 Data1–87 编号里，是后来扩充的；项目早先挑的 34 个数据集没包括它 |
| **下载** | SDMBench 官方数据门户 **http://sdmbench.drai.cn/**（论文原文："introduced a website interface … for benchmarking new methods"） |
| 备用 | GitHub **https://github.com/zhaofangyuan98/SDMBench** |
| 找什么 | 数据集名 `mouse_VISp` 或 SeqFISH 平台下的 visual cortex / VISp |

---

## 二、Descoeudres 2026 的原始数据

### 论文（先下这个——数据来源清单在补充材料里）

- **预印本**：https://www.biorxiv.org/content/10.64898/2026.03.12.710462v1
- **全文 PDF**：https://www.biorxiv.org/content/10.64898/2026.03.12.710462v1.full.pdf
- **补充材料**：https://www.biorxiv.org/content/10.64898/2026.03.12.710462v1.supplementary-material
  ⚠ 2026-09-22 访问此页返回 **HTTP 429**，未取到内容，请手动下载
- 作者：Descoeudres A., Prusina T., Schmidt N., Do V.H., Mages S., Klughammer J., Matijevic D., **Canzar S.**

正文原话："Raw count matrices and spatial coordinates for all real datasets were downloaded from the original data sources listed in **Supplementary Note 2**." —— **精确的样本清单只在 Supplementary Note 2 里。**

### 22 个数据集分三类

**A. 本地已有同源数据（5 个）—— 原始来源已由 SDMBench 参考文献证实**

| 数据集 | 原始来源 | 本地位置 |
|---|---|---|
| 10xVisium_Maynard | http://research.libd.org/spatialLIBD（SDMBench ref 64） | DLPFC-12，iSTBench 等 |
| MERFISH_Moffitt | https://doi.org/10.5061/dryad.8t8s248（ref 67） | `functions/deconv/raw/supplementary/` |
| STARmap_Wang | http://clarityresourcecenter.org/（ref 69） | `functions/celltype/raw/STARmap_cortex/` |
| osmFISH_Codeluppi | http://linnarssonlab.org/osmFISH/availability/（ref 68） | canzar 仓库自带 1 个样本 |
| StereoSeq_Chen | https://db.cngb.org/stomics/mosta/（ref 65） | SDMBench 9 个 MOSTA |

⚠ **同源 ≠ 同样本**。Descoeudres 用了其中哪几张切片，要看 Supplementary Note 2 确认。

**B. 本地没有的真实数据（6 个）—— 来源待 Supplementary Note 2 确认**

| 数据集 | 可推断的原始研究 | 状态 |
|---|---|---|
| MERFISH_Zhang | Zhang 等（小鼠脑 MERFISH） | 未查证 |
| ST_Stahl | Ståhl 等（原始 ST 技术） | 未查证 |
| Slide-seq_Langlieb | Langlieb 等（Slide-seq 小鼠脑） | 未查证 |
| 10xVisium_Foster | — | 仅凭名字无法确定 |
| 10xVisium_Fu | — | 仅凭名字无法确定 |
| 10xVisium_demo | 10x Genomics 官方演示数据（推断） | 未查证 |

**不给猜测的链接**，拿到 Supplementary Note 2 后按其原文下载。

**C. 半合成数据（11 个）—— 不能下载，需要运行模拟器生成**

`synth-2blobs / 3stripes / blobs / circles / close / moons / trials / varied`（8 个）
`10xVisium_Maynard_perturbed / Maynard-based / MERFISH_Zhang_perturbed`（3 个）

生成器：**https://github.com/canzarlab/spatial-domain-simulator**

⚠ **这一类要自己跑代码生成**，与"基线只引论文数字、不自己跑"的原则相冲突，**下载前请先决定要不要这一类**。

### 仓库
- 分析框架：https://github.com/canzarlab/spatial-domain-analysis-framework
- 模拟器：https://github.com/canzarlab/spatial-domain-simulator


---

## 三、完整下载清单（按顺序，2026-09-22 汇总）

| # | 下什么 | 链接 | 可信度 |
|---:|---|---|---|
| 1 | **Descoeudres 补充材料（先下，含 Supplementary Note 2 数据来源清单）** | https://www.biorxiv.org/content/10.64898/2026.03.12.710462v1.supplementary-material | ✅ 论文页已证实；该页访问时遇 429，需手动下 |
| 2 | Descoeudres 论文 PDF | https://www.biorxiv.org/content/10.64898/2026.03.12.710462v1.full.pdf | ✅ |
| 3 | SDMBench `mouse_VISp` | http://sdmbench.drai.cn/ | ✅ 出自 SDMBench 论文正文 |
| 4 | ST_Stahl（小鼠嗅球，Ståhl 2016 *Science*） | http://www.spatialresearch.org/ | ✅ 检索证实（16,573 基因 × 265 spots） |
| 5 | MERFISH_Zhang（论文页，数据见其 Data Availability） | https://www.nature.com/articles/s41586-021-03705-x | ⚠ 论文已证实；**是否即 Descoeudres 用的那个 Zhang 待 Note 2 确认**（庄晓薇组另有 2023 全脑 MERFISH） |
| 6 | Slide-seq_Langlieb（论文页，数据见其 Data Availability） | https://www.nature.com/articles/s41586-023-06818-7 | ⚠ 论文已证实；检索到的 NeMO 存档是 snRNA-seq，**Slide-seq 部分的下载位置未证实** |
| 7 | 10xVisium_Foster | — | ❌ 仅凭名字无法确定，**等 Note 2** |
| 8 | 10xVisium_Fu | — | ❌ 同上 |
| 9 | 10xVisium_demo | — | ❌ 推断为 10x 官方演示数据，**等 Note 2 确认是哪几个** |

**半合成 11 个不在清单内**——需运行 https://github.com/canzarlab/spatial-domain-simulator 生成，待定。

---

## 四、更新（2026-09-22 晚）：Supplementary Note 2 已拿到，上表 5–9 已解决

用户已下载补充材料（`New_Download/空间域_SDD/Descoeudres_论文与补充/media-1.pdf`），
第 22–23 页 **Supplementary Note 2** 列出全部真实数据集来源。
链接**从 PDF 嵌入超链接直接抽取**（正文里 Google Drive ID 的下划线显示为空格，按正文拼会错）。

| 数据集 | 数据 | 空间域标注（真值） |
|---|---|---|
| MERFISH_Zhang（33 样本） | https://download.brainimagelibrary.org/cf/1c/cf1c1a431ef8d021/ | https://zenodo.org/records/8316334 |
| Slide-seq_Langlieb（用 puck 01–10，左半脑） | https://drive.google.com/drive/folders/1-3eLeLQxg2K2JEgxV_7eUg5JgDB6N7tg | 随数据提供 |
| ST_Stahl（12 样本） | https://www.spatialresearch.org/resources-published-datasets/doi-10-1126science-aaf2403/ | — |
| STARmap_Wang | https://zenodo.org/records/10698912 | 随数据提供 |
| MERFISH_Moffitt（本地已有计数） | https://datadryad.org/dataset/doi:10.5061/dryad.8t8s248 | https://github.com/zhengli09/BASS-Analysis/tree/master/data |
| Visium_Fu（= 10x 乳腺癌 Block A Section 1，本地已有） | https://support.10xgenomics.com/spatial-gene-expression/datasets/1.1.0/V1_Breast_Cancer_Block_A_Section_1 | https://github.com/JinmiaoChenLab/SEDR_analyses/blob/master/data/BRCA1/metadata.tsv |
| Visium_Maynard（本地已有） | https://research.libd.org/spatialLIBD/ | 随数据提供 |
| osmFISH_Codeluppi（本地已有） | https://linnarssonlab.org/osmFISH/availability | 随数据提供 |

**更正前文**：
- `10xVisium_Fu` 就是 10x 乳腺癌 Block A Section 1，**本地已有**（此前列为"无法确定"）
- `10xVisium_Foster` / `10xVisium_demo` / `StereoSeq_Chen` **在论文正文和补充材料里都没有出现**，
  只存在于作者发布的分数表里（合计 199 条，3.4%），来源无从查证，**不下载**
- `MERFISH_Zhang` 已确认是 2021 年初级运动皮层那篇（BIL `10.35077/g.21`），不是 2023 全脑那篇

**逐步下载指引见 `F:\Resource\New_Download\README.md`。**

---

## 五、最终核实（2026-09-22 夜）：还要下 4 项，下不到 2 项

逐项核实后，第四节的表有三处要更正：
- **MERFISH_Zhang 不用去 BIL 下**：本地 SPACEL `merfish_mouse_brain.h5ad` 已含计数、坐标和 33 片标注，
  细胞数 161,384 = 论文表 1 的 33 × 4,890.4。但本地 `data.zip` 是 SPACEL 的**旧版本**，
  Descoeudres 引用的 Zenodo 8316334 是第 4 版（最新），要下来核对标注有没有随版本改动。
- **Visium_Fu 标注不用下**：本地副本与 SEDR_analyses 原件 git 哈希完全相同（`91ffbee3…`）。
- **STARmap_Wang 不用下**：Zenodo 10698912 的 zip 与本地 md5 完全相同（`8f8464ab…`）。

| 状态 | 数据集 | 说明 |
|---|---|---|
| 要下 | ST_Stahl | 12 个嗅球切片计数矩阵（`Rep1–12_MOB_count_matrix-1.tsv`） |
| 要下 | MERFISH_Moffitt 标注 | BASS `MERFISH_Animal1.RData`（18.7 MB） |
| 要下 | Slide-seq_Langlieb | `Puck_Num_01–10.h5ad` + `README.txt`（Drive 文件 ID 已逐个列出） |
| 要下 | MERFISH_Zhang 标注核对 | SPACEL `data.zip`（Zenodo 8316334，3.8 GB） |
| **下不到** | SDMBench `mouse_VISp` | 门户首页 34 个 + Non-typical 页 22 个条目、Figshare 7 个包、论文正文与 74 页补充材料，均无 |
| **下不到** | ST_Stahl 的真值 | Note 2 未写标注来源；官网只有计数、坐标变换和 HE 图；但分数表里有 346 条 ARI |

**更正第一节**：mouse_VISp "在 Non-typical 标签页"是推断，已证伪（该页 Data ID 21 是 `GSM3036911_spatial_transcriptomics`）。

链接：`F:\Resource\New_Download\下载链接.md`（手动下载）；逐项说明：`F:\Resource\New_Download\README.md`。

---

## 六、下载结果（2026-09-23）：24/25 已到，只差 BASS 标注

| 项 | 结果 |
|---|---|
| ST_Stahl 12 片 | ✅ 全为数字矩阵；spot 数 **259.7 ± 18.8，与论文表 1 完全一致** |
| Slide-seq puck 01–10 + README.txt | ✅ HDF5 无截断、均可打开，1.69 GB；基因数均值 **27,719，与表 1 一致** |
| SPACEL data.zip（Zenodo 8316334） | ✅ md5 一致；与本地旧版逐文件 CRC 比对：**MERFISH 文件逐字节相同**，只有 12 个 DLPFC 文件不同，而没有任何基线读 SPACEL 的 DLPFC 文件 |
| MERFISH_Moffitt 标注 `MERFISH_Animal1.RData` | ⬜ 未下 |

**新发现的对不上**：Slide-seq 论文只写"前 10 个 puck + 左半脑"，按此筛每片 44,178 ± 6,501 个 bead，
而表 1 为 3,447.0 ± 1,008.3；按 CCF 内、TopStruct、UMI 阈值等附加条件均对不上，真值列（TopStruct / DeepCCF / CCF_acronym）也未写明。
不凑条件对均值。与 ST_Stahl 真值一起列为"需问作者"。

文件已归位到 `New_Download/空间域_SDD/` 下的约定位置（25 个文件移动前后逐个比对，零丢失），尚未导入项目 `data/`。

---

## 七、下载全部完成（2026-09-23）

`MERFISH_Animal1.RData` 已到，git 哈希 `212b0a2a…` 与 GitHub 一致；用户另下的 `BASS-Analysis-master.zip` 里那份 CRC 相同。
RData 含 12 片，**只有 -0.04 至 -0.24 这 5 片有 `z` 列（8 类空间域：BST / fx / MPA / MPN / PV / PVH / PVT / V3）**，
细胞数 5,488 / 5,557 / 5,926 / 5,803 / 5,543（均值 5,663.4 = 论文表 1）。

逐细胞比对：BenchmarkST 的 `z`、SDMBench `MERFISH_0.04–0.24` 的 `domain` / `Region`，与 BASS 原件**完全相同**（ARI = 1.0000）。

**顺带发现**：BenchmarkST 的 `mHypothalamus-0.29` 没有 `z`，其加载器会退而用 `Cell_class` 当真值，
这 10 条基线实际是拿 15 类细胞类型打的分，已记入 `data/README.md` 已知问题 5。

**剩余事项都不是下载能解决的**：ST_Stahl 真值、Slide-seq 的 bead 筛选与真值列（需问 Descoeudres 作者）；
mouse_VISp（需问 SDMBench 作者或剔除）；11 个半合成数据集要不要生成；新下数据导入 `data/`。

---

## 八、决定（2026-09-23）：Descoeudres 不采用，数据收集收尾

用户决定：**不联系任何作者；不生成半合成数据；只要 5 个功能各有"数据集 + 已发表基线"即可，不扩数据集。**

- 第五至七节里"需问作者"的事项全部作废：ST_Stahl（358 条）、Slide-seq（310 条）、mouse_VISp（88 条）直接不参与对比。
- 新下的原始数据只在 `New_Download/空间域_SDD/` 存档，**不导入项目**。
- Descoeudres 的 5,850 条基线留在注册表中仅作参考，不冻结。
- 半合成不生成：自己重新生成的数据无法证明与作者算基线时的那份相同，论文里的基线对不上；且该论文是预印本。
  （反卷积 32 个、SVG 50 个也是模拟数据，但那是基准作者连同基线一起发布的同一份数据，不受此限。）

至此 5 个功能（细胞通讯 / 反卷积 / SDD / SVG / 细胞类型）的数据与基线均已冻结，本清单关闭。

---

## 九、可选：Nicheformer 预训练权重（2026-09-23，工具接入矩阵发现）

**只在重开 SDD 扩池时才需要**：nicheformer 不在冻结的 SDD 工具池里（决策见 `integration_20260923.md` 决策 2），
接入矩阵里它是 24 个 SDD 工具中唯一因缺文件没跑起来的。

| 项 | 内容 |
|---|---|
| 下载 | Mendeley Data：https://data.mendeley.com/preview/87gm9hrgm8?a=d95a6dde-e054-4245-a7eb-0522d6ea7dff |
| 出处 | 仓库内 nicheformer 官方 README 的 *Pretraining weights* 一节（`baselines/tools_src/nicheformer-main/README.md`） |
| 找什么 | Nicheformer 预训练模型的 checkpoint（`.ckpt` 文件） |
| 放哪里 | `baselines/tools_src/nicheformer-main/data/pretrained_models/nicheformer.ckpt`，或用环境变量 `SE_NICHEFORMER_CHECKPOINT` 指向它 |
