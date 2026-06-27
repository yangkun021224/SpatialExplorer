# 复现 run19 官方基准(REPRODUCE)

让他人在另一台机器上**精确复现** run19 的 19 数据集官方结果。配套:`docs/tier2/run19_final_results.md`(预期结果)、`docs/tier2/run19_env_manifest.md`(精确环境)。

## 1. 代码(冻结点 — 用这个,别用旧快照)
- **git tag `freeze-run19-20260625`(commit `fe5d25c`)= 产出 run19 的冻结代码。**
- 运行 HEAD `eebbabe` 仅在 fe5d25c 之上多了 run19 文档(代码逐字节一致,可用任一)。
- ⚠️ 既有复现包 `F:\Resource\SpatialExplorer_Core8_Reproducible_Package_20260621` 的 `05_project_code_snapshot` 是 **06-21 旧快照(早于冻结、不含 run19)** → **复现 run19 请用 git tag fe5d25c,不要用该旧快照。**

## 2. Python 环境(精确)
- 主解释器:Python **3.11.15**;关键:squidpy 1.8.1 / scanpy 1.11.5 / anndata 0.12.16 / torch **2.3.1+cu121** / torch-geometric 2.7.0 / litellm 1.83.0 / instructor 1.3.7 / dask 2024.11.1 / numpy 2.4.4。
- **完整 754 包**:`docs/tier2/run19_pip_freeze_full.txt`(`pip install -r` 可复刻)。
- 环境恢复细节(per-tool envs、外部资源):`F:\Resource\SpatialExplorer_Core8_Reproducible_Package_20260621\ENV_RESTORE.md` + `01_environment_specs` + `02_external_resources`(环境自 06-21 未变,对 fe5d25c 仍有效)。
- 工具资源:`vendor/`(gitignored,16M 归档解压,见 `scripts/extract_core5_tool_archives.py`)或设 `SPATIAL_EXPLORER_TOOLS_ROOT`。
- LLM:`.env.local`(gitignored 密钥)= 5×LLM key + ANTHROPIC_MODEL=claude-sonnet-4-6;模板见 `.env.local.example`。

## 3. 数据
- 基准数据:`data/datasets/`(165GB,gitignored)。3 个参考 h5ad:
  - hypothalamic `data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad`
  - retina `data/datasets/Cell_Type_Annotation/data/MERFISH_retina/scRNA/mouse_LD_P60.h5ad`
  - seqFISH+ `data/datasets/Deconvolution/补充数据集/seqFISH+/datasets/data4tangram/sc.h5ad`
- 数据备份:`E:\data`、`D:\SpatialExplorer_Standalone\data`。

## 4. 运行
```bash
cd <项目根>
git checkout freeze-run19-20260625
PYTHONPATH=src setsid nohup /path/to/spatial-explorer/bin/python3 \
  scripts/run19_driver.py > outputs/final_19_benchmark/driver.log 2>&1 &
```
串行 + `.DONE` 断点续跑;每集输出 `outputs/final_19_benchmark/<dataset>/`(report+CSV+figures+VLM)。

## 5. 整机快照(最省心的复现方式)
**`D:\SpatialExplorer_Standalone`**(266.9GB,2026-06-27 robocopy 全量镜像)= 含冻结代码 + .git + data + 环境 + run19 结果的完整快照。注:`.venvs/.venv/tools` 内含绝对路径,换机需按 §2 重建 env。

## 6. 预期结果(对照)
见 `docs/tier2/run19_final_results.md`:19/19 rc=0;SDD DLPFC-12 盲均值 ARI 0.5814;SVG 17/18 超 HVG;cell_type retina 0.874 / hypo 0.8578;deconv JSD 0.1476;CCI-MOSTA 0.4638。(STAMapper/CCI 等有 run-to-run 随机性,±噪声内即为复现成功。)
