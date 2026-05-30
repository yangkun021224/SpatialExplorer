# Session Snapshots — 按时间顺序的关键拐点

只记决定性事件。完整原始对话在 `~/.claude/projects/-mnt-f-SpatialExplorer/54dd901c-1997-4e6d-b24e-e6841780c12e.jsonl`（12031 messages, 27 MB）。

---

### 2026-05-20 11:04 — 项目接管

用户："你需要阅读 RESTORE_GUIDE_FOR_CLAUDE_CODE.md ... 进行恢复这个项目"。

执行：按 §0-§10 跑完 8 个 phase。

授权事项（**永久有效**）：
- `Yk15330594938@` — sudo 密码
- "我是在 wsl 中的 Linux 系统中运行，严格禁止在 Win11 下面运行"
- "对话的 api 不要修改，修改项目调用的"

---

### 2026-05-21 00:39 — DLPFC ARI 退化诊断

用户给两个 outputs 对比：`dlpfc_20260510_030332` (ARI 0.5487) vs 新跑的 (ARI 0.19-0.33)，问"是不是迁移没复现成功"。

诊断结论：**环境正常，代码正常**。退化来自 LLM agent chained-call variance（analyst 静默用 leiden 替代 GraphST/STAGATE/Novae）。

---

### 2026-05-21 05:51 — 启动复现性架构设计

用户："请你给出分析，先不要修改代码"。

分析阶段产出（无代码）：
- 5 维 score 公式
- Adaptive parallelism `K=max(1, min(K_target, K_by_gpu, K_by_ram, K_by_api))`
- 6 维 golden expiration gate
- 3 层 Repair Agent（prompt + AST + reviewer）
- 4 个 run modes (auto/bless/replay/regenerate)

---

### 2026-05-21 06:42 — Nature Methods 目标确定

用户："Nature Methods，我本地的计算机你自己查看一下配置，我可以支持长时间运行，可以做盲评，实验室数据我后期会找"。

生成 `docs/SpatialExplorer_NatureMethods_Plan_2026-05-21.docx`（52 KB，14 章 + 2 附录，含 HANDOFF 段）。

---

### 2026-05-21 07:04 — 开始实现，8-stage 完成

用户："OK 现在我们开始进行实现"。

Plan: `~/.claude/plans/enchanted-sleeping-orbit.md` 8 stages。

到 2026-05-21 10:44 8 stages 全部 done，**161/161 复现性测试 PASS**。

---

### 2026-05-21 13:00+ — Bless v1/v2 反复 & 多 API 切换

API 反复轮转：timicc.com → mzlone.top → micuapi.ai → timicc.com（充值/换组）→ micuapi.ai（最终）。

Bless v1 ARI=0.3-0.4（候选 deliver 不足）；定位为 `inject_fix_step.txt` 让"瞬时错误时换不同工具"违反 tool fidelity，**用户全部 4 层修复**（llm_utils 重试加强 + agent.py VLM 走重试 + inject_fix_step prompt 加 HARD constraints + planner_agent backstop 强制还原 real tools）。

---

### 2026-05-22 05:43 — Bless v3 成功 + Replay drift

Bless v3 candidate_02 winner **ARI=0.5240 NMI=0.6189 real_tool_ratio=0.5**（GraphST + STAGATE + BANKSY 都 delivered）。

Replay v5 49/49 cells 执行成功但 ARI 漂到 0.4790 → 诊断为 GraphST 之外的 STAGATE/BANKSY 内禀非确定性 → 加 seed 注入（PYTHONHASHSEED + CUBLAS_WORKSPACE_CONFIG + torch.use_deterministic_algorithms）。

最后 strict replay 3 次全过（~261-281s），GraphST bit-exact，STAGATE/BANKSY drift 接受为 K_eval=30 故事。

---

### 2026-05-22 08:54 — 数据集战略大转弯

用户："我现在想换数据集，就是我只做三个平台，并且数据集全部都需要有 GT 的"，并给出 `DATASET_DOWNLOAD_v4.3.md` 让我评估。

新策略：18 slices (DLPFC×12 + Xenium×3 + MOSTA×3)，约 32 GB。

授权我："你可以开始下载数据了！合理的进行！很多地方可以不需要我的同意"。

---

### 2026-05-22 12+ — 下载长征 & 健壮下载器诞生

并行 curl 互相损坏文件（flock 没用 + nohup wrapper 报 exit 0 但 curl 还在跑）。

修复：`scripts/robust_download.sh` 用 flock 互斥 + pre-pkill + truncate-on-overflow + curl --max-time 1800 + curl -C - resume。

最终 32 GB 全部下载完成，Janesick + MOSTA + paired Visium + Cell Type Annotations Excel 都到位。

---

### 2026-05-23 03:10 — 切到 Phase A（适配 + baseline）

用户："请你仔细阅读现在的项目的代码 ... 先适配，然后再优化指标 ... 加入 agent 还导致性能指标退化了"。

Phase A 完成：
- A1: Xenium cell_type CSV GT 注入（100% barcode 匹配）
- A2: 平台 gating（BANKSY 加 xenium+cosmx；GraphST/STAGATE/SpaGCN 对 xlarge 硬排除）
- A3 (deferred): 分层 subsample
- A4: tool fidelity 验证
- B: `scripts/run_baseline.py` 独立 baseline runner（4 tools）

