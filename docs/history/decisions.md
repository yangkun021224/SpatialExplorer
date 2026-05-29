# Key Technical Decisions

设计层面的决策——为什么这么做（不是怎么做的）。

---

## D1 — Bless-Replay-Eval 三段式复现性架构

**问题**：LLM agent 在 `temperature=0` 下仍有 chained-call variance。DLPFC ARI 从 0.5487 → 0.19/0.33 之间漂移，无法直接发表。

**方案**：
- **Bless (K=4)**：跑 4 个并行候选，按 score 选最佳作为 golden，钉死 notebook + adata + environment snapshot
- **Replay (strict / allow-regenerate)**：六维 gate（data SHA / packages / python minor / cli args / age / prior failures），同环境下 nbclient bit-exact 重跑
- **Eval (K_eval=30)**：单独跑 30 次产出 ARI/NMI 分布（mean ± std + Wilcoxon 显著性），用于论文 Table 1

**为什么不直接锁随机种子？**：CUDA atomic ops（PyG scatter）+ STAGATE/BANKSY 内禀非确定性，无法 bit-exact 锁。GraphST 可以；K_eval 故事正好覆盖剩余 variance。

---

## D2 — 预注册的 Scoring 公式

**公式**：
```
score = 0.50·ARI
      + 0.20·NMI
      + 0.15·real_tool_ratio    (delivered canonical <tool>_domains / selected real tools)
      + 0.10·(1 - min(fix_count, 9)/9)
      + 0.05·step_completion    (completed_steps / total_steps)
```

**为什么这样配权**：
- ARI 是主指标但 NMI 是补充（消除 chance level 影响）
- `real_tool_ratio` 防 cherry-pick：如果 agent 静默用 leiden 替代 GraphST/STAGATE，分数会掉
- `fix_count` 容忍≤2 次自愈，惩罚>2
- `step_completion` 防"早停拿高分"

**实现**：`src/spatial_explorer/reproducibility/scoring.py::score_run(result_path, weights=None)`，永不 raise，缺字段返回 0。weights 默认从 `CONFIG.reproducibility` 读，可以 override。

**预注册时间**：2026-06-30 之前在 OSF 锁定（投稿前），避免审稿人质疑"事后调参"。

---

## D3 — Repair Agent 三层防御

**问题**：Replay 偶尔会因为 API drift、deprecated kwarg、路径变化失败。希望"小修但绝不弱化"。

**三层**：
- **L1 (Prompt)**：`prompts/repair_agent.txt` 明确说明 5 类允许（path_fix / deprecated_api / env_var / device_fallback / import_path）+ 4 类禁止（删除 real tool import / 替换算法 / 改 PROTECTED_KWARGS / 删除 cell）
- **L2 (AST whitelist)**：`reproducibility/ast_diff.py::validate_diff(old, new)` AST 解析后对比：
  - 检查 `REAL_TOOL_TOKENS = {graphst, stagate, banksy, novae, spagcn, bayesspace}` import/call 不被删除
  - 检查 `PROTECTED_KWARGS = {n_clusters, n_top_genes, n_pcs, n_neighbors, resolution}` 不被改
  - 否则拒绝该 patch
- **L3 (Reviewer LLM)**：`prompts/repair_reviewer.txt` 独立 LLM 看 (error / old / new / AST signals)，返回 `approve|reject`

**任何一层 reject → patch 不应用**。`reproducibility/repair_agent.py::repair_notebook(...)` 35/35 测试全过。

---

## D4 — Six-dimensional Replay Gate

`reproducibility/replay.py::gate_check(golden_meta, current_h5ad, current_args, golden_max_age_days)`：

| Gate | 失败时 |
|---|---|
| data_sha256 | adata.h5ad SHA256 ≠ golden → 失败（数据变了） |
| key_packages | scanpy/anndata/torch/litellm/GraphST/STAGATE/novae/celltypist 等 17 个版本 ≠ golden → 失败 |
| python_minor | python major.minor ≠ golden → 失败 |
| cli_args | gating 关键 args（max_steps/fast_mode/direct_mode/...) ≠ golden → 失败 |
| age_days | golden 超过 `golden_max_age_days`（默认 180）→ 失败 |
| prior_failures | `replay_history` 里有 unresolved 失败 → 失败 |

`--strict` 模式任一失败即 halt；`--allow-regenerate` 模式调 Repair Agent 尝试小修。

---

## D5 — Adaptive Parallelism

**问题**：bless K=4 时如果 GPU 内存不够会全跪。

