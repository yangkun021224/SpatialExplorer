# SpatialExplorer Environment And Reproducing

更新时间：2026-06-12

本文合并并替代根目录旧环境/运行文档。旧 root 文档已经在
2026-06-12 closeout 中移除：

- `ENVIRONMENT_REPORT.md`
- `REPRODUCING.md`
- root `README.md` 中的运行说明
- root `CLAUDE.md` 中仍有效的执行注意事项

旧 root 文档里包含大量 2026-05-24 到 2026-05-30 的历史状态，其中一部分已经被当前
Core8/Agent runtime 主线取代。当前执行状态以 `docs/README.md`、
`docs/STAGE_CLOSEOUT_20260611.md`、`docs/CURRENT_PROJECT_STATUS.md` 和
`docs/NEXT_API_DETAILED_HANDOFF_CURRENT.md` 为准。

## 1. 当前执行环境

项目只在 WSL / Linux 环境中执行。

推荐工作目录：

```bash
cd /mnt/f/resource/spatialexplorer_standalone
```

主 Python：

```bash
/home/indulge/envs/spatial-explorer/bin/python
```

常用激活方式：

```bash
source /mnt/f/Resource/SpatialExplorer_Standalone/.wsl_activate.sh
```

手动环境变量：

```bash
export PYTHONUTF8=1
export PYTHONUNBUFFERED=1
export PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen
export MPLBACKEND=Agg
PY=/home/indulge/envs/spatial-explorer/bin/python
```

不要从 Windows PowerShell、Windows Python 或 cmd 直接运行项目。

### 1.1 Heavy GRN Docker Environments

SCRIPro、Dictys、SCENIC+ 必须最终跑通真实 Agent contract，但它们不进入默认
`spatial-explorer` Python 环境。三者使用独立 Docker/conda 环境和独立资源目录。

详细部署、资源路径、Docker build、smoke 和最终 Agent contract 要求见：

```text
docs/HEAVY_GRN_DOCKER_REPRODUCIBILITY.md
docs/HEAVY_GRN_RUNTIME_REQUIREMENTS.md
```

快速检查命令：

```bash
PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python \
  scripts/probe_heavy_grn_requirements.py
```

## 2. API / Provider 配置

API provider 配置只应放在本地 `.env.local`。

不要在任何 md、代码、测试、commit message 中写入：

- API key
- token
- sudo password
- private proxy credential

`.env.local` 不应进入 git。

## 3. 当前主要命令

### 3.1 Agent 入口

```bash
$PY -u run_agent.py run --dataset <dataset_key> --max-steps 4 --fast-mode --direct-mode
```

默认 spatial-domain candidate pool 大小为 5。

```bash
$PY -u run_agent.py --dataset <dataset_key> --candidate-tool-count 5
$PY -u run_agent.py --dataset <dataset_key> --candidate-tool-count 8
```

GT 只用于 evaluation，不用于 agent 内部工具选择。

当前 contract-driven smoke 示例：

```bash
$PY -u run_agent.py run \
  --dataset benchmarkst_mvc \
  --user-goal "Only spatial domain detection. Do not perform downstream analysis." \
  --tool-selection-report docs/tool_strategy/tool_selection_report_dry_run_real_benchmarkst_mvc.json \
  --output-dir outputs/contract_direct_sdd_smoke_benchmarkst_mvc_rerun_20260602 \
  --max-steps 1 \
  --max-iterations 1 \
  --max-debate-rounds 1 \
  --fast-mode \
  --direct-mode \
  --no-scout
```

该命令已完成真实 direct-SDD smoke：`banksy_domains`，ARI `0.5587`，NMI `0.6769`，PAS `0.01657`。

### 3.2 Reproducibility subcommands

这些命令来自历史 DLPFC reproducibility 体系，仍可作为工程复现工具使用，但当前论文主线已经切到 SDMBench external benchmark。

```bash
$PY -u run_agent.py bless  --dataset dlpfc --k 4
$PY -u run_agent.py replay --dataset dlpfc --strict
$PY -u run_agent.py eval   --dataset dlpfc --k 30
```

### 3.3 Baseline runner

单工具 baseline：

```bash
$PY -u scripts/run_baseline.py \
  --tool <tool_id> \
  --dataset <dataset_key> \
  --seed 42 \
  --out outputs/baselines/<dataset_key>/<tool_id>
```

统一 runner 仍保留：

```bash
$PY -u scripts/run_baseline_unified.py \
  --tool <tool_id> \
  --dataset <dataset_key> \
  --seed 42 \
  --out outputs/baselines/<dataset_key>/<tool_id>
```

注意：当前 SDMBench paper method runner coverage 仍有缺口，尤其是 `SCAN-IT`、`SpaGCN`、`Louvain`、`Leiden`、`stLearn` 尚未作为当前 SDMBench paper method 的一等 runner 全部接入。不能因为 runner 缺失，就把这些 paper leader 当作不存在。

## 4. 关键测试 / 校验

Python 语法检查示例：

```bash
$PY -m py_compile run_agent.py scripts/run_baseline.py
```

GT metric 测试：

```bash
$PY -m pytest -q tests/test_ground_truth_metrics.py
```

当前 tool-selection contract / direct-SDD 相关回归测试：

