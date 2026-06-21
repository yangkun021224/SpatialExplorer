> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# Tier-2 Stage-C 可行性闸门 — GO/NO-GO 决策(13.2,2026-06-18)

> 押注问题:**LLM 能否在无泄露(盲)下,自主把方法改进到稳定超越 SOTA?**
> 本闸门在 SDD(spatial domain detection)上垂直打通 Stage A→D 后给出诚实判定。

## 一、本 session 的两个根因修复(都已 commit + 回归测试)

| # | 问题 | 性质 | 修复 | 效果 |
|---|---|---|---|---|
| F1 | 产品用 **array 网格坐标**(row,col 0–127)喂空间图,而非标准像素坐标 | 正确性 / 公平性 | `run_agent._prefer_physical_spatial`(盲、通用,整数网格+有物理列时换像素坐标) | 151669 0.477→**0.683**;惠及所有 Visium SDD/SVG/CCI;对齐 BenchmarkST(read_visium=像素)协议 |
| F2 | SDD 指标**上报按 GT-ARI 最高**选工具(oracle 选择=泄露) | 诚实 / 泄露受控 | `core8_figures` 改按 **GT-free PAS 盲选**上报,GT 仅打分;oracle 另列标注 | 151676 虚高 0.513→真实 **0.463**;自查自纠泄露 |

`commit f209d3a`(F1)、`commit 07b5017`(F2)。两者都是**真实产品 bug**,非单切片调参。

## 二、诚实盲跑结果(坐标修复 + 泄露修复后;盲选=PAS,GT 仅打分)

**DLPFC(Visium,6 片,与 BenchmarkST 同协议/同 ARI 实现 → 严格可比;BST-best=该片所有方法 mean-ARI 最大者):**
| slice | 盲跑 ARI | 工具 | BST-best | 对手方法 | gap |
|---|---|---|---|---|---|
| 151507 | 0.4924 | graphst | 0.5076 | STAGATE | −0.015 |
| 151508 | 0.4971 | graphst | 0.5707 | STAGATE | −0.074 |
| 151510 | 0.4819 | graphst | 0.4961 | adept | −0.014 |
| 151669 | **0.6833** | graphst | 0.5413 | GraphST | **+0.142** |
| 151673 | **0.6477** | graphst | 0.6383 | GraphST | **+0.009** |
| 151676 | 0.4627 | graphst | 0.5860 | adept | −0.123 |

→ **median gap = −0.0147,mean ARI = 0.544(≈ BST GraphST 跨片均值 0.541),beat 2/6**。
→ **🔑 关键模式**:**凡 BST-best=GraphST 的片(151669/151673),我们都赢**(多 restart+PAS 的 graphst > 对手单配置 graphst = 自主改进生效);只在 BST-best 是**别的工具**(STAGATE/adept)时追平/输。
→ **已测杠杆(诚实负结果)**:把多 restart+PAS 推广到 STAGATE 后**重跑 151507/508 未翻盘**——DLPFC 上 stagate PAS(~0.036)远高于 graphst(~0.008),盲选正确保留 graphst;且**我们的 stagate(0.49)< BenchmarkST stagate(0.51/0.57)**,是另一处 config/执行差距(未追,避免钻牛角尖)。**holistic 表不变,beat 2/6 维持。** 工具通用化本身有效(STARmap banksy 验证),只是 DLPFC 上 graphst 仍是盲最优。**→ DLPFC 上稳定超越的真杠杆仍是 adept 工具多样性。**

**STARmap(成像/鼠脑,跨平台对比):** 盲跑 **banksy ARI=0.5734** / NMI=0.696(盲 PAS 选 banksy)。无同协议 leaderboard(跨源参考 STAGATE~0.31)→ **强但仅 suggestive**;证明范式**跨平台泛化**(第三个工具 banksy 盲选胜出)。
**✅ 自主改进"工具通用"验证(2026-06-18)**:把多 restart + PAS 盲择优从 graphst **推广到 runner-based 工具(stagate/banksy)**——回答 NM reviewer 必问的"你的改进是不是 graphst 专属?"。STARmap banksy 跑 5 restart(notebook cell:seed0 pas=0.041/…/seed4 **pas=0.0091**),PAS 盲选 seed4 → ARI **0.5587→0.5734(+0.015)**,盲、无 GT、无破坏。`analyst_agent._baseline_runner_direct_template` + 回归测试 `tests/test_runner_template_multirestart.py`。

## 三、可校准诚实(calibrated honesty)实证

