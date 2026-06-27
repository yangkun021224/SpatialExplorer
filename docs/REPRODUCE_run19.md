# Reproducing SpatialExplorer run19 — 官方 19 数据集基准复现指南

> 公开复现。三大件分开分发:**代码 = 本 git 仓库(tag)**;**环境(16G)/ 数据(165G)= 外部托管**(Zenodo/figshare/Google Drive)。
> 预期结果:[`docs/tier2/run19_final_results.md`](tier2/run19_final_results.md)。诚实定论:**5 超/平 · 3 可辩护落后 · 1 deferred**(卖点 = 无 GT 盲态选对 SOTA 工具,非通杀)。

## 0. 三大件 + 下载链接(★ 上传后把链接填上)
| 件 | 内容 | 获取 / 链接 |
|---|---|---|
| **① 代码** | 冻结代码 tag `freeze-run19-20260625` (= `fe5d25c`) | `git clone` 本仓库 → §1。**仓库: `__________________`** |
| **② 环境** | 16G env tar(main+stamapper+r46×2+r_qc×2,sha256 已验证)/ 或 Docker+lock | **下载: `__________________`**(Zenodo DOI / Google Drive)→ §2 |
| **③ 数据** | 165G 基准数据(12 DLPFC + 7 功能 + 3 参考 h5ad)| **下载: `__________________`**(Zenodo / Google Drive)→ §3 |

> ② = 旧 `Reproducible_Package_20260621/`(整包上传);③ = `data/`。代码只走 git,不进 ②③。

## 1. 代码
```bash
git clone <①仓库链接> SpatialExplorer_Standalone && cd SpatialExplorer_Standalone
git checkout freeze-run19-20260625   # = fe5d25c,产出 run19 的冻结代码
```

## 2. 环境(二选一)
**路线 A — env tar(同路径最省事)**:从 **②链接** 下 6 个 tar + `MANIFEST.tsv`,按 MANIFEST 的 `live_path` 解压到对应绝对路径并 `sha256sum -c` 校验:

| tar | 解压到(原机 live_path;换机改成你的对应路径)|
|---|---|
| main_spatial-explorer.tar.gz | `~/envs/spatial-explorer`(主解释器)|
| stamapper.tar.gz | `<项目>/.venvs/stamapper` |
| r46_toolfix_minlib / r46_toolfix_lib / r_qc_bioconda2.tar.gz | `~/envs/spatialexplorer_*` |

三层(见包内 `ENV_RESTORE.md`):**B** 最小可运行 · **A** 指标复现 · full 全工具(Tier-2 未验证)。⚠️ env 含绝对路径;换机路径不同 → 用路线 B。

**路线 B — Docker / conda-lock(跨机干净重建)**:用 **②** 包内 `01_environment_specs/dockerfiles/`(15 个)或 `env_specs/locks/*.conda-explicit.txt`;主 python env 亦可 `pip install -r docs/tier2/run19_pip_freeze_full.txt`(754 包,Python 3.11.15 / torch 2.3.1+cu121)。工具资源 `vendor/`:`python scripts/extract_core5_tool_archives.py`。

## 3. 数据
从 **③链接** 下载并解压到 `<项目>/data/`。3 个参考 h5ad:
- `data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad`
- `data/datasets/Cell_Type_Annotation/data/MERFISH_retina/scRNA/mouse_LD_P60.h5ad`
- `data/datasets/Deconvolution/补充数据集/seqFISH+/datasets/data4tangram/sc.h5ad`

## 4. 密钥
```bash
cp .env.local.example .env.local   # 填 5× LLM key + ANTHROPIC_MODEL=claude-sonnet-4-6
```

## 5. 运行
```bash
PYTHONPATH=src setsid nohup ~/envs/spatial-explorer/bin/python3 \
  scripts/run19_driver.py > outputs/final_19_benchmark/driver.log 2>&1 &
```
串行 + `<key>.DONE` 断点续跑;输出 `outputs/final_19_benchmark/<dataset>/`;约 10–20h。

## 6. 预期结果(对照)
`docs/tier2/run19_final_results.md`:19/19 rc=0;SDD DLPFC-12 盲均值 ARI **0.5814**(>0.557);SVG **17/18** 超 HVG;cell_type retina 0.874 / hypo 0.8578;deconv JSD **0.1476**;CCI-MOSTA 0.4638。(STAMapper/CCI 有 run-to-run 随机,**±噪声内即复现成功**。)

## 7. 跑「你自己的新数据」(不需要本基准 ③data)
产品为**陌生、无 GT 数据**设计——不需要原作者 data,但仍需 **①代码 + ②环境 + vendor 资源**。
- 参考 scRNA:`--reference-h5ad <你的.h5ad> --reference-label-column <列名>`(任意路径,即插即用)。
- 主空间数据:**无通用 `--input` 参数**(当前限制);在 `run_agent.py` 的 `DATASETS` 加一条:
  ```python
  "my_data": {"h5ad_path": "data/.../mine.h5ad", "loader_kind": "h5ad_direct",
              "platform": "visium", "tissue_context": "...", "ground_truth_col": None},
  ```
  再 `run_agent.py --dataset my_data --core8-pipeline`(无 GT → 盲跑、盲估 K、不打分)。

---
**复现 = ①git(代码,已 tag)+ ②外部托管(16G 环境)+ ③外部托管(165G 数据)+ 本指南。大件不进 git,只填链接。**