```bash
$PY -m pytest \
  tests/integration/test_tools_json_schema.py \
  tests/test_tool_hard_filter_strategy.py \
  tests/test_tool_selection_report_dry_run.py \
  tests/test_dryrun_real_alignment.py \
  tests/test_profile_to_tool_selection_dry_run.py \
  tests/test_build_representative_real_profile_reports.py \
  tests/test_tool_selection_contract.py \
  tests/test_tool_selection_contract_real_reports.py \
  tests/test_planner_contract_real_reports.py \
  tests/test_planner_morphology.py \
  tests/test_orchestrator_replan.py::test_direct_sdd_fast_path_skips_llm_debate \
  tests/test_orchestrator_replan.py::test_direct_sdd_fast_path_skips_vlm_even_when_figures_exist \
  tests/test_orchestrator_replan.py::test_direct_sdd_fast_path_uses_platform_defaults_without_scout \
  tests/test_orchestrator_replan.py::test_direct_sdd_fast_path_uses_tool_selection_contract_without_scout \
  tests/test_orchestrator_replan.py::test_run_threads_tool_selection_contract_into_planner \
  tests/test_orchestrator_replan.py::test_run_threads_scout_report_into_plan_to_analysis_steps \
  tests/test_orchestrator_replan.py::test_run_threads_max_rounds_into_debate_plan \
  tests/test_run_agent_accuracy.py -q
```

最近一次结果：`65 passed`。

完整 representative workflow 示例：

```bash
set -a; . ./.env.local; set +a
PYTHONPATH=src QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg \
$PY -u run_agent.py \
  --dataset istbench_dlpfc_sample1 \
  --output-dir outputs/representative_full_istbench_dlpfc_sample1_<new_tag> \
  --max-steps 4 \
  --candidate-tool-count 5
```

注意：`outputs/representative_full_istbench_dlpfc_sample1_v4/` 已完整收尾但有
非 SDD CellVoyager goal drift；`..._v5/` 中途停止且无 `result.json`，不要作为
完成 run 引用。

MENDER 31-slice loader smoke 当前已经通过，相关状态见：

- `docs/validation_audits/VALIDATION_AUDIT_20260531.md`
- `docs/CURRENT_PROJECT_STATUS.md`

## 5. Baselines 环境概览

`baselines/` 是独立 baseline apparatus，不是 agent 主代码。

主要内容：

- `baselines/runners/`：每个工具的 runner
- `baselines/envs/`：conda env yml、lock、R postinstall、缓存
- `baselines/docker/`：Dockerfile 和 compose
- `baselines/nextflow/`：Nextflow 模块
- `baselines/tools_src/`：部分工具源码或归档

历史上维护过多套环境：

- main spatial-explorer venv
- `legacy_pyg`
- `modern_pyg`
- `mender_env`
- `nicheformer_env`
- `cellcharter_env`
- `r_spatial`
- 若干 Docker 镜像

这些信息的详细历史曾经在旧 root 环境文档中展开过；当前已合并为本简版。实际执行时，应优先看 runner 当前代码、`docs/environment_freeze/` 和 env lock，而不是旧的历史环境状态。

## 6. Docker / smoke 说明

Docker 体系主要用于工具隔离和大规模 connectivity smoke。

常用路径：

```text
baselines/docker/
baselines/envs/
baselines/scripts/
scripts/smoke_in_docker.sh
```

历史 root reproducing 文档中记录过旧工具 connectivity gate；该信息现在只作为环境历史参考。当前 registry-level smoke 是 140 工具，当前项目主线不是重复历史 connectivity，而是：

1. 维护 SDMBench external benchmark；
2. 保证当前需要的 runner 可以运行；
3. 对 Hu2024 / iSTBench / NAR2025 / MENDER 做严格 validation cleanup（NAR2025 完整 ARI 矩阵、BenchmarkST 全 7 指标、iSTBench raw CSV 已整理；跨基准对照见 `CrossBenchmark_comparison_map.xlsx`，跨基准 metric 重算须保证 GT 一致）。

## 7. 数据路径

当前 canonical raw 目录是：

```text
data/raw_external/sdmbench/
data/raw_external/hu2024_benchmarkst/
data/raw_external/mender/
```

更详细的数据目录说明见：

- `docs/DATASETS.md`

不要把旧下载目录、截图目录或未核对压缩包直接注册成 loader 主路径。

## 8. 当前不要做

- 不要恢复旧 root 级 md 作为项目入口；root `README.md` 只保留当前 docs 指针，`docs/` 是当前详细文档根目录。
- 不要从 Windows Python / PowerShell 运行项目。
- 不要在文档里写入 API key 或 token。
- 不要把 MENDER 教程截图或 Supplementary heatmap 写成严格 paper source data。
- 不要把 Hu2024 坏包混进正式实验。
- 不要删除当前 `docs/leaderboard10_20260609/`、`docs/environment_freeze/`、`docs/tool_strategy/`、`docs/validation_audits/`、`docs/nature_methods_scope/`、`data/datasets/`、`data/derived/` 或 retained `outputs/`。
- 不要把 `outputs/` 当作需要进 git 的结果目录。

## 9. 当前阅读顺序

1. `docs/README.md`
2. `docs/CURRENT_PROJECT_STATUS.md`
3. `docs/tool_strategy/AGENT_WORKFLOW_AND_ROADMAP_20260602.md`
4. `docs/tool_strategy/PLANNER_CONTRACT_SMOKE_AUDIT_20260602.md`
5. `docs/DATASETS.md`
6. `docs/validation_audits/REPRESENTATIVE_EXECUTION_TABLE_20260602.md`
