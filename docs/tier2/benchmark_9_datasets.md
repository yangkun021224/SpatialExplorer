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
| 2 | **SDD** | STARmap 20180505_BY3_1k | STARmap (imaging) | mouse brain | ARI | 0.307 | `SDD/BenchmarkST/.../ADEPT/dataset/STARmap/Annotation_STARmap_20180505_BY3_1k.txt` + `STARmap_BY3_1k.h5ad` | ✅ data+GT |
| 3 | **SVG** | DLPFC (HumanPilot) | 10x Visium | human brain cortex | downstream clustering ARI | paper ARI rank | `SVG/.../HumanPilot-master.zip → 10X/barcode_level_layer_map.tsv` + `Layer_Guesses/...151673.csv` | ✅ data+GT |
| 4 | **SVG** | her2st (HER2) | 10x Visium | human breast cancer | downstream clustering ARI | paper ARI rank | `SVG/.../her2st-master.zip → data/ST-pat/lbl/A1_labeled_coordinates.tsv` (A1–H1 pathologist) | ✅ data+GT |
| 5 | **cell_type** | MERFISH hypothalamic | MERFISH | mouse hypothalamus | Accuracy | 0.863 | spatial `.../MERFISH_hypothalamic/spatial/*.h5ad` + ref `.../scRNA/hypothalamic_sc.h5ad` | ✅ data+GT+ref |
| 6 | **cell_type** | MERFISH retina | MERFISH | retina | Accuracy | 0.86–0.90 | spatial `.../MERFISH_retina/spatial/DV1.h5ad` + ref `.../scRNA/mouse_LD_P60.h5ad` | ✅ data+GT+ref |
| 7 | **deconv** | seqFISH+ (10000 genes) | seqFISH+ (imaging) | mouse cortex | JSD / RMSE | RCTD 0.01–0.07 | **computed** SpatialDWLS JSD=0.064/RMSE=0.112 (`data/derived/.../seqfish10000_spatialdwls_gt_metrics.v1.csv`) + ref `.../data4DestVI/scRNA.h5ad` | ✅ **computed** |
| 8 | **CCI** | IPMN | 10x Visium | human pancreas cancer | pathway-F1 | 0.757 | `Cell_Communication/data/IPMN_*_exprsn_df.csv` (cell-type cols) + `data/derived/.../table_s*_pathway_truth.v1.json` | ✅ data+GT |
| 9 | **CCI** | MOSTA (E10.5) | Stereo-seq | mouse embryo | F1 | 0.52 | `Cell_Communication/data/E10.5_E2S1.MOSTA_exprsn_df.csv` (explicit `cell_type` col) + target row `MOSTA_Fig4C` | ✅ data+GT |

**2 already computed** (SDD-DLPFC, deconv-seqFISH+) = pipeline + comparison proven. **7 data-ready,
need product wiring** — see `benchmark_9_wiring_checklist.md`.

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