**方案**：`reproducibility/bless.py::compute_adaptive_parallelism(k_target, gpu_mem_per_run_gb, ram_per_run_gb, max_parallel)`：
```python
K_actual = max(1, min(K_target, K_by_gpu, K_by_ram, max_parallel))
```
- `K_by_gpu = free_gpu_gb // gpu_mem_per_run_gb`（默认 6 GB/run）
- `K_by_ram = free_ram_gb // ram_per_run_gb`（默认 10 GB/run）
- `max_parallel` from CONFIG（默认 4）

24 GB 4090 上跑 DLPFC ≈ K=2-3。

---

## D6 — 18-slice GT-only Dataset（3 平台覆盖）

**为什么 3 平台**：
- **Visium (spot, 55μm)**：DLPFC 12 slices，最经典的 layer GT 数据集（Maynard 2021 Nat Neuro）
- **Xenium (single-cell, ~3μm)**：Janesick Breast Rep1/Rep2 + paired CytAssist Visium，10x 自己出的官方对照（Cell Type Annotations Excel 已下）
- **Stereo-seq (sub-cellular bin, 0.5μm→bin50)**：MOSTA E9.5/E14.5/E16.5_E1S1（Chen 2022 Cell），覆盖 mouse embryo 发育时序

**为什么 18 slice 够**：参照 Nat Methods 同类工作 Hu 2024（34 slices / 7 平台）和 GHIST 2025（10-15 slices / 2 平台），18 slices 落在中间位置，且 100% GT 覆盖。

---

## D7 — 6-conda-env baseline 架构（按 torch/PyG 兼容性切分）

**为什么不是一个 venv**：
- CCST + conST + SpaceFlow 要 torch 1.11 + PyG 2.0 + py3.8
- DeepST + STAligner + SEDR 要 torch 2.1 + PyG 2.4 + py3.10
- CellCharter 要 py3.12 + scvi-tools
- MENDER 要 py3.9 CPU only
- Nicheformer 要 torch 2.5.1 + numpy 1.26.4 + py3.10
- BayesSpace/PRECAST/SpatialPCA 要 R 4.3 + Bioconductor 3.18

**Subprocess + JSON IPC**：`scripts/run_baseline_unified.py::TOOL_ROUTES` 把每个工具路由到对应 env，`conda run -n <env>` 跑，结果写 `result.json`。

---

## D8 — User-Assisted Download Protocol

**起因**：CN 大陆访问 codeload.github.com 20-200 KB/s，访问 bioconductor.org 数据包甚至 8 KB/s。等下载会浪费用户时间。

**规则**（用户明确指令）：
> "如果你遇到下载很慢的包或者资源很大的，下载需要超过 2 分钟的，你直接告诉我下载链接和放置的路径，我直接去下载即可！严格禁止一直等待下载，这样会耽误我很多时间！！"

**操作**：
- 检测到下载 >2 分钟 → 立即停下，给用户一个 markdown 表格（URL + 目标路径）
- 用户从 host 浏览器（直连 / 翻墙）下载完丢到对应路径
- 文件名约定：`<pkg>-HEAD.tar.gz`（GitHub） / `<pkg>_<version>.tar.gz`（CRAN/Bioc）
- 缓存目录：`baselines/envs/gh_tarball_cache/` 和 `baselines/envs/bioc_data_cache/`

**自动消费**：
- R：`r_spatial_postinstall.R::cached_tarball(pkg)` 检查 `/opt/gh_tarball_cache/<pkg>-HEAD.tar.gz`，命中就 `remotes::install_local(...)`
- Docker：`Dockerfile.r_spatial` 把 `curl` 替换成 bash shim，命中 `/opt/bioc_data_cache/` 就 `cp` 出来

---

## D9 — Stale Docs 修订到 WSL 模型

**起因**：2026-05-24 用户说"过时的 CLAUDE.md这个你更新一下，我们是可以使用 claude code 自己开启 wsl 的 Linux 终端，去并行的运行这个 agent 完整测试的"。

**改动范围**（4 个核心 md）：
- `CLAUDE.md` line 39 "Do NOT run `run_agent.py` ... user runs in PowerShell" → "Run things yourself: Claude Code runs in WSL Linux"
- `HANDOFF.md` line 113 "Do NOT run run_agent.py yourself" → "Run end-to-end yourself in WSL"
- `PROJECT_STATUS.md` "test_orchestrator_real.py is a PowerShell e2e harness" → "stale; run from WSL like everything else"
- 所有 powershell blocks → bash blocks
- `src;vendored` → `src:vendored`（Linux 分号 → 冒号）
- `F:\Resource\...` → `/mnt/f/Resource/...`
- `flashapi` 字面量 → `.env.local` 泛指（API proxy 已轮转多次）

**Soft guardrails 保留不动**：因为这些是 ARI 0.54 milestone 的支撑（parallel-tool rule / top_k=5 / `<tool>_leiden_fallback` 契约等）。
