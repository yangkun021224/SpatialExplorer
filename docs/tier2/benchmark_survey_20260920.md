# 新基准数据集调研（2026-09-20）

**方法**：按 `E:\经验总结\期刊投稿信息收集SOP.md` 六阶段执行。
遵守其三条铁律：原文逐字引用、口径冲突并列记录不调和、未获取的信息明确标注不推测填补。
遵守其合规红线：不改网络配置、不绕代理、失败即记录不重试。

---

## 一、核心要求速查表（带出处列）

| 项 | 结论 | 出处 |
|---|---|---|
| **最有价值的新基准** | Descoeudres et al. 2026，26 方法 × 63 切片 × 6 技术 + 1000+ 半合成 | bioRxiv `10.64898/2026.03.12.710462` |
| **基线数字可得？** | ✅ **完整可得**，已下载 | `github.com/canzarlab/spatial-domain-analysis-framework` → `results/scores.csv` |
| 基线规模 | **81,721 行** = 22 数据集 × 1,279 样本 × 31 方法 | 实测该文件 |
| 基线指标 | **23 个**：ARI, NMI, AMI, HOM, COM, VM, FM, ACC, BAC, FS, JS, SI, DBS, **CHAOS, PAS**, RAS + 5 个 _X 变体 | 该文件表头 |
| **原始数据可得？** | ⚠️ **仓库只附 1 个 osmFISH 样本**；其余需按论文 Supplementary Note 2 自行下载 | README 第 9、52 行（原文见下） |
| 本地已有覆盖 | **14 个真实数据集中已有 7 个** | 本文 §四 |
| 数据格式要求 | 每样本 3 个 CSV：`_UMImatrix.csv` / `_coords.csv` / `_labels.csv` | README 第 44-49 行 |
| 许可证 | **无 LICENSE 文件** | `gh repo view` 返回 `licenseInfo: null` |
| 仓库活跃度 | 2 stars，最后更新 2026-06-22 | 同上 |

**README 原文（逐字，未翻译）**：

