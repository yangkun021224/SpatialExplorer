# 优化阶段脚本（主结果总表的计算来源）

这些脚本得出 `docs/tier2/headline_table.md` 里"智能体 vs 论文最佳单方法"的多工具行。规则都在预注册里先定死，脚本只是执行。
工具的逐数据集运行由 `scripts/verify_dataset_matrix.py --fidelity benchmark`（反卷积、SVG）和 `scripts/matrix_cell.py`（SDD）完成，
这里的脚本只读它们的产物。

| 脚本 | 预注册 | 读 | 写 |
|---|---|---|---|
| `o1_deconv_ensemble.py` | `docs/tier2/prereg/deconv_ensemble_20260923.md`（L1 留一数据集版为主表数） | `outputs/full_20260923{,_deconv_stride_sb2,_deconv_rctd_sb,_deconv_c2l_sb,_deconv_tangram_sb}/deconvolution/*` | `outputs/full_20260923_o1_ensemble.json`；部署配置 `outputs/full_20260923_o1_deploy.json`（L1 被采纳时即 `SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS`） |
| `o2_svg_ensemble.py` | `docs/tier2/prereg/svg_ensemble_20260923.md`（R2 留一数据集版；先做逐工具复现检查） | `outputs/full_20260923_svg_<工具>/spatial_variable_genes/*` | `outputs/full_20260923_o2_svg_ensemble.json`；部署计划 `outputs/full_20260923_o2_svg_plan.json`（R3 被采纳时由智能体经 `SPATIAL_EXPLORER_SVG_ENSEMBLE_PLAN` 使用） |
| `o3_sdd_consensus_eval.py` | `docs/tier2/prereg/sdd_v2_consensus_20260923.md`（S4+ 留一供体为主表 v2 数，S3+ 照记）；`sdd_v3_deploy_pool_20260925.md`（v3） | `outputs/matrix/dlpfc*_visium/<工具>/rep0/{labels.npz,cell.json}` | `outputs/o3b_sdd_consensus{_标签}.json`；部署计划 `outputs/o3_sdd_plan{_标签}.json`（同一规则在全部 12 片上训练，只在被采纳时使用） |
| `o3b_sdd_pool_driver.py` | 同上（O3b 扩池；计算预算：首片 5 次重启超过 30 分钟不入池） | — | `outputs/matrix/...`（按 v1 矩阵协议补跑扩池工具） |
| `headline_figure.py` | — | `outputs/headline_statistics_20260924.json`（`headline_statistics.py` 写出，含逐数据集差值）、`outputs/celltype_member_scores_20260925.json` | `docs/tier2/headline_paired_differences.{png,pdf}`：主表各行逐数据集的"智能体 − 论文最佳"，附均值、95% 区间与判定线（只作描述） |
| `blind_selection_audit.py` | — | `outputs/o2_svg_singles.json`（`o2_svg_ensemble.py --dump-singles`）、O1 集成 JSON、O3c 的 v3u / v3a JSON | `outputs/blind_selection_audit_20260926.json`：留一盲选第 1 名工具的选择频率、与论文最佳是否一致、留出数据上的结果、只看选择的差（只作描述） |
| `leaderboard_position.py` | — | 各基准的逐方法逐数据集表、智能体各行的逐数据集结果 | `outputs/leaderboard_position_20260925.json`：智能体在各排行榜上的两两比较名次、比中位方法高多少、拿到的上限空间（只作描述） |
| `retry_memcap_failures.py` | — | 某工具输出目录 | 把只因队列地址空间上限（MemoryError）失败的数据集移到一边，供 `--skip-done` 补跑；只看失败原因，不看分数 |
| `lane_scheduler.py` | — | `$LANE_SCHEDULER_DIR/sched_queue.json` | 同目录的 `sched.log`、`sched_res.log`（逐 10 秒资源记录，落盘）、`sched_state.json` |

- `o1_deconv_ensemble.py`、`o2_svg_ensemble.py`、`o3_sdd_consensus_eval.py` 默认只算逐工具分数（复现检查）；集成、L1、R0–R3、S3+ / S4+ 要显式加 `--final`，只在工具池各车道都跑完后运行一次（2026-09-24 更正：此前复现检查会顺带算出集成分数，见两份预注册的更正条）。
- `o3_sdd_consensus_eval.py` 不加 `--pool` 时，把 12 片齐全的工具全部入池。BASS、CellCharter 补齐后就会自动进池，所以 v2 要显式带上它的 7 个工具才能复现：
  `--final --pool banksy,deepst,graphst,novae,sedr,spagcn,stagate`。v3 主池：`--pool graphst,stagate,banksy,cellcharter,bass --tag v3`。
  v4（事后，k = 1）：`--pool graphst,stagate,banksy,cellcharter,bass_bst --max-k 1 --tag v4`；v4b 把 `graphst` 换成按 BenchmarkST 脚本对齐的
  `graphst_bst`（`baselines/runners/graphst_bst_runner.py`；旧封装用 `SE_GRAPHST_MIN_CELLS=50 SE_GRAPHST_CLUSTER_SEEDS=restart` 复现）。
- 反卷积集成与智能体共用 `src/spatial_explorer/core5/deconvolution_ensemble.py`（智能体里用 `SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS` 打开）。
- 打分：反卷积 `core5/deconvolution_metrics.score_spatialbenchmarking_prediction`；SVG `core5/svg_metrics`（与论文评估 notebook 一致，
  SPARK-X、Moran's I 与论文逐数据集复现到 0.0000）；SDD 为对 `original_domain` 的 ARI，共识算法与 `AnalystAgent._consensus_domain_lines` 相同。
- `headline_table.py --deconv-json / --svg-json / --sdd-json` 读上面三个 JSON 生成总表（只有被采纳的配置才传入）。
  SDD 另有 `--sdd-v3-json / --sdd-v4-json / --sdd-v4b-json`，各成一行。

## 为什么要有 `lane_scheduler.py`

2026-09-23 夜里 WSL 因多条车道并行退出 5 次（`docs/tier2/integration_20260923.md`）。车道一律经它调度：GPU / CPU 并发上限、
显存与内存放行门槛、每秒检查已用内存（超线先停优先级最低、其次近期涨得最多的任务并放回队列）、纯 CPU 任务的进程地址空间上限、
不阻塞的显存查询。放行新任务时，正在跑、但此刻低于自身内存预估的任务（例如两个数据集之间）按差额算作已占用——09-24 两次触线都是在别的任务处于低谷时多放了一个任务。队列文件每轮重读，可在不中断在跑任务的情况下增删任务；`adopt` 可接管已在运行的进程。

替换一条正在跑的车道（例如改数据集清单）：**先停掉旧车道，再往队列里加新任务**。队列文件每轮重读，新名字的任务会立刻被放行，旧车道若还在写同一个输出目录就会撞车（09-24 10:39 出现过一次，几秒后旧车道被停，未留下混合结果）。