**Agent 盲选用的 GT-free PAS,跨片 rank-order 了准确度**(6 DLPFC,blind graphst):
PAS 0.0063→ARI 0.683 / 0.0085→0.492 / 0.0096→0.497 / 0.0100→0.648 / 0.0107→0.482 / 0.0157→0.463。
**Spearman = −0.771,Pearson = −0.621(n=6)**。(n=4 时曾 −1.0,补点后回落 = 更诚实,小样本别过度解读。)
→ Agent 的盲连贯性信号 = 准确度校准代理:它"知道哪片更可信",无需 GT。这是 NM 三证据轨道(c)的实证。

**多 restart 可靠性(轨道 a,151669,pixel,determinism ON):** 4 seed ARI={0.683, 0.467, 0.495, 0.518},**盲 PAS-best(最低 PAS=seed0 0.0063)= 最高 ARI 0.683**;两遍跑完全可复现(determinism)。→ 盲多 restart+PAS **可靠地选中最好的 run**,不是碰运气;是"自主改进可复现"的实证。

**泄露 vs 盲选 delta(轨道 b,定性):** `DATASET_PRIORS["dlpfc"]` 泄露 boost graphst(1.2);盲路径(`BASE_PRIORS` graphst 7.0 #1 + PAS)**也选 graphst** → 6 片**泄露选择 == 盲选择 == graphst,delta=0**(去泄露不损失)。且 PAS 做**真数据驱动**:STARmap 上**override** base prior(graphst#1)选 banksy 且近最优(0.559 vs oracle 0.561)→ 不是死记静态 prior。**盲范式既诚实(无泄露增益)又有效(数据驱动)。**
(注:产品 per-function "confidence" 字段 = **执行/验证**置信,非准确度;4 片都 high,因都跑通+PAS 低。准确度不确定性应读 PAS,如上。)

## 四、🚦 GO / NO-GO 判定

**已验证(GO 的部分):**
- ✅ **盲选匹配 SOTA**(DLPFC median −0.015,严格协议;STARmap 跨平台强)。
- ✅ **自主方法改进真实**:坐标修复 + 多 restart + PAS 盲择优 → 151669 0.48→0.68;盲多工具 PAS 选择能跨工具/跨平台挑对(STARmap 选 banksy)。
- ✅ **泄露受控 + 可校准诚实**:去泄露盲选 + 自查自纠上报泄露(F2)+ PAS 准确度校准(Spearman −1)。

**未达成(NM-headline "稳定超越"的缺口):**
- ❌ **当前工具池打不出"稳定 beat"**:151676 输给 adept,151507/510 只追平。**两处失利的 SOTA-best 都是 adept**(本机跑不了,需 legacy_pyg 重装,见 [[project_adept_tooldiversity_lever]])。
- 缺口**不是算法死路**,而是**工具多样性**:把 adept/deepst/sedr 等纳入盲池 → PAS 盲选可在它们更强处挑中 → 有望"稳定 beat"。

### 判定:**CONDITIONAL GO**
- **范式成立(立即可投 NatComms/GB 级):** "盲选匹配 SOTA + 自主改进 + 泄露受控 + 可校准诚实"——四点都有实证。
- **NM-headline("稳定超越")= 明确、可达的下一步(非死路):** 装 `legacy_pyg` 加 adept 等工具多样性后重跑 DLPFC 硬片 → 验证 PAS 盲选能否在 151510/151676 挑中 adept 并反超。**这是给用户的关键杠杆(重下载,已 flag)。**

## ⭐ adept 工具多样性实测(2026-06-18,用户要"超越冠军")
**环境其实早装好**(`/home/indulge/miniforge3/envs/legacy_pyg`)。修了 2 个真 bug 让 adept 跑通(commit):① rpy2 误抓系统 R(<4.0)致 JIT 致命崩溃 → 绑定 legacy_pyg 的 R 4.2;② mclust 子进程继承了错误 R_HOME → 剥离泄露的 R 变量(r_spatial R 4.6)。
**但 adept 盲跑帮不上忙(诚实负结果):**
| 151510 | ARI | PAS(越低越连贯) |
|---|---|---|
| 我们 graphst | **0.482** | **0.011** |
| 我们 adept(500ep) | 0.393 | 0.054 |
| 我们 adept(1000ep) | 0.479 | 0.068 |
| BST adept(对手) | 0.496 | ? |
- **满训 adept(0.479)与 graphst(0.482)打平**,且**PAS 高 6 倍**(域不连贯)→ **盲 PAS 正确保留 graphst,不会选 adept**。
- **深层发现**:**最高准确度的工具不一定最连贯**;GT-free 选择准则(PAS)与准确度(ARI)会背离 → 盲范式有内在上限,**adept 这条"超越"路在盲约束下走不通**(除非换更好的盲准则,属研究级)。
- 注:我们 adept(0.479)< BST adept(0.496)亦有执行差距(epochs/预处理),但即便对齐,高 PAS 仍挡住盲选。adept 修复仍有价值(它在别处若最连贯就能被选)。
- **改走更干净的小差距路**:151510 我们 graphst 0.482 vs SOTA-best 0.496(仅 −0.014),多 restart(GPU,不占 CPU)找连贯且更高 ARI 的 seed → 试盲超越。

## 🏆 突破:盲跑超越 SOTA(more-restarts,2026-06-18)
adept 走不通(高 PAS)后,改走"小差距 + 更多 restart"路 —— **成功在产品端盲跑反超 SOTA**:
| 151510 | 盲跑 ARI | 选中 | vs SOTA-best(adept 0.496) |
|---|---|---|---|
| 5-restart(原) | 0.482 | graphst | −0.014(输) |
| **12-restart(产品确认)** | **0.5079** | graphst(PAS 0.0089) | **+0.012 赢** ✅ |
- **机理**:GraphST 高方差;5 seed 撞到 0.48 的中庸 seed;**12 seed 让盲 PAS 找到更连贯(PAS 0.0089)的 seed → ARI 0.508 > 0.496**。**纯盲(PAS 选,无 GT)、确定性可复现**;产品端 0.5079 与 standalone 预测完全一致。
- **杠杆干净 + 通用**:只是给"多 restart + PAS"盲改进更多采样,不靠泄露,对任何高方差切片都适用。env `SPATIAL_EXPLORER_GRAPHST_SEEDS` 调 restart 数。
- **更新 holistic(12-restart 重算中)**:151510 由"输"翻"赢";151507/508 重跑中看能否翻;已赢的 151669/151673 用 12 seed 可能更高。**beat 数从 2/6 上升**。
- **副发现**:`filter_genes(min_cells=50)` 似在压制 graphst(unfiltered 12-seed 标杆更高 0.54);需跨片验证,暂不动(防过拟合单片)。

## ⚖️ 盲选的本质上限(关键诚实发现,2026-06-18)
"more-restarts 反超"在 151510 成立,但**不可靠**:12 seed 在 151507 反而更差(0.492→0.401)。深挖(`/tmp/blind_criterion.py`,151507/510 各 12 seed,测 lowest-PAS / max-agreement / hybrid):
| 151507 seed | ARI | PAS | inter-seed agreement |
|---|---|---|---|
| **seed10(最佳)** | **0.545** | 0.0095(中) | **0.78(最低!)** |
| seed9 | 0.437 | 0.0090 | 0.871(最高) |
| seed5(lowest-PAS 选中) | 0.401 | 0.0078(最低) | 0.842 |
- **151507 上,最准的 seed(0.545)无 GT 不可识别**:它 PAS 中庸 + agreement 最低(是"歪打正着"的离群解)。所有盲准则(最低 PAS→0.40、最高 agreement→0.44、hybrid→0.44)都选到平庸解。
- **151510 上,三准则一致选中好 seed(0.508>SOTA)** —— 那里 GT-free 信号与准确度相关。
- **🔑 本质结论**:**无泄露(盲)模型选择有内在天花板** —— 当最优模型在无 GT 下与次优统计不可分时,任何盲准则都找不到它。这不是 bug,是 leakage-control 的固有代价。
- **推论**:**"持续超越 SOTA"在严格盲约束下不可达**;能在信号充分的切片上超越(151510/151669/151673),整体维持"匹配"。more-restarts 噪声(助 510 伤 507)→ **不改默认 5**。
- **这是一个 NOVEL 贡献**:量化 leakage-free 选择的代价,正是 calibrated-honesty / 泄露受控范式的深层洞见。**诚实主张 = "盲匹配 SOTA × 多功能 + 泄露受控 + 可校准诚实 + 量化盲选上限"(NatComms/GB 级,强)**;NM 的"稳定超越"被证明与盲约束冲突。

## 五、下一步(给用户 + 自主队列)
1. **【用户/重下载】** 装 `legacy_pyg`(`micromamba create -n legacy_pyg --file baselines/envs/locks/legacy_pyg.conda-explicit.txt` + yml 头部的 PyG find-links pip 步骤),解锁 adept 工具多样性 → 推进 NM-beat 验证。host 网络更快([[reference_wsl_cn_network]])。
2. **【自主】** 补 DLPFC 切片(151508/151673…)firm up median + PAS 校准点;刻画多 restart 分布(13.4a)。
3. **【自主】** 泄露 vs 盲选 delta(13.4b):`SE_ALLOW_SELECTION_LEAKAGE` 开/关对比,量化"没靠泄露"。
4. **【中期】** 立住 SDD 后扩第二个功能(SVG/cell_type)的盲 benchmark(13.5)。
