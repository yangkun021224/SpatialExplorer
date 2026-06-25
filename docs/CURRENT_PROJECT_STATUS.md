# SpatialExplorer — Current Project Status

Updated: **2026-06-25** (run-4 8-dataset validation + VLM predictive-visualization overhaul complete; **freeze-ready**).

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

## Next (frozen point → official run)

**FREEZE → run the full 19 datasets** (12 DLPFC slices + 7) on the frozen code = official benchmark.
Driver: `scripts/run19_driver.py`. Runtime: `/home/indulge/envs/spatial-explorer/bin/python3`,
`PYTHONPATH=src`. See `docs/tier2/HANDOFF.md`. (Then: calibration breadth → unlabeled deployment →
manuscript.)
