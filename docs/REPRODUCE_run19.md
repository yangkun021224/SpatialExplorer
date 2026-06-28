# Reproducing SpatialExplorer run19 — 复现 / 配置新数据指南

> 代码在本 git 仓库;大件(环境/数据/工具/结果)托管在云盘,见下表(★ 链接待填)。
> 预期结果:[`docs/tier2/run19_final_results.md`](tier2/run19_final_results.md)。诚实定论:**5 超/平 · 3 可辩护落后 · 1 deferred**。

## 0. 下载清单(7 个归档 · ★ 填入你的链接)
| # | 归档(.tar.gz)| 内容 | 大小 | 下载链接 | 复现 | 新数据 |
|---|---|---|---|---|---|---|
| 1 | `SpatialExplorer_run19_1_code_fe5d25c.tar.gz` | 冻结代码(= 本 git 仓库,tag `freeze-run19-20260625`)| 3.2M | git / `★____` | 必 | 必 |
| 2 | `SpatialExplorer_run19_2_env.tar.gz` | 工具环境(Python/R/conda env tar + Docker/lock)| 16G | `★____` | 必 | 必 |
| 3 | `SpatialExplorer_run19_3_data.tar.gz` | 基准数据(12 DLPFC + 7 功能 + 3 参考)| 104G | `★____` | 必 | 否(用你自己的)|
| 4 | `SpatialExplorer_run19_4_vendor.tar.gz` | 工具资源/源码(agent 调用)| 2.8G | `★____` | 必 | 必 |
| 5 | `SpatialExplorer_run19_5_tools.tar.gz` | 工具生态(扩展)| 21G | `★____` | 建议 | 建议 |
| 6 | `SpatialExplorer_run19_6_baselines.tar.gz` | 竞品基线 | 1.1G | `★____` | 可选 | 可选 |
| 7 | `SpatialExplorer_run19_7_results.tar.gz` | run19 官方结果(对照)| 2.7G | `★____` | 对照 | 否 |

**最小复现 = 1+2+3+4**(+ 5 建议)。**跑你自己的数据 = 1+2+4**(+ 你自己的 h5ad,不需要 3)。

## 1. 代码
`git clone <★仓库链接>` 后 `git checkout freeze-run19-20260625`;**或**解压归档 1(已是冻结代码,直接用)。

## 2. 环境(归档 2,二选一)
- **A 同路径解压最省事**:解归档 2 → `archives/envs/*.tar.gz` 按 `MANIFEST.tsv` 的 live_path 解压 + `sha256sum -c` 校验(main→`~/envs/spatial-explorer`、stamapper→`<项目>/.venvs/stamapper` 等)。
- **B 跨机干净重建**:归档 2 内 `01_environment_specs/dockerfiles/` 或 `env_specs/locks/*.conda-explicit.txt`;主 env 亦可 `pip install -r docs/tier2/run19_pip_freeze_full.txt`(754 包,Python 3.11.15 / torch 2.3.1+cu121)。
⚠️ env 含绝对路径;换机路径不同 → 用 B。需 **NVIDIA GPU(CUDA)**。

## 3. 数据(归档 3)
解压到 `<项目>/data/`。3 个参考 h5ad 路径见 `run19_final_results.md`。**跑自己的数据则不需要本归档。**

## 4. 工具资源(归档 4 必、归档 5 建议)
解压 vendor(归档 4)、tools(归档 5)到 `<项目>/`;或 `python scripts/extract_core5_tool_archives.py`。

## 5. 密钥
`cp .env.local.example .env.local` → 填你自己的 5× LLM key + `ANTHROPIC_MODEL=claude-sonnet-4-6`。(原作者密钥**不**分发。)

## 6. 运行
```bash
PYTHONPATH=src setsid nohup ~/envs/spatial-explorer/bin/python3 \
  scripts/run19_driver.py > outputs/final_19_benchmark/driver.log 2>&1 &
```
串行 + `.DONE` 续跑;约 10–20h。预期数字见归档 7 / `run19_final_results.md`(STAMapper/CCI 有 run-to-run 随机,±噪声内即成功)。

## 7. 跑你自己的新数据(不需要归档 3)
- 参考 scRNA:`--reference-h5ad <你的.h5ad> --reference-label-column <列名>`(任意路径)。
- 主空间数据:在 `run_agent.py` 的 `DATASETS` 加一条:
  ```python
  "my_data": {"h5ad_path": "data/.../mine.h5ad", "loader_kind": "h5ad_direct",
              "platform": "visium", "tissue_context": "...", "ground_truth_col": None},
  ```
  再 `run_agent.py --dataset my_data --core8-pipeline`(无 GT → 盲跑、盲估 K、不打分)。

---
**复现 = 归档 1(代码/或 git)+ 2(环境)+ 3(数据)+ 4(资源);跑新数据 = 1+2+4 + 你的数据。前提:Linux/WSL + NVIDIA GPU + 自备 LLM key。**
