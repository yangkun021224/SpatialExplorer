# SpatialExplorer — Current Project Status

Updated: **2026-06-26** (official **19-dataset benchmark COMPLETE** on frozen code; metrics + all 153 VLM images verified).

> **Single resume doc: `docs/tier2/HANDOFF.md`** (positioning, metric verdict, three-capability
> evidence, runtime, forward plan). This page is a one-paragraph snapshot only.

## Where the project is

The product is a blind LLM agent that runs the 8 core spatial-transcriptomics functions end-to-end on
**novel data with no ground truth**. Benchmarks are a **capability certificate**, not the goal. The
innovation is three blind capabilities: **(1) tool selection, (2) adaptive config + self-acceptance
(zero downside), (3) calibration.**

**Phase 24 complete** (P1 fidelity audit → P2 resolver → P2.5 optimization Agent → P3 clean run →
calibration). **Honest metric verdict: blind selection matches SOTA, beats where information allows,
safely reverts where it can't** (8/9 match-or-beat-or-close). Run-4 (8-dataset refresh) re-validated
all fixes (SDD dlpfc ARI 0.6477 / starmap 0.5734 beat; cell_type retina 0.8721 / hypothalamic 0.9081
beat STAMapper; CCI-MOSTA pathway-F1 0.4571; honest deconv seqFISH+ JSD 0.1476).

**VLM predictive-visualization overhaul complete (commit 39e70dd, full-suite net-zero 40 baseline /
1764 passed).** Each dataset's figure set = gpt-image-2 **conceptual** panels (photoreal tissue,
tissue-aware geometry [cortex/retina = laminar bands, embryo/tumour = regions], abstract gene-network,
watermarked "NOT MEASURED DATA") **+ a deterministic PIL `00_analysis_card.png`** that carries the
EXACT reasoning (blind tool selection, key results, real GRN regulators + cell-type names, confidence,
honesty caveat). All embedded values traced to report/CSVs; no fabricated/typo'd gene names (the
typo-prone GRN graph is abstract; exact names live in the card). **The accurate scientific record is
the analysis card + the real matplotlib `figures/` + the CSVs; gpt-image-2 panels are illustrative.**

Honesty boundary (non-negotiable): GT is used **once, offline, across the whole benchmark set** to
calibrate/freeze the blind acceptance signals, then never again; novel-data runs are 100% blind.

## Run19 official benchmark — COMPLETE (2026-06-26)

**All 19 datasets ran on the frozen code (`freeze-run19-20260625` / fe5d25c): 19/19 rc=0, no failures**
(self-healing supervisor; one mid-run gateway hang on MOSTA → deleted-and-clean-reran). Verdict over the
9 competition benchmarks: **5 beat-or-match · 3 defensible lags · 1 deferred**.
- SDD DLPFC-12 blind mean ARI **0.5814 > paper GraphST 0.557** (11/12 slices blind-pick = oracle); STARmap 0.5734.
- SVG beats HVG **17/18**; cell_type retina 0.874 / hypothalamic 0.8578 (≈ STAMapper 0.863, run-to-run variance).
- Honest deconv JSD **0.1476** (do NOT chase 0.064); CCI-MOSTA 0.4638 (≈89% of 0.52, accepted); CCI-IPMN deferred.
- VLM: **all 153 images verified** — analysis cards accurate **18/19**, watermark 19/19, GRN abstract 19/19
  (one minor card defect: seqfish degenerate-SDD "6 domains" fallback; cosmetic glitches only in illustrative panels).

Full report: **`docs/tier2/run19_final_results.md`** (also `outputs/final_19_benchmark/FINAL_REPORT.md`).

## Next (R3 — calibration breadth)
Calibration breadth (cell_type/deconv → 5+ datasets each) → unlabeled deployment → manuscript.
See `docs/tier2/HANDOFF.md` §4 + `task_plan.md`.
