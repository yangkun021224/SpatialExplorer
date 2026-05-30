# SpatialExplorer 当前项目状态

更新时间：2026-05-30  
当前阶段：P1 三平台验证完成，P1.1 小 baseline 对比完成，下一步进入 planner/tool-selection cleanup。

---

## 1. 项目现在到底是什么

SpatialExplorer 现在的定位是：**自主多平台空间转录组分析 agent**。

输入一个受支持的数据集，系统自动完成：

1. 读取 Visium / Xenium / Stereo-seq 数据。
2. DataScout 识别平台、规模、GT 类别数、数据拓扑和推荐工具。
3. Planner / Analyst / Moderator 生成并审核分析计划。
4. Analyst 在 Jupyter kernel 里执行真实工具代码。
5. 输出 notebook、图、`result.json`，并计算 ARI/NMI。

当前目标不是击败 SOTA，也不是刷 leaderboard。当前论文/项目目标是：**证明 agent 能在三个平台上自动产出接近 typical/average tool 的可信结果**。

---

## 2. 当前代码和环境状态

当前主线状态：

- 代码管线稳定。
- `.env.local` 已切到单 provider：`claude-sonnet-4-6` via `https://9527code.com`。
- `.env.local` 是 gitignored，本仓库文档不记录密钥。
- WSL Linux 是唯一执行环境；不要从 PowerShell / Windows Python 跑项目。
- `outputs/` 是 ignored，实验结果默认不进 git。

近期关键提交：

- `cd144ee`：修 direct execution 和 honest metrics。
- `73b7eba`：大切片 SDD 使用 verified Novae local override。
- `a358437`：记录 P1 三平台验证。
- `d1062ef`：baseline Novae checkpoint 选择和 `--no-h5ad`。
- `fc986ce`：记录 P1.1 小 baseline 对比。

---

## 3. 数据集现状

当前 FINAL roster 是 3 平台、17 个切片：

| 平台 | 数据集 | 规模 | GT | 当前用途 |
|---|---|---:|---|---|
| Visium | DLPFC 12 slices (`dlpfc_151507`..`dlpfc_151676`) | 47,329 spots × 33,538 genes | `layer_guess_reordered` | 主平台验证 / DLPFC baseline 参考 |
| Xenium | V1 Mouse Brain MS1/2/3 | 162,033 / 154,654 / 158,047 cells × 248 genes | Salas Allen Brain Atlas P56 manual labels | P1 使用 MS1 |
| Stereo-seq | MOSTA E11.5 / E12.5 | 30,124 / 51,365 bins × ~27k genes | `annotation` organ labels | P1 使用 E11.5 |

旧数据集仍保留但不再作为主线：

- Janesick Xenium breast：缺少合适 paper GT 对比，退为 supplementary。
- MOSTA E9.5 / E14.5 / E16.5：退为 supplementary；主线用 Hu2024 对齐的 E11.5/E12.5。

---

## 4. P1 三平台 agent 结果

P1 的目的：证明 agent 能在三个平台端到端跑通，并给出可评估结果。

输出目录：`outputs/p1_three_platform_20260530/`

| 平台 | Dataset | Agent best column | ARI | NMI | 解释 |
|---|---|---|---:|---:|---|
| Visium | `dlpfc_151673` | `graphst_domains` | **0.6465** | 0.7445 | 强，已超过当前 typical-tool 目标线 |
| Xenium | `xenium_v1_mouse_brain_section_1` | `novae_domains_17` / `novae_domains` | **0.1989** | 0.3717 | 可跑通，但工具选择偏弱 |
| Stereo-seq | `mosta_e11.5` | `novae_domains_19` / `novae_domains` | **0.3251** | 0.4180 | 跑通且高于 Novae baseline，但弱于 SPACEL/ADEPT |

重要说明：

- DLPFC 使用 verified GraphST local override。
- Xenium / MOSTA 使用 verified Novae zero-shot local override，主要是为了避免大切片上 LLM 生成复杂 BANKSY+Novae 代码导致长时间失败。
- 这证明 pipeline 稳定，但也暴露出大切片工具选择还需要改。

---

## 5. P1.1 小 baseline 对比

P1.1 的目的：不是一次性跑 21 个工具，而是先选代表性工具建立 typical-tool 参考线。

输出目录：`outputs/p1_1_small_baselines_20260530/`

### Xenium MS1

| Tool | ARI | NMI | Runtime | 状态 |
|---|---:|---:|---:|---|
| BANKSY | **0.6123** | **0.7367** | 1226.6s | 成功，当前强 baseline |
| Novae | 0.2218 | 0.3734 | 166.8s | 成功，和 agent 路线直接可比 |
| GraphST | — | — | 0s | hard-gated: `n_obs=162033 > max_spots=25000` |
| STAGATE | — | — | 0s | hard-gated: `n_obs=162033 > max_spots=20000` |
| SPACEL | — | — | 0s | load 失败：`No module named 'openai'` |