> "We provide one sample of data from the osmFISH technology (original download
> [here](https://linnarssonlab.org/osmFISH/availability/)). Further, we provide the results
> (in terms of metrics) of our entire benchmarking effort."

> "The sources of datasets which were utilized in our evaluation are found in
> Supplementary Note 2 of our paper."

## 二、操作步骤（建议顺序）

1. 基线数字**已落盘**：`data/datasets/SDD/_candidate_2026/canzar_explanatory_benchmark/`（33 MB）
2. 原始数据**无需重新下载 7 个**——本地已有（见 §四映射表）
3. 需要时把本地 h5ad 转成该框架的 3-CSV 格式（`add-dataset.py` 可自动登记）
4. 其余 7 个数据集若要补齐，须先取得论文 Supplementary Note 2（当前 bioRxiv **429 限流**，未获取）

## 三、官方口径冲突（并列记录，不调和）

**DLPFC-12 的"逐片最佳"基线，两个独立来源给出不同的数**：

| 来源 | 方法数 | 逐片最佳 ARI | 最佳单方法 |
|---|---|---|---|
| BenchmarkST / Hu2024（本项目现用） | 11 | **0.5790** | GraphST 0.5572 |
| Descoeudres 2026（本次调研） | 30 | **0.5961** | SpatialPCA 0.5163 |

两者**都是逐片取最优方法再平均**，差异来自方法池大小（30 vs 11）与各自的运行配置。
**本文不判定谁对**。建议取最严口径：**0.5961**。

附带事实：本项目当前 2 工具池的 0.5786 **低于两个来源的逐片最佳**。

## 四、本地覆盖映射（未核实项已标注）

| 新基准数据集 | 原始出处 | 本地对应 | 状态 |
|---|---|---|---|
| 10xVisium_Maynard | DLPFC 12 片 (Maynard 2021) | `sdmbench_01..12` / `dlpfc*_visium` | ✅ 有 |
| MERFISH_Zhang | MERFISH 小鼠脑 | `istbench_merfish_brain_s2..s12` | ✅ 有 |
| MERFISH_Moffitt | MERFISH 下丘脑 | `benchmarkst_mhypo_*` | ✅ 有 |
| STARmap_Wang | STARmap 小鼠皮层 | `starmap_benchmarkst` | ✅ 有 |
| osmFISH_Codeluppi | osmFISH | `sdmbench_30_osmfish` | ✅ 有 |
| StereoSeq_Chen | Stereo-seq 小鼠胚胎 | `sdmbench_13..21` (MOSTA) | ✅ 有 |
| 10xVisium_demo | 10x 官方 demo | `mouse_brain_anterior/posterior` | ✅ 有 |
| Slide-seq_Langlieb | Slide-seq 小鼠脑 | `sdmbench_22..24`？ | **? 未核实** |
| 10xVisium_Foster | 10x Visium | — | **? 未核实** |
| 10xVisium_Fu | 10x Visium | — | **? 未核实** |
| ST_Stahl | ST (Ståhl 2016) | — | ✗ 未见 |
| *_perturbed / *-based（3 个） | 该团队 simulator 生成 | — | ✗ 需用 `canzarlab/spatial-domain-simulator` 生成 |

## 五、容易被忽略但会导致返工的细节

1. **`benchmark_data.csv` 不是精度数据**，是运行时/内存（列为 `s, max_vms, max_rss`）。精度只在 `scores.csv`。
2. **`config/datasets.csv` 默认只开 osmFISH 一个**（`osmFISH_Codeluppi,True`），但 `scores.csv` 含全部 22 个。别被 config 误导。
3. **方法名含 `gt` 一行**（ground truth 自比），统计时须剔除，否则 ARI 被拉到 1.0。
4. **22 个数据集里 8 个是 `synth-*` 合成**，真实的只有 14 个。
5. `scores.csv` 是**逐样本**不是逐数据集，DLPFC 那 12 片的 sample 名带 `_correctedsample` 后缀。

## 六、风险提示表

| 风险 | 说明 | 规避 |
|---|---|---|
| 无许可证 | 仓库 `licenseInfo: null`，未声明可否再分发 | 内部评估可用；对外发布前须联系作者或仅引用不转载 |
| 预印本未定稿 | bioRxiv 2026-03，尚未见正式期刊版 | 数字可能随定稿变动，引用须注明版本与日期 |
| Supplementary Note 2 未获取 | bioRxiv **429 限流**，本次未取到 | 7 个未覆盖数据集的下载地址因此缺失，**不推测** |
| 口径不可直接混用 | 与 BenchmarkST 的方法池/配置不同 | 两套基线**分别报告**，不合并成一个数 |
| 仓库体量小 | 2 stars，社区验证少 | 以其 `scores.csv` 原始数字为准，不依赖其结论表述 |

## 七、阶段 2 可访问性探测结果（各试一次，失败即记录）

| 域 | 结果 |
|---|---|
| `raw.githubusercontent.com` | ✅ 200 |
| `api.github.com` | ✅ 200 |
| `github.com` | ✅ 200 |
| `link.springer.com` | ✅ 200（3 KB，疑为跳转壳，未深入） |
| `onlinelibrary.wiley.com`（iMeta 2025） | ❌ **403** |
| `biorxiv.org` | ❌ **429 限流** |
| `r.jina.ai` | ❌ **429 限流** |

## 八、其余候选（已定位，未取数据）

| 基准 | 任务 | 规模 | 出处 | 状态 |
|---|---|---|---|---|
| Chen et al. 2025 (iMeta) | 空间聚类 | 14 方法 × ~600 数据集 × 10 技术 × 8 器官 | `10.1002/imt2.70084` | Wiley **403**，未取 |
| Genome Biology 2026 | 细胞间通讯 | — | `10.1186/s13059-026-04063-5` | 200 但仅 3 KB，未深入 |
| SpatialCCCbench 2026 | 空间 CCI 标准化指标 | — | bioRxiv 2026.05.19.724475 | **429**，未取 |
| 细胞类型注释基准 2026 | 注释（层级/保真/动态状态） | — | bioRxiv 2026.06.16.732716 | 未取 |
| 解卷积基准 2026 | 解卷积 + 癌症免疫治疗 | — | bioRxiv 2026.01.13.699379 | 未取 |
| niche identification 2026 | 微环境识别 | 16 方法，CosMx 淋巴结 | bioRxiv 2026.02.27.708202 | 未取 |
