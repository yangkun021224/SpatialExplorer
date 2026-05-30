# Timeline — 2026-05-20 to 2026-05-24

五个阶段，按时间顺序。每一阶段记：**目标 / 产出 / 状态**。

---

## Phase 1 (2026-05-20) — 迁移恢复

**目标**：把项目从旧机 `/mnt/f/SpatialExplorer/` 的 10 个 tar 包恢复到 `/mnt/f/Resource/SpatialExplorer_Standalone/`，重建所有 venv / Julia / R。

**产出**：
- 项目源码 + .git + outputs/ + data/ + tools/ + vendored/ 全部解压到位（约 91 GB）
- 主 venv `~/envs/spatial-explorer/` (Python 3.11.15, 684 包)
- 3 个 bridge venv：`celloracle_env` / `deepcell_env` / `scenicplus_env`
- Julia 1.10.5 + ~/.julia（含 Baysor v0.7.1）
- R 4.1 → 4.6 升级（CRAN apt repo），Bioconductor 3.23（R 4.6 兼容）
- libstdc++ 升级（ubuntu-toolchain-r/test PPA 补 GLIBCXX_3.4.32）
- celloracle 重建（pybedtools wheel glibc 2.38 不兼容 → 重建）
- 32 个 untracked 文件保留（PHASE6 文档、Stage 3/4 脚本、bridges/、config.py、tool_fidelity.py、tests/）

**关键 fix**：`test_orchestrator_replan.py::_FakeAnalyst.execute_step_direct` 加 `**kwargs` 接受 `platform_context`（acc3d1d 之后的 API drift）。

**状态**：314 passed / 3 skipped / 0 failed；§10 验收清单 9/10 过（DLPFC 端到端那次还没跑）。

---

## Phase 2 (2026-05-21) — Nature Methods 复现性架构（8-stage）

**目标**：解决 DLPFC ARI 从 0.5487 (2026-05-10) 退化到 0.19/0.33 的问题——根因是 LLM agent chained-call variance（analyst 静默用 leiden fallback 替代 GraphST/STAGATE/Novae）。

**计划**：`/home/indulge/.claude/plans/enchanted-sleeping-orbit.md` 8 stage 全部完成。

**核心产出（按 stage）**：
1. **基础设施**：`run_agent.py` 加 argparse subparsers（run/bless/replay/eval，向后兼容）；`config.py` 加 `ReproducibilityConfig`（k_bless=4, k_eval=30, max_parallel=4, GPU=6GB/run, RAM=10GB/run）；`reproducibility/environment.py` 捕获 git/python/CUDA/key packages snapshot
2. **Tool Fidelity 加固**：`analyst_agent.py::_build_direct_prompt` 加 REAL TOOL REQUIREMENT 硬约束段；`tool_fidelity.py::validate_spatial_domain_step` 硬验证；`orchestrator.py` 接到 `inject_fix_step`
3. **Scoring**：`reproducibility/scoring.py` 预注册公式 `0.5·ARI + 0.2·NMI + 0.15·real_tool_ratio + 0.1·(1−fix/9) + 0.05·step_completion`（16 测试全过）
4. **Bless 子命令**：K=4 候选并行跑，自适应并发（GPU/RAM/API 限速），最佳得分 → `outputs/golden/<ds>/`，含 environment_snapshot + data_fingerprint + scoring_breakdown
5. **Replay 子命令**：六维 gate（data SHA / packages / python minor / cli args / age / prior failures），nbclient 严格执行 notebook，drift 走 Repair Agent
6. **Repair Agent 三层防御**：L1 prompt（`prompts/repair_agent.txt`，5 类允许、4 类禁止）+ L2 AST whitelist（保护 real tool 不被删除、PROTECTED_KWARGS 不被改）+ L3 reviewer LLM
7. **Eval 子命令**：K_eval=30 批量跑，checkpoint resumable，aggregate.csv + mean/std/median/IQR
8. **测试与验证**：161/161 复现性测试全过

**关键 bug 修复**：
- `orchestrator.py:849` `sr.consistency_issues = ...` 静默吞掉 hard-validator 消息 → 改 `.extend()`，否则 Stage-2 hard gate 形同虚设
- `inject_fix_step.txt` 删除"用不同工具重试"指令（瞬时网络错误时违反 tool fidelity）
- `planner_agent.py` 加 `_REAL_TOOL_TOKENS` backstop（即使 LLM 不听话也强制还原工具）
- `llm_utils.py` `max_retries=2→4`，加 5xx/502/503/504/524/timeout/overloaded 重试关键词
- `agent.py` VLM/legacy 路径也走 `_completion_with_retry`

