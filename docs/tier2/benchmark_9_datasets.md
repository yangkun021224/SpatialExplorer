# The 9 Benchmark Datasets — source-cited target verification (baseline 2026-06-21)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> **Authoritative target/source methodology.** Supersedes all earlier "7 supers / beats SOTA / 6-9 win"
> claims. A rigorous 2026-06-21 cross-check against the ORIGINAL papers + `data/datasets/targets/` found
> the old "supers" were inflated by wrong comparison rows (avg-vs-same-sample, single-slice-vs-12-slice-
> mean, wrong figure) + protocol divergence + same-tool category confusion. The `targets/` directory
> holds the correct apples-to-apples values.
>
> **Current standing = the authoritative run19: 5 beat-or-match · 3 lag · 1 deferred** (`run19_final_results.md`).
> The earlier "8/9 match-or-beat" framing was inflated — it counted deconv (really a 0.1476 LOSS; 0.064 was an
> offline target) and IPMN (deferred; old "0.80" was a stale keyword proxy) as matches. The table below is the
> **2026-06-21 baseline** verification with those two rows corrected to run19 (per-target citations retained).

## Verdict (2026-06-21 baseline; current standing in HANDOFF §2): 1 nominal beat + 3 matches + 5 not-super/lag

| # | function | dataset | metric | agent | correct SAME-protocol target (source) | verdict |
|--:|---|---|---|---|---|---|
| 1 | **SDD** | DLPFC (12 slices) | ARI | 12-slice mean ~0.50–0.55 | GraphST 12-slice **0.557** (BenchmarkST+NAR2025+targets) | 🟡 match / slight-lag |
| 2 | **SDD** | STARmap BY3_1k (=mVC) | ARI | banksy **0.573** | ADEPT **0.594** / Seurat 0.55 (targets `mVC`; **NOT** STARmap-mean 0.307) | 🟡 match |
| 3 | **SVG** | DLPFC 151673 | downstream ARI | SPARK-X (~0.41 std / 0.49 tuned) | **HVG 0.4163 = rank 2/15**; SPARK-X 0.406 (GB2025 Table S4) | 🔴 not super (HVG beats SVG here) |
| 4 | **SVG** | her2st F1 | downstream ARI | 0.130 | HVG 0.122 (GB2025 Table S4) | 🟠 marginal / not robust |
| 5 | **cell_type** | MERFISH hypothalamic | Accuracy | **0.8843** | STAMapper **0.863** (STAMapper GB2025 + targets) | ✅ **BEAT** (same tool, full-ref gain; nominal) |
| 6 | **cell_type** | MERFISH retina (DV1) | Accuracy | 0.82–0.87 | STAMapper median **0.90** (Fig3a boxplot + targets DV1) | 🔴 lag (single slice < 0.90 median) |
| 7 | **deconv** | seqFISH+ 10k | JSD ↓ | **0.1476** (run19 blind) | Fig 2 SpatialDWLS **0.064** (NatComms 2023) | 🔴 lose (the **0.064** was an OFFLINE target, deliberately not chased — NOT the blind result; run19_final_results.md) |
| 8 | **CCI** | IPMN HG1 | pathway-F1 | **deferred** (real SpaCCI 0.50) | HG1 SpaCCI/COMMOT **0.82** (GB2026 Fig3B) | ⚪ deferred — old **0.80** was a stale keyword PROXY (`not_benchmark_method_output`); positives-only, not equivalent (`cci_integrity_rescore.md`) |
| 9 | **CCI** | MOSTA E10.5 | F1 | ~0.40 (only 0.21 committed) | SpaCCI/COMMOT **0.52** (GB2026 + targets) | 🔴 lag |

## What this means — the real, defensible, review-proof claim

**The innovation is BLIND TOOL SELECTION, not beating SOTA.** On almost every function the agent
blind-selects the SOTA tool itself (graphst / banksy / stamapper / spatialdwls / commot) and reproduces
its SOTA-level performance. Reproducing GraphST by *running* GraphST is a MATCH, not a beat.

> **Headline claim:** *A blind LLM agent that, with NO ground truth, reliably selects the SOTA-level
> tool for each spatial-transcriptomics function and reproduces SOTA performance* — per run19:
> **5 beat-or-match · 3 lag · 1 deferred** (1 nominal beat cell_type-hypo + matches SDD-DLPFC / SDD-STARmap;
> deconv is a LOSS at the blind 0.1476, IPMN deferred — NOT counted as matches).

**Why the old "7 supers" collapsed (all retracted):**
- wrong baseline rows: `tool_registry` GraphST DLPFC 0.66 (real 0.557); STARmap-mean 0.307 (real mVC 0.594); CCI 3-grade avg 0.757 (same-sample HG1 0.82); deconv Fig 3A 0.02 (real Fig 2 0.064)
- protocol divergence: SVG tuned-Leiden + best-of-two + non-2000 genes (published HVG already beats SPARK-X)
- single-slice vs 12-slice-mean (DLPFC); single-slice vs 50-dataset boxplot median (retina)
- same-tool category confusion: "beats STAMapper" while *running* STAMapper

## The other 3 functions (no leaderboard): QC / pathway_enrichment / GRN
Run on real data with real tools, reported as coverage/qualitative — never a parity number.

> Source of truth for targets: `data/datasets/targets/*/`. Per-metric verification with file/line
> citations: git history (`findings.md`, removed in the 2026-06-22 wind-down). One target-file bug to fix: deconv points at Fig 3A (single
> cell-type panel) instead of Fig 2 (dataset-level JSD).