结论：agent Xenium ARI **0.1989** 接近 direct Novae baseline **0.2218**，但远低于 BANKSY **0.6123**。下一步 Xenium 要让 planner 在预算允许时选择 verified BANKSY。

### MOSTA E11.5

| Tool | ARI | NMI | Runtime | 状态 |
|---|---:|---:|---:|---|
| ADEPT | **0.4296** | 0.6239 | 1927.3s | 成功，当前最强 |
| SPACEL | 0.4090 | **0.6251** | 82.6s | 成功，速度/效果都很好 |
| Novae | 0.2560 | 0.4141 | 703.4s | 成功，和 agent 路线直接可比 |
| GraphST | — | — | 0s | hard-gated: `n_obs=30124 > max_spots=25000` |
| STAGATE | — | — | 0s | hard-gated: `n_obs=30124 > max_spots=20000` |
| BANKSY | — | — | ~136s before stop | full-gene run 内存风险，未出结果 |

结论：agent MOSTA ARI **0.3251** 高于 direct Novae baseline **0.2560**，但低于 SPACEL/ADEPT。下一步 Stereo-seq 应优先暴露 verified SPACEL/ADEPT。

Novae checkpoint 说明：agent 和 baseline 都尝试 mouse checkpoint，但本机只有 `MICS-Lab/novae-human-0` 缓存，无法联网拉 `MICS-Lab/novae-mouse-0`，所以 Novae 数字实际都是 human-checkpoint fallback。两者之间比较是公平的，但论文/文档里必须如实说明。

---

## 6. 当前最重要的问题

当前不是“代码跑不通”，而是“planner 在大切片上的工具选择不够强”。

具体问题：

1. Xenium MS1 上，agent 默认 Novae 路线太保守，BANKSY 明显更强。
2. MOSTA E11.5 上，SPACEL 和 ADEPT 明显强于 Novae。
3. GraphST / STAGATE 对 Xenium/MOSTA 大切片有 hard gate，不能作为当前有效路线。
4. MOSTA full-gene BANKSY 内存风险高，不能盲跑，需要先做 HVG/downsample/memory-control。
5. Xenium SPACEL baseline 有环境/依赖问题，需要修 loader/import 后才能评价。

---

## 7. 之后计划

### P2.1：planner/tool-selection cleanup

目标：让 agent 在 Xenium/MOSTA 上不要只走 Novae，而是根据数据规模和预算选择更强的 verified route。

优先级：

1. Xenium：给 planner 暴露 verified BANKSY 路线。
2. MOSTA：给 planner 暴露 verified SPACEL/ADEPT 路线。
3. 保留 Novae 作为 fast/low-cost route，而不是唯一默认路线。
4. 明确 runtime budget：BANKSY/ADEPT 慢但强，SPACEL 快且强，Novae 中等但效果弱。

### P2.2：高风险工具资源控制

目标：避免大切片一跑就 OOM 或长时间无效等待。

优先级：

1. MOSTA BANKSY 增加 HVG/downsample/matrix-efficient control 后再跑。
2. 对大切片工具增加更细的内存/规模 gate。
3. 基线 runner 继续支持 `--no-h5ad`，默认避免写大 label h5ad。

### P2.3：修 Xenium SPACEL baseline

目标：确认 SPACEL 在 Xenium MS1 上到底是有效 baseline 还是不适配。

优先级：

1. 修 `No module named 'openai'` 的环境问题。
2. 重跑 Xenium SPACEL。
3. 如果成功，再把它加入 Xenium typical-tool reference。

### P2.4：再跑 agent 对照实验

目标：验证 planner cleanup 是否真的提升 agent。

建议顺序：

1. Xenium MS1 agent with verified BANKSY route。
2. MOSTA E11.5 agent with verified SPACEL route。
3. 必要时再跑 ADEPT route。
4. 比较新 agent 结果 vs P1.1 baselines。

---

## 8. 当前不要做什么

暂时不要：

1. 不要一次性跑 21 个 SDD baseline。
2. 不要盲跑 MOSTA full-gene BANKSY。
3. 不要追 SOTA 数字。
4. 不要把 fallback 结果改名成 canonical `<tool>_domains`。
5. 不要从 Windows / PowerShell 跑项目。
6. 不要动 `vendored/cellvoyager`，除非明确需要。
7. 不要提交 `.env.local` 或输出目录里的大结果。

---

## 9. 快速决策结论

当前项目是稳定的：P1 已经证明三平台 agent 能跑通；P1.1 已经给出 Xenium/MOSTA 的典型工具参考线。

下一步的核心任务很集中：

**把大切片 planner 从“保守 Novae-only”改成“预算感知的 verified route 选择”：Xenium 走 BANKSY，MOSTA 走 SPACEL/ADEPT，Novae 作为快速备选。**