**结果**：bless v3 candidate_02 winner `ARI=0.5240 NMI=0.6189 real_tool_ratio=0.5`（GraphST + STAGATE + BANKSY 三个 real tool 都 delivered），3 次 strict replay 全过（~261-281s）。

---

## Phase 3 (2026-05-22) — 18-slice GT-only 数据集

**目标**：投 Nature Methods 需要 GT-覆盖的多平台数据集。用户决定专做 3 个平台。

**最终 roster（约 32 GB）**：
- **Visium DLPFC LIBD HumanPilot**：12 slices (151507-510, 669-676)，GT = `layer_guess_reordered`（L1-L6 + WM，7 层；Br5595 group 是 5 层）
- **Xenium Janesick Breast** (10x)：Rep1 + Rep2 + paired CytAssist Visium FFPE，GT = `cell_type_csv`（Excel 转 CSV，20 分类）
- **Stereo-seq MOSTA**：E9.5_E1S1 (5913 bins) + E14.5_E1S1 (102519) + E16.5_E1S1 (121767)，GT = `obs['annotation']`

**关键产出**：
- `scripts/robust_download.sh` — flock 互斥 + pre-pkill 残留 + truncate-on-overflow，避免并行 curl 损坏文件
- `run_agent.py::DATASETS` 注册全部 18 slice 键（`dlpfc_151507..151676`、`xenium_janesick_breast_rep1/rep2`、`xenium_janesick_visium_paired`、`mosta_e9.5/e14.5/e16.5`）
- `_DATASET_PLATFORM` 同步映射
- `data/datasets/DATASETS.md` 自动生成的数据集详情报告（27 KB）
- `scripts/inspect_datasets.py` — 数据集结构检查器
- A1 GT 注入：`run_agent.py::_load_data` 加 `cell_type_csv` 注入块，Xenium 100% barcode 匹配（Rep1: 167780/167780, Rep2: 118752/118752, paired Visium: 4992/4992）

**A2 平台 gating 修复**：BANKSY `platform_compatibility` 加 `xenium` + `cosmx`（之前漏了）；GraphST/STAGATE/SpaGCN 对 Xenium xlarge (n>100K) 硬排除。

**Bit-exact replay 准备**：
- `notebook_builder.py::add_setup_cell` 注入 `PYTHONHASHSEED=42 / CUBLAS_WORKSPACE_CONFIG=:4096:8 / random.seed(42) / np.random.seed(42) / torch.manual_seed(42) / torch.use_deterministic_algorithms(True, warn_only=True)` + 自动 `adata = sc.read_h5ad(data_path)`
- `analyst_agent.py` 加 DETERMINISTIC SEED REQUIREMENT 段（涵盖所有 sklearn / scanpy / GraphST / STAGATE_pyG / Banksy_py 调用，必须 `seed=42` 字面量）
- GraphST 验证 bit-exact；STAGATE/BANKSY 仍 drift（PyG scatter ops + CUDA atomic 内禀非确定性）→ 接受为 K_eval=30 variance 故事

---

## Phase 4 (2026-05-23) — 17-tool baseline 扩展 → 135-tool 全谱

**目标**：审稿人会问"agent vs baseline 是否公平比较"。需要独立 baseline runner（不带 agent，直接用论文官方超参跑工具）。

**第一阶段 — 17 tools (5+12)**：
- 5 旧（已在 main venv）：GraphST / STAGATE / BANKSY / Novae / SpaGCN
- 12 新（按 torch/PyG/python 兼容性分 6 个 conda envs）：
  - `legacy_pyg` (torch 1.11 + PyG 2.0 + py3.8)：CCST / conST / SpaceFlow
  - `modern_pyg` (torch 2.1 + PyG 2.4 + py3.10)：DeepST / SEDR / STAligner
  - `cellcharter_env` (py3.12 + scvi-tools)：CellCharter
  - `mender_env` (py3.9 CPU)：MENDER
  - `nicheformer_env` (torch 2.5.1 + py3.10)：Nicheformer
  - `r_spatial` (R 4.3 + Bioconductor 3.18)：BayesSpace / PRECAST / SpatialPCA