发现并修 **G2 关键 bug** (`consistency_issues` 赋值覆盖 hard validator)。

---

### 2026-05-23 05:30 — 扩到 12 + 5 = 17 工具

用户："PRECAST、SpatialPCA、BayesSpace, CellCharter、NicheFormer，STAligner ... 我想把主流的工具配置到我的项目里面"。

提供 `docs/12工具WSL配置说明文档.md`。

授权："1. 走之前说的 6 个 conda 环境方案，按照你推荐的进行！1. Nextflow + Docker 容器！... 不要暂停问我！"

6 conda envs 全建好，12 new tools 全部 PASS on DLPFC 151673。

---

### 2026-05-23 11:20+ — 扩到 191 → 135 工具

用户："这 12+4 个一共 16 个主流工具，我还有其他的一些工具，共计 190 个左右，你不能只运行这 16 个主要的"。

实施：tools.json 191 → 修剪到 133 → 补回 nicheformer + spatialpca = **135 tools**。

用户："你能不直接跳过，你需要多次尝试失败之后才跳过！" → smoke 加 retry x3 linear backoff。

---

### 2026-05-23 16+ → 24-05-24 06+ — R postinstall 长征

R install 慢到 50-750 B/s。第一次 install bz51k1hwp 跑 50+ min 只装了 5 个 head packages，rliger hdf5r 卡死。

修复：
- 加 TUNA mirror
- `options(timeout=900, download.file.method="wget")`
- 用 `tryCatch` 包裹避免一个失败停所有
- Giotto 排除（需 R≥4.5）

---

### 2026-05-24 06+ — User-Assisted Download 协议落地

用户："如果你遇到下载很慢的包或者资源很大的，下载需要超过 2 分钟的，你直接告诉我下载链接和放置的路径，我直接去下载即可！严格禁止一直等待下载，这样会耽误我很多时间！！"

生成 `baselines/docs/R_SPATIAL_DOWNLOAD_LIST.docx` 让用户一次下载完。

用户 host 下载完丢到 `baselines/envs/gh_tarball_cache/`（17 个 tarball），`r_spatial_postinstall.R::cached_tarball()` 自动消费。

---

### 2026-05-24 09:25 — 文档 WSL 化修订

用户："过时的 CLAUDE.md 这个你更新一下 ... 不仅仅是 claude.md"。

4 个核心 md 更新到 WSL 模型（CLAUDE.md / HANDOFF.md / PROJECT_STATUS.md / README.md）。

---

### 2026-05-24 10+ — Docker 并行 build 大战

用户："继续查看一下，我电脑配置很好，看看能不能充分利用起来，多个任务并行！"

并行 9 个 docker build。结局（截至 19:50）：
- ✅ base + mender
- ❌ celloracle (velocyto wheel)
- ❌ main (pyqt5-qt5 timeout)
- ❌ nicheformer (pyarrow 源码)
- ❌ deepcell (yml 已修但未重启)
- 其余 4 个 (r_spatial / cellcharter / modern_pyg / legacy_pyg / scenicplus) 未启动或未完成

---

### 2026-05-24 11:33 — 用户切 API + 让我重读历史

用户："先暂停一下，我需要更换一个新的对话窗口 api"。

接着："由于我更换了 api，你可能需要重新去阅读这个对话框的全部历史 ... 我马上会继续这个历史对话框，提出很难的问题！"

接着："继续上面的任务！你直接按照你认为最合理的步骤进行执行！"

→ 这就是当前会话的开始点。

---

### 2026-05-24 后续 — 当前会话

用户在新对话窗口让我重读 `F:\SpatialExplorer`（实际是 `~/.claude/projects/-mnt-f-SpatialExplorer/` 的 JSONL）历史。

读完整理出来这份归档。然后用户："继续，你要把这个历史，和这个项目的说明，详细情况等等，放到一个新的文件夹下面 ... 同时需要根据项目的现状进行更新 CLAUDE.md/HANDOFF.md/PROJECT_STATUS.md/README.md/REPRODUCING.md 等等说明文档！！然后继续之前的进度"。

---

### 2026-05-30 — P1.1 Xenium / MOSTA 小 baseline 对比

用户要求：不要一次性跑 21 个 baseline，先选 4-6 个代表工具，建立 typical-tool 参考线，再比较 P1 agent 是否接近平均工具而不是追 SOTA。

执行结果：
- Xenium MS1: BANKSY **0.6123 / 0.7367**，Novae **0.2218 / 0.3734**；GraphST/STAGATE hard-gated，SPACEL 因 `openai` 缺失加载失败。
- MOSTA E11.5: ADEPT **0.4296 / 0.6239**，SPACEL **0.4090 / 0.6251**，Novae **0.2560 / 0.4141**；GraphST/STAGATE hard-gated，full-gene BANKSY 因内存风险停止。

结论：
- P1 agent 在 Xenium 上接近 direct Novae baseline，但远低于 BANKSY。
- P1 agent 在 MOSTA 上高于 direct Novae baseline，但仍低于 SPACEL / ADEPT。
- 之后的工作重点应转向 planner/tool-selection cleanup，而不是再盲目增加 SDD 目标数量。
