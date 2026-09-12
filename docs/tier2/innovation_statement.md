# SpatialExplorer — Core Innovation Statement

> Positioning document. **CORRECTED 2026-07-08** after a code-level audit of the LIVE selection mechanism
> (`agents/analyst_agent.py:2606` `_fallback_verified_direct_tools`; `agents/orchestrator.py:2384` `_select_best_domain_col`).
> This **supersedes the pre-2026-07-08 "blind PAS-argmin tool selection" framing**, which overclaimed PAS's role and is
> refuted by the iSTBench ablation (pure PAS-argmin 0.4288 < fixed-default Banksy 0.5718, Wilcoxon p=0.0036).
> Supporting evidence: `run19_final_results.md`, `benchmark_9_datasets.md`.

## 0. In one sentence
**An autonomous LLM multi-agent system that, on unfamiliar spatial-transcriptomics data with no ground truth, runs 8
analysis functions end-to-end — autonomously determining the platform, running platform-appropriate methods via verified
code templates, selecting a coherent result with a ground-truth-free signal (PAS), and reporting calibrated confidence —
reaching SOTA-level performance on the benchmark.**
Metrics are a *certificate* of capability, not the goal — in real deployment there is no reference answer at all.

## 1. Core contribution = an autonomous, GT-free analysis SYSTEM (three defensible capabilities)

### ① Autonomous end-to-end operation (the system/automation contribution)
Given a dataset, the agent autonomously: determines the platform → runs platform-appropriate tools via verified templates
→ GT-free selects the most spatially-coherent result → reports calibrated confidence — with no human and no GT in the loop.
- **Mechanism (code-verified, two stages):**
  1. The executed tool pool is set by a **platform→tool mapping** (`_fallback_verified_direct_tools`, `analyst_agent.py:2606`:
     `visium→[graphst,stagate]`, `merfish→[banksy,novae]`, `starmap→[banksy,graphst]`), capped at 2 tools.
  2. The reported result is the **min-PAS column within that ≤2-tool pool** (`_select_best_domain_col`, `orchestrator.py:2384`),
     with a platform-ordered tie-break on PAS near-ties (Δ≤0.02).
- **Result (real):** SDD DLPFC-12 blind mean ARI **0.5814** (> GraphST 0.557), equal to the per-slice oracle on **11/12**;
  MERFISH → banksy **11/11**. These are honest outcomes of the mechanism above — *not* a data-driven "smart selector".

### ② Ground-truth-free quality signal (PAS)
PAS (MENDER *Percentage of Abnormal Spots*, k=10; `ground_truth.py:69`) = a label-free spatial-coherence measure
(fraction of spots whose domain differs from a majority of their spatial neighbours). Used for **within-pool result
selection** and **confidence calibration**. It is a principled GT-free signal — the label-free proxy for "is this
partition spatially coherent".

### ③ Calibrated abstention
A PAS→confidence cap (τ=0.0226, **cap-only high→medium**, `core8_report.py:186`; AUROC(PAS→low-ARI) ≈ 0.68) demotes an
over-confident SDD output when the blind coherence signal is in the low-reliability range. It never inflates confidence and
never changes which tool is chosen — it only makes the reported confidence honest.

## 2. What it IS — and is NOT (honesty boundaries — MANDATORY, never state §1 without these)
- The **platform label is DECLARED dataset metadata** (`run_agent.py` DATASETS), not blindly inferred at run time
  (`data_profiler` *can* infer it, but run19 uses the declared label). **"Blind" = ground-truth-free, NOT platform-blind.**
- The **platform→tool mapping is a HAND-CURATED fixed list** (domain expertise encoded), **NOT a learned/emergent selector.**
- **PAS's marginal selective value is SMALL:** on DLPFC it mostly reproduces the platform default (graphst); it overrides
  the default in only 1/12 slices. PAS is a *safe refinement + calibration signal*, not the primary selector.
- ❌ **NOT** "PAS-argmin blindly selects the best method" — pure PAS-argmin over all tools is *worse* than a fixed default
  (iSTBench ablation 0.4288 vs 0.5718, p=0.0036). The platform-constrained pool is what makes it work.
- ❌ **NOT** "beats specialists" — reproducing GraphST by *running* GraphST = **match**; honest lags (CCI-MOSTA, deconv) are shown, not hidden.
- ❌ **NOT** an emergent/AI-tuned selector, and **NOT** "a bigger LLM games the score" (see §3).
- `optimization_agent.py` is **OFFLINE-only** (never imported by the live run path); `_PILOT_PLATFORM_PRIOR` is **scout/shadow only** and does NOT drive the live pick.

## 3. opus-4-8 ablation: a negative result that strengthens the claim (unchanged)
Swapping the orchestration brain sonnet-4-6 → opus-4-8 and rerunning the two weakest datasets: CCI-MOSTA 0.4638→0.4333,
cell_type-hypo Acc 0.8578→0.8637 / macro-F1 0.6385→0.5841 (net flat); **SDD selection / SVG completely unchanged** — all
within run-to-run noise. **Conclusion:** results are determined by the biological tool + deterministic paper config + the
platform-pool+PAS pipeline; a stronger LLM cannot move them. This rules out the "swap in a bigger model to game the score"
inflation reviewers are most wary of — the value is **methodological discipline, not a bigger brain**.

## 4. Honest headline claim
> *An autonomous LLM multi-agent system that runs 8 spatial-transcriptomics functions end-to-end with no ground truth —
> determining the platform, running platform-appropriate methods, GT-free selecting coherent results, and reporting
> calibrated confidence — reaching SOTA-level performance, matching specialists and honestly reverting/abstaining where
> information does not permit more.*

run19 certificate: 9 benchmarks **5 beat-or-match · 3 defensible lags · 1 deferred**; blind runs **match SOTA and beat it
where information permits** (SDD DLPFC-12 0.5814>0.557), and **abstain/revert honestly** where they cannot.

## 5. Red lines (unchanged)
Only real data; never fabricate/示意 numbers. PAS is for SDD only. Honest lags (deconv, CCI) shown, not hidden. GT used
only at benchmark for scoring (OPT-0), never fed into the blind decision. Hard-tuning against the benchmark target =
score-gaming = forbidden.