**全部 12 PASS on DLPFC 151673**（ARI 范围 0.17–0.56）：
| Tool | ARI | NMI | 时间 |
|---|---|---|---|
| DeepST | 0.5644 | 0.7013 | 426s |
| SEDR | 0.5344 | 0.6574 | 28s |
| SpatialPCA | 0.4859 | 0.6815 | 685s |
| BayesSpace | 0.4592 | 0.5959 | 342s |
| CellCharter | 0.4417 | 0.5157 | 39s |
| PRECAST | 0.4341 | 0.5597 | 71s |
| conST | 0.3795 | 0.5775 | 272s |
| STAligner | 0.3375 | 0.5361 | 465s |
| SpaceFlow | 0.3165 | 0.4426 | 496s |
| CCST | 0.2997 | 0.4745 | 290s |
| Nicheformer | 0.2005 | 0.3573 | 12s (fallback PCA+KMeans, 无 HF checkpoint) |
| MENDER | 0.1669 | 0.3154 | 18s |

`scripts/run_baseline.py` (原 4 工具) + `scripts/run_baseline_unified.py` (统一 16 工具) + `baselines/runners/<tool>_runner.py` (每工具一个) + `baselines/runners/r_tool_runner.py` (R 通用)。

**第二阶段 — 扩到 191 → 135 tools**：用户要求审稿人不能挑"只测 16 个主流"的刺，扩到整个 tools.json。
- 191 → 修剪 → 133（删 1 个 dup + 57 过时/冷僻：scan_it/spacel/prost/eggplant/gpsa/novosparc/flashdeconv/starfysh/spacia/deeptalk/monkeybread/fastccc/dialogue/sprod/stplus/spatrack/scanorama/lazyslide/troutpy/comseg/fm_quiltnet_b16 + 37 个冷僻 REST APIs）
- 后续补回 2 个 (`nicheformer` + `spatialpca`，有 first-class runner) = **135 tools**
- 11 个 install methods：api / pip / github / R_github / R_bioconductor / R_cran / vendored / local_weights / isolated_uv_venv / binary / rust_cargo

**Smoke 测试**：
- `scripts/smoke_test_all_tools.py` — connectivity 检测器，retry x3 linear backoff
- 主路结果：108 PASS / 17 FAIL / 10 SKIP (135 总数)
- 17 FAIL 主要是 R head packages（host R 装不上的 Bioc/GitHub-only，Docker r_spatial 里能装）+ 1 transient (pubchem SSL)
- `scripts/functional_smoke.py` — 26 top-tier tools 用 50-spot toy AnnData 实测，**26/26 PASS**

---

## Phase 5 (2026-05-23 → 2026-05-24) — Docker 化 & 文档修正

**目标**：为论文发表准备"别人能复现"的 Docker 镜像。

**架构**：10-image
- `base` — `nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04` + Miniforge3
- `main` — spatial-explorer venv（~96 tools，主仓库代码）
- 6 conda envs：cellcharter / modern_pyg / legacy_pyg / mender / nicheformer / r_spatial
- 3 isolated：celloracle / scenicplus / deepcell

**CN 镜像策略**（解决 DockerHub / Bioconductor / GitHub 中国大陆访问慢）：
- DockerHub：BFSU + 163 + Tencent + 1panel.live（`/etc/docker/daemon.json`）
- conda：BFSU `mirrors.bfsu.edu.cn/anaconda`（`/root/.condarc` 烤进每个镜像）
- apt：TUNA `mirrors.tuna.tsinghua.edu.cn`（sed 改 sources.list）
- pip：TUNA `pypi.tuna.tsinghua.edu.cn`（`PIP_INDEX_URL` + `UV_INDEX_URL`）
- CRAN：TUNA `mirrors.tuna.tsinghua.edu.cn/CRAN`
- Bioconductor：TUNA `mirrors.tuna.tsinghua.edu.cn/bioconductor`
- GitHub tarball：用户协助下载，cache 在 `baselines/envs/gh_tarball_cache/` (17 个 tarball，771 MB)
- Bioconductor 数据包：cache 在 `baselines/envs/bioc_data_cache/`（含 GenomeInfoDbData_1.2.11.tar.gz）
- **curl-shim 拦截**：Dockerfile.r_spatial 在 `/usr/bin/curl` 装一个 bash wrapper，命中本地 cache 就用 cache，没命中走 `/usr/bin/curl.real`

