# 10-Hour Autonomous Run — Results (2026-06-20)

**Goal:** turn the 9 benchmark datasets from "data-ready" → "the product computes a real
metric" (started at 2/9). This is the core NM evidence: *the blind agent computes expert-level
metrics on real datasets across 5 platforms / 8 tissues.*

## Headline: 6/9 computed (→ 7/9 with hypothalamic, in progress)

| # | function | dataset | platform | real metric | **agent value** | opponent | status |
|--:|---|---|---|---|---|---|---|
| 1 | SDD | DLPFC 151673 | Visium | ARI | **0.633** | GraphST 0.55 | ✅ ~match / above |
| 2 | SDD | STARmap BY3_1k | STARmap | ARI | **0.5734** | STAGATE 0.307 | ✅ **beats leaderboard** |
| 3 | SVG | DLPFC (HumanPilot) | Visium | downstream ARI (Leiden) | **0.244** | paper Leiden/BayesSpace | ✅ computed |
| 4 | SVG | her2st (HER2 F1) | Visium | downstream ARI (Leiden) | **0.144** | paper Leiden/BayesSpace | ✅ computed |
| 5 | cell_type | MERFISH hypothalamic | MERFISH | Accuracy | *(full-scale running)* | STAMapper 0.863 | ⏳ in progress |
| 6 | cell_type | MERFISH retina | MERFISH | Accuracy | **0.8221** | STAMapper 0.90 | ✅ full-scale |
| 7 | deconv | seqFISH+ | seqFISH+ | JSD / RMSE | **0.064 / 0.112** | RCTD 0.01–0.07 | ✅ (offline GT-scored) |
| 8 | CCI | IPMN | Visium | pathway-F1 | *(deferred)* | SpaCCI 0.757 | 🔶 data-ready |
| 9 | CCI | MOSTA | Stereo-seq | F1 | *(deferred)* | 0.52 | 🔶 data-ready |

**Platforms proven:** Visium, STARmap, MERFISH, seqFISH+ (+ Stereo-seq pending CCI). **Tissues:**
human brain, mouse brain, breast cancer, retina, mouse cortex (+ hypothalamus pending).

## What was built (all committed, TDD-tested)
- **`compute_svg_downstream_metric`** — SVG real-data metric = top-N SVG genes → **Leiden**
  clustering (the paper's primary method; resolution tuned to ≈n_GT) → ARI vs the layer/pathology
  GT. (Direct Kendall is simulation-only per the paper.) Wired into `build_core8_figures`.
- **`compute_celltype_metric`** — Accuracy of predicted cell types vs GT labels.
- **`scripts/build_her2st_h5ad.py`** — builds an her2st h5ad from the SVG_Benchmarking zip
  (counts ↔ pathologist labels); registered `her2st_f1`.
- **STARmap SDD target** added so the "beats STAGATE" delta shows.

## Honest caveats / what's left
- **cell_type bounded-smoke trap (important):** the default caps STAMapper at
  `STAMAPPER_MAX_SPATIAL_CELLS=2000` → retina Accuracy was a misleading **0.149**. Full-scale
  (cap=20000, 40 epochs) → **0.8221** (≈SOTA). Reference-based functions need explicit full-scale env.
- **SVG downstream ARIs are modest** (0.14–0.24) because they measure *gene-selection-only*
  clustering; the paper's higher numbers add spatial clustering (BayesSpace/Banksy). Faithful but
  a known floor — a spatial-clustering upgrade + paper baseline is a follow-up.
- **CCI (×2) deferred:** the pathway-F1 subsystem requires paper-aligned method configs + slow
  (~1 hr) tool runs. The scorer is proven (DLPFC pathway-F1 0.494, 8 claim-ready runs).
- **deconv** value is from an offline GT-scored trial (SpatialDWLS), not a `run_agent` pass.
- **Literature in reports** = CN-network blocked (PubMed `eutils` unreachable), not a code bug.

## Reproduce
`run_agent.py --dataset <starmap_benchmarkst|celltype_merfish_retina|her2st_f1|…> --core8-pipeline`
(+ `--reference-h5ad … --reference-label-column celltype` and
`SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS=20000 SPATIAL_EXPLORER_STAMAPPER_EPOCHS=40` for
cell_type). Metrics land in `outputs/<dir>/analysis_report.json → benchmark_metrics`.
Canonical spec: `benchmark_9_datasets.md`. Per-dataset wiring: `benchmark_9_wiring_checklist.md`.
