> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# 盲选目标函数研究 — 结论(Phase A/B,2026-06-19)

**问题**:Agent 的"自主优化"只用单一弱代理 PAS 选结果,会被钻空子(151507:PAS 最低=ARI 最差 0.40)。
**研究**:4 切片(151507/510/669/676)× 8 seed × 真 GraphST,采集信号面板 + 真 ARI(`scripts/tier2_objective_study.py` → `objective_study.json`),系统测各盲选准则(`tier2_objective_analyze.py` / `tier2_objective_biology.py`)。

## 核心发现

### 1. 通用 GT-free 信号都不可靠(方向跨切片翻转)
| 信号 vs ARI(Spearman) | 151507 | 151510 | 151669 | 151676 |
|---|---|---|---|---|
| pas | +0.25 | −0.33 | −0.55 | **+0.55** |
| emb_sil | −0.60 | +0.12 | +0.79 | −0.55 |
| marker(通用) | +0.26 | −0.52 | −0.02 | +0.24 |

→ **没有一个通用信号方向一致** → 任何基于它们的盲准则都不可靠。各盲准则选择 ARI 均值都在 0.49–0.545,**没有能稳定超过当前 pas_min(0.541, beat 2/4)的**。**连 oracle(完美选种子)也只 beat 3/4**(151507 上 8 个 seed 最好才 0.49 < SOTA 0.508,池子里就没赢家)。

### 2. ⭐ 生物学弱监督是唯一方向一致的信号(用已知 marker,非答案)
用文献已知的 DLPFC 皮层分层 marker(MOBP/PCP4/RORB/CUX2/TLE4…)做伪标签,按聚类与伪标签的一致性选:
| | 151507 | 151510 | 151669 | 151676 | rho |
|---|---|---|---|---|---|
| biology-select | **0.492**(=池内最优,救回陷阱) | 0.483 | 0.518 | **0.598(>SOTA)** | 全 + |
| pas-select(当前) | 0.401(陷阱) | 0.508 | 0.683 | 0.573 | 翻转 |

→ **biology 是第一个 4 片全正相关的信号**;**修好了 151507 过平滑陷阱**(0.40→0.49)、**在 pas 失手的 151676 反超 SOTA**(0.598)。但**粗**(6 层 marker,K=7),在 pas 擅长的 151669 反而差(0.518 vs 0.683)。均值 0.523 略低于 pas 0.541。

### 3. biology+sharp 混合不行:**只要把 pas 混进去,陷阱就回来**
所有含 pas 的混合在 151507 又回到 0.40(pas 可被钻空子,把选择拉向过平滑解)。纯 biology 反而最稳健。

## 结论(诚实)
1. **"更好的盲目标函数能稳定超越 SOTA"被严格证伪** —— 通用信号不追踪准确度;当前 pas 已是简单准则里近最优;连 oracle 都受池子限制(151507 无赢家)。**盲选有硬信息天花板,已量化。**
2. **biology 弱监督是真实、有原则的杠杆**(你说的"用相关信息优化"):唯一方向一致、消除灾难性陷阱、在某些片反超。但它**粗、不通杀**,且 marker 需按组织定制(LLM agent 可逐组织提供——契合"Agent 用知识优化"愿景)。
3. **方法学警告**:只有 4 片,在其上搜准则有过拟合风险;任何准则必须**有先验原则**(biology 有),且需更多片/跨平台验证才算数。

## 下一步选项
- **A 落地 biology 弱监督**(原则性、用外部知识、提升稳健性)→ 跨更多片/平台验证是否净提升,再进产品。
- **B 诚实重构主张**:核心创新 = "盲匹配 SOTA × 多功能 + 泄露受控 + 校准诚实 + **量化盲选天花板** + biology 弱监督杠杆"。"通杀超越"被证据否定。
- 脚本/数据:`scripts/tier2_objective_{study,analyze,biology}.py`、`docs/tier2/objective_study.json`。