**R postinstall**（`baselines/envs/r_spatial_postinstall.R`）：
- 用 `tryCatch` 包裹 install，失败不停后续
- TUNA mirror + `options(timeout=900, download.file.method="wget", download.file.extra="--tries=5 --timeout=30 --waitretry=10 -c")` 解决 codeload.github.com 慢
- 24 head packages：DR.SC / PRECAST / SoupX / rliger + 10 GitHub (CARD/CellChat/copykat/monocle3/nichenetr/numbat/spacexr/SCEVAN/spacedeconv/scistreer) + 8 Bioc (clusterProfiler/DropletUtils/scDblFinder/singleCellTK/SingleR/slingshot/STdeconvolve/mistyR) + 5 sub-deps (speedglm/BPCells/yaGST/scistreer/immunedeconv)
- **Giotto 排除**：需要 R≥4.5，conda env 是 R 4.3（Bioc 3.18 配对）

**Docker 现状（2026-05-24 19:50）**：
- ✅ **2 built**：`baselines-base:latest` (6.86 GB) + `baselines-mender:latest` (2.9 GB)
- ❌ **8 待 build**：r_spatial / main / nicheformer / legacy_pyg / cellcharter / modern_pyg / celloracle / scenicplus / deepcell（用户切 API 时打断了 parallel build）
- 已知失败：
  - celloracle: velocyto wheel build 缺 numpy/cython（同 phase 1 那个坑）
  - main: pyqt5-qt5==5.15.18 下载 timeout（瞬态）
  - nicheformer: pip install -e 触发 pyarrow 源码编译（conda 装的 pyarrow 不被 pip 识别）
  - deepcell: yml 已修（git+ 装 deepcell-tf，因为 PyPI 没有 ≥0.12.10），需重启

**文档同步更新（2026-05-24）**：4 个核心 md 已从 PowerShell 模式改成 WSL 模式：
- CLAUDE.md / HANDOFF.md / PROJECT_STATUS.md / README.md（5 个改完，REPRODUCING.md 是新写的）
- 把 `src;vendored` → `src:vendored`，`F:\Resource\...` → `/mnt/f/Resource/...`，flashapi 字面量 → `.env.local` 泛指

---

## 当前活跃任务（用户中断时的状态）

用户说"先暂停一下，我需要更换一个新的对话窗口 API"，然后让我重读历史，**这一份归档就是为了把当时的所有 context 持久化下来**。

**TODO**（按优先级）：
1. **修 4 个失败的 Docker build**：celloracle velocyto、main pyqt5-qt5、nicheformer pyarrow、deepcell 重启
2. 启动剩余的 5 个 child images：r_spatial / cellcharter / modern_pyg / legacy_pyg / scenicplus
3. 每个镜像 build 完后跑 `scripts/smoke_in_docker.sh <image>`
4. 把所有 `SMOKE_<image>.json` 合成 135 工具复现矩阵（NM 投稿证据）
5. 最后阶段才做端到端 reproduction（用户明确说"先不要 reproduction"）

---

## Phase 6 (2026-05-30) — P1 三平台验证 + P1.1 小 baseline

**状态更新**：上面的 Docker TODO 是 2026-05-24 中断时的历史状态。2026-05-30 用户切换到 P0/P1 稳定路线：先稳定当前代码与 API，再完成三平台 P1 代表运行，随后做 Xenium MS1 / MOSTA E11.5 的小 baseline 对比。

**P1 三平台 agent 结果**：
- DLPFC 151673：`graphst_domains`，ARI **0.6465** / NMI 0.7445。
- Xenium MS1：`novae_domains_17` / `novae_domains`，ARI **0.1989** / NMI 0.3717。
- MOSTA E11.5：`novae_domains_19` / `novae_domains`，ARI **0.3251** / NMI 0.4180。

**P1.1 小 baseline 结果** (`outputs/p1_1_small_baselines_20260530/`)：
- Xenium MS1：BANKSY **0.6123 / 0.7367**，Novae **0.2218 / 0.3734**；GraphST/STAGATE 因 n_obs 超上限 hard-gated，SPACEL 在算法前因 `openai` 缺失加载失败。
- MOSTA E11.5：ADEPT **0.4296 / 0.6239**，SPACEL **0.4090 / 0.6251**，Novae **0.2560 / 0.4141**；GraphST/STAGATE hard-gated，full-gene BANKSY 因内存风险停止。

**解释**：agent 结果接近/超过直接 Novae baseline，但不是 Xenium/MOSTA 的强 typical-tool reference。下一步不是追 SOTA，而是让 planner/runtime 在大切片上可控地选择更强的验证路径：Xenium 优先暴露 BANKSY；MOSTA 优先暴露 SPACEL/ADEPT；BANKSY on MOSTA 需要先做 HVG/downsample/memory control。
