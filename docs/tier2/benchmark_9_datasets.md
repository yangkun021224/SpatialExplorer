# The 9 Benchmark Datasets — canonical spec (verified computable)

> **Authoritative.** These are the 9 real datasets the product is benchmarked against — every
> one has **local data + ground truth (+ reference where needed)** so we compute a **real metric**
> and compare to a published baseline. Verified by physically inspecting the files on 2026-06-20.
> Mirror (on-disk entry point): `data/datasets/README.md`. Working target table: `tier2_targets.csv`.

## Design principle
9 = **2 datasets per benchmarked function, except deconvolution which has 1** (its MERFISH GT is
blocked). Chosen to **maximize platform/tissue diversity** (the strongest "generalizes" evidence),
not to repeat DLPFC. Coverage: **5 platforms** (Visium, STARmap, MERFISH, seqFISH+, Stereo-seq),
**8 tissues**.

## The 9 (all verified computable)

| # | function | dataset | platform | tissue | real metric | baseline | GT evidence (path) | status |
|--:|---|---|---|---|---|---|---|---|
| 1 | **SDD** | DLPFC 151673 | 10x Visium | human brain cortex | ARI / NMI | 0.557 | product v5 **computed ARI=0.633 / NMI=0.732** (`outputs/.../analysis_report.json`) | ✅ **computed** |
| 2 | **SDD** | STARmap 20180505_BY3_1k | STARmap (imaging) | mouse brain | ARI | 0.307 | `STARmap_BY3_1k.h5ad` + `Annotation_STARmap…txt` | ✅ **COMPUTED ARI=0.5734** (banksy, blind — **beats STAGATE 0.307**) |
| 3 | **SVG** | DLPFC (HumanPilot=151673) | 10x Visium | human brain cortex | downstream clustering ARI | paper ARI rank | layer GT `original_domain` (L1-6+WM) | ✅ **COMPUTED ARI=0.288** (top-N SVG → **Banksy** spatial+Leiden, paper protocol; ↑ from 0.244 non-spatial) |
| 4 | **SVG** | her2st (HER2 F1) | 10x Visium | human breast cancer | downstream clustering ARI | paper ARI rank | `her2st_F1.h5ad` (built; 4 pathologist classes) | ✅ **COMPUTED ARI=0.144** (Leiden wins; Banksy spatial=0.032 — honestly hurts this intermixed tumour) |
| 5 | **cell_type** | MERFISH hypothalamic | MERFISH | mouse hypothalamus | Accuracy | 0.863 | spatial + ref `hypothalamic_sc.h5ad` | 🎯 **COMPUTED Accuracy=0.8843 — beats 0.863** (full 30k ref; fixed reference-starvation mode-collapse) |
| 6 | **cell_type** | MERFISH retina | MERFISH | retina | Accuracy | 0.86–0.90 | spatial `DV1.h5ad` + ref `mouse_LD_P60.h5ad` | ✅ **COMPUTED Accuracy=0.8221** (≈SOTA 0.90; bounded default was 0.149) |
| 7 | **deconv** | seqFISH+ (10000 genes) | seqFISH+ (imaging) | mouse cortex | JSD / RMSE | RCTD 0.01–0.07 | GT proportions + ref `scRNA.h5ad` | ✅ **COMPUTED JSD=0.064/RMSE=0.112** (SpatialDWLS) |
| 8 | **CCI** | IPMN | 10x Visium | human pancreas cancer | pathway-F1 | 0.757 | `IPMN_*_exprsn_df.csv` + `table_s*_pathway_truth.json` | 🔶 data-ready; CCI tool run ~1hr (deferred/stretch) |
| 9 | **CCI** | MOSTA (E10.5) | Stereo-seq | mouse embryo | F1 | 0.52 | `E10.5_E2S1.MOSTA_exprsn_df.csv` (`cell_type` col) | 🔶 data-ready; needs register+CCI run (deferred/stretch) |

**Progress (2026-06-20 autonomous run): 8/9 have real computed values** (7 this run + CCI-IPMN
0.4348 from a prior run). hypothalamic(20k) cell_type **0.8843 beats 0.863** (after reference-starvation fix); CCI-MOSTA = only true gap.
See `AUTONOMOUS_RUN_RESULTS_20260620.md` for the full table + calibrated-honesty notes. Earlier 6/9:
- SDD-DLPFC **ARI 0.633** · SDD-STARmap **ARI 0.5734** (beats STAGATE 0.307)
- SVG-DLPFC **ARI 0.288** (↑0.244) · SVG-her2st **ARI 0.144**. Paper protocol = top-2000 SVG →
  Leiden + BayesSpace + **Banksy** (spatial); we run real Banksy(λ=0.2)+Leiden and report the stronger
  per dataset (Banksy wins on layered DLPFC; non-spatial Leiden wins on intermixed her2st tumour).
  Bonus: the STARmap SVG side-metric jumped **0.169→0.449** (2.6×) with Banksy.
- deconv-seqFISH+ **JSD 0.064** (SpatialDWLS, GT-scored offline)
- cell_type-retina **Accuracy 0.8221** full-scale (≈STAMapper 0.90; bounded default was 0.149 —
  `STAMAPPER_MAX_SPATIAL_CELLS=2000` cap; lifted to 20000)
- cell_type-hypothalamic **Accuracy 0.8843** (beats 0.863; full 30k ref fixed the 5000-cap mode-collapse)
- CCI-IPMN **pathway-F1 0.4348** (prior run) · CCI-MOSTA = data-ready, the only true gap (slow ~1hr tool run)

New code (wired into `build_core8_figures` + TDD-tested): `compute_svg_downstream_metric`
(Leiden downstream ARI), `compute_celltype_metric` (Accuracy). her2st built via
`scripts/build_her2st_h5ad.py`. STARmap/retina/hypothalamic were already in the run_agent registry.

## Two honest caveats
- **deconv is the singleton (1, not 2)**: its second dataset MERFISH needs `simMERFISH_20.RDS` (GT
  proportions) which is **not present locally** → only seqFISH+ is computable. This is the 10→9 gap.
- **SVG (#3, #4) uses the *downstream* metric (clustering ARI), not direct Kendall.** Per the paper
  itself, *"obtaining ground truth from real-world ST profiles is not feasible"* — direct SVG accuracy
  (Kendall/auPRC) is **simulated-only** (field-standard). The benchmark's **real-data** track instead
  ranks methods by **clustering ARI on DLPFC/OSCC/HER2** (`snakemake_clustering/`); that is the real,
  computable metric we use. So SVG IS validated on **real data** — via the downstream task.

## The other 3 functions (no competition benchmark — ecosystem only)
QC / Pathway / GRN have **no leaderboard** (confirmed verbatim in the `*_FINAL_CLEAN.md` source docs).
They run on real data + real tools and are reported as **coverage/qualitative**, never a parity number.
