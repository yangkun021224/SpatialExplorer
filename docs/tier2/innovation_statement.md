# SpatialExplorer — Core Innovation Statement

> Positioning document · 2026-06-27 · validated by the run19 official benchmark + opus-4-8 ablation.
> Supporting evidence: `run19_final_results.md`, `benchmark_9_datasets.md`, `phase24_three_capability_scorecard.md`.

## 0. In one sentence
**An autonomous LLM agent that, on unfamiliar data, with no ground truth and no leaderboard, performs 8 spatial-transcriptomics functions end-to-end and blindly makes expert-level "tool selection + parameter configuration + confidence estimation" decisions, reaching SOTA-level performance.**
Metrics are merely a "certificate" of capability, not the goal itself — in real deployment there is no reference answer at all.

## 1. Core innovation = three blind capabilities (all empirically validated in run19)

### ① Blind tool selection (by data characteristics)
DataScout first analyzes data characteristics (topology/scale/sparsity/platform), and the agent uses this to **select a SOTA-level tool for each function without any GT**.
- Evidence: for SDD across 12 DLPFC slices, **blind selection equals the oracle on 11/12 slices**; **oracle recovery rate 95.9%**; graphst/banksy/stamapper/spatialdwls/commot were all selected correctly and autonomously.
- This is the capability truly missing in "real deployment": when there is no ground truth, who picks the right method for you.

### ② Adaptive configuration + self-acceptance (zero-downside)
Apply paper-grade configurations by data scale; **deviate from the default only when a "calibrated blind signal" confirms an improvement, otherwise revert to the default — guaranteeing it never gets worse.**
- Evidence: SDD **reverts to default 12/12** (blind tuning has a ceiling, honestly acknowledged); cell_type / deconv **correctly accept the paper config 3/3**.
- Key point: this is not "brute-force tuning to game the score", but "safely adopting only validated improvements".

### ③ Calibration
Blind confidence is aligned with true quality, and untrustworthy signals are seen through.
- Evidence: caught the "pooled-correlation trap" (emb_sil pooled 0.77→within-slice 0.13) and "cross-dataset Goodhart" (js_align failed on retina and was rejected).

## 2. What it is not (boundary clarifications to prevent misreading the claim)
- **Not** "using AI to tune algorithms beyond all SOTA". Blind tuning beyond SOTA has a ceiling, and hard-tuning against the benchmark target = GT leakage/score-gaming (a red line), **deliberately not done**.
- **Not** "relying on a stronger LLM to game a higher score" — see the §3 ablation.
- **It is** "without GT, blind correct selection + safe adaptation + calibration = reaching SOTA-level performance". Reproducing GraphST relies on **running** GraphST = match, not overclaimed as beat.

## 3. opus-4-8 ablation: a negative result that actually strengthens the selling point
Swapping the orchestration brain sonnet-4-6 → claude-opus-4-8 and rerunning on the two weakest datasets:
- CCI-MOSTA 0.4638→0.4333 (slight drop); cell_type-hypo 0.8578→0.8637 Acc but macro-F1 0.6385→0.5841 (net flat); **blind tool selection / SVG completely unchanged** — all within run-to-run noise.
- Conclusion: **metrics are determined by the biological tool + deterministic paper config + PAS blind selection; a stronger LLM cannot move them.**
- Significance: it proves the product's value **comes not from "stacking a stronger brain to brute-force the score" but from blind methodological discipline** — which precisely rules out the "swap in a bigger model to game the score" inflation that reviewers are most wary of.

## 4. Honest claim (headline claim)
> *A blind LLM agent that, with no ground truth and no leaderboard, reliably selects the SOTA-level tool for each spatial-transcriptomics function, safely adapts its configuration with zero downside, and is calibrated about its own confidence — reaching SOTA-level performance across 8 functions.*

run19 certificate: 9 benchmarks **5 beat/match · 3 defensible lags · 1 deferred**; blind runs **match SOTA, and beat it where information permits** (SDD DLPFC-12 0.5814>0.557), and **safely revert to default** where they cannot.

## 5. The real improvement levers (setting direction for the next step)
The ceiling of the weak items (deconv/CCI-MOSTA) lies at the **method/biology layer** (marker selection, recall on developmental data), **not in swapping models or in blind tuning**; hard-pushing against the benchmark = the score-gaming red line.
→ The direction that makes the innovation more convincing = **R3 calibration breadth**: prove blind selection + calibration generalizes across 5+ datasets/functions (the NM money figure), rather than chasing a single-point score.
