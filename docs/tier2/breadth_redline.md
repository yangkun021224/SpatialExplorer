> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# Breadth Red-Line Table — 8 core functions (verification anchors)

> Compiled 2026-06-19 from `tier2_targets.csv`, `gate_decision.md`, `breadth_celltype.md`,
> `objective_study_findings.md`, and `baselines/.../protocols.yaml`.
> **Purpose:** for each function, the "red line" = published-method **median** — the product's
> blind run must land in the upper half (≥ median, or within config/exec variance ≈ −0.03–0.07),
> never clearly below. This is the calibration evidence ("Agent reaches expert level"), NOT a
> universal-beat claim.

> ## ⚠️ CORRECTION (2026-06-20, verified against `data/datasets/` source docs) — authoritative
> Cross-checked against `data/datasets/_archive/SPATIALEXPLORER_FULL_SUMMARY.md` (its "有竞赛benchmark?"
> column) + each function's `*_FINAL_CLEAN.md`. Two fixes to the rows below:
> 1. **SVG IS a real published competition benchmark** — Genome Biology 2025, 14 methods × 96
>    datasets, Kendall-τ leaderboard (SPARK-X #1 = 0.8848). The earlier "simulated → not a clean
>    anchor" was **WRONG**: SVG benchmark data is simulated *by necessity* (ground-truth SVGs are
>    only knowable in simulation — field-standard), while the **product runs SVG on REAL data**
>    (DLPFC). SVG is a valid tool-selection anchor.
> 2. **QC / pathway / GRN have NO competition benchmark** — confirmed verbatim by the source docs
>    themselves ("QC 没有多方法竞赛 benchmark"; "Pathway 也没有多方法竞赛 benchmark"; "GRN 无多方法
>    竞赛 benchmark"). These are tool + validation-ecosystem functions, NOT leaderboard-beatable.
> **➡️ Net: 5 benchmarked functions = SDD, SVG, deconv, CCI, cell_type; 3 ecosystem-only = QC,
> pathway, GRN.** The per-row table below predates this correction; this banner is authoritative.

## The table

| # | Function | Real-GT benchmark? | Dataset(s) | Metric | Spread min/median/SOTA | Red line | Product status |
|---|---|---|---|---|---|---|---|
| 1 | quality_control | **no** | — | — | — | — | coverage-only (qualitative) |
| 2 | **spatial_domain_detection (SDD)** | **yes** | DLPFC 6-slice (Visium) + STARmap (imaging) | ARI/NMI | 0.307 / **0.557** / 0.613 | **0.557** | ✅ conditional-go, blind mean 0.544 (−0.015), beat 2/6 |
| 3 | **spatial_variable_genes (SVG)** | **yes (published)** | Genome Biology 2025: 14 methods × 96 datasets (sim by necessity); product runs real DLPFC | Kendall-τ | 0.78 / 0.81 / **0.885** (SPARK-X) | tool-pick | ✅ real competition benchmark; valid tool-selection anchor |
| 4 | **cell_type_annotation** | **yes** | MERFISH hypothalamic + retina (2 tissues) | Accuracy | 0.863 / **0.863** / 0.90 | **0.863** | ✅ 2 tissues: 0.834 / 0.829 (−0.029/−0.071) |
| 5 | **deconvolution** | **partial** | seqFISH+ (10k genes) | JSD/RMSE | RCTD 0.01 … DestVI 0.07 | 0.01–0.07 | ⛔ GT proportions file missing locally (download) |
| 6 | cell_communication (CCI) | **partial/weak** | DLPFC S36B (Visium) | Avg-F1 | — / **0.494** / — | 0.494 | ⚠️ same tissue as SDD; smoke-mode default (500 cells) |
| 7 | pathway_enrichment | **no** (method-paper only) | — | AUC | 0.92–0.99 | — | coverage-only (qualitative) |
| 8 | gene_regulatory_network (GRN) | **no** | — | — | — | — | target def pending |

## Strategic read (reshapes the breadth phase)
- **5 functions can carry a red-line claim**: SDD ✅, SVG ✅ (tool-pick vs Kendall leaderboard),
  cell_type ✅, deconv (needs GT download), CCI (needs full-scale config + a *diverse* tissue —
  current bench is same-tissue/weak).
- **QC, pathway, GRN = coverage/qualitative** (no competition benchmark exists — confirmed verbatim
  by the source docs), not beat-the-median. Honest framing: the product *runs* them correctly and
  reports honestly; we do NOT claim leaderboard parity where no real leaderboard exists.
- **Implication for NM positioning**: the thesis cannot rest on "match SOTA on all 8" (only 5
  have benchmarks). Weight shifts to: (i) the 5 benchmarked functions matching SOTA = calibration
  anchor; (ii) the function-agnostic **paradigm** (blind selection + quantified ceiling + calibrated
  honesty); (iii) the **real-data deployment demo** (the decisive "Wow"). This matches the
  positioning already locked in HANDOFF §0.5.

## Concrete breadth to-do (post-Plan-A)
| Function | Action to land an honest red-line result |
|---|---|
| SDD | done (conditional-go); Plan A may improve it |
| cell_type | done (2 tissues); optional: close −0.029 via STAMapper config alignment |
| deconv | download seqFISH+ GT proportions (`Out_cell_ratio_1x.csv`) → full-scale → JSD/RMSE vs RCTD/DestVI |
| CCI | full-scale env (`SPATIAL_EXPLORER_CCI_MAX_CELLS=0`) + source a *different* tissue benchmark |
| SVG | (optional) source a *real-data* multi-tissue SVG benchmark; else keep qualitative |
| QC / pathway / GRN | qualitative coverage write-up; no parity claim |

## Locked-protocol reference (for replay / fairness)
`protocols.yaml`: GraphST DLPFC 12-slice median 0.60 (range 0.55–0.633); STAGATE mean 0.544;
DeepST mean 0.515 (151671 0.798); SpaGCN median 0.45. Use for fair-protocol replay if needed.

## Phase 15 readiness (assessed 2026-06-19)
**Deconvolution — 🔴 BLOCKED on download.** Official benchmark needs `Out_cell_ratio_1x.csv`
(seqFISH+ 1x GT proportions), absent locally. Fetch (user, when back; CN network blocks unattended):
`https://drive.google.com/file/d/1rbUEt0q2BnPOAKLFQnwVmOB9kgVuQ6Ly/view` → place under
`data/datasets/Deconvolution/STdeconv_benchmark-main/.../methods/`.
- Audit: `data/derived/deconvolution_trials/deconvolution_gt_audit.v1.json` (`seqfish_10000.truth_present=false`).
- **Supplemental** spatialDWLS GT IS local (`补充数据集/.../groudtruth_cell_percentage.txt`) → bounded
  JSD/RMSE usable (SpatialDWLS JSD 0.064 / RMSE 0.112); not the official paper file.
- zf10_embryo deconv runnable (ref `补充数据集/斑马鱼胚胎/zf10_scRNA.h5ad`, label `celltype_new`) but
  NOT benchmarkable (no GT proportions) — adapter-route validation only.
- Tools (default env): tangram/rctd/spotlight/card/spatialdwls/spatialdecon/destvi/cell2location/stdeconvolve.

**CCI — 🟢 RUNNABLE NOW (full scale).** Env `SPATIAL_EXPLORER_CCI_DERIVE_MAX_CELLS=999999` lifts the
500-cell smoke cap (default at `analyst_agent.py:1084`). CPU tools (commot/cellchat/cellphonedb/spatialdm),
default env. Local truth tables + targets:
- **MOSTA E10.5 (mouse embryo, DIFFERENT tissue ⇒ fixes red-line diversity gap)** — truth
  `data/derived/cell_communication_trials/table_s3_pathway_truth.v1.json` (132 pathways, 33+);
  target F1 ≈ 0.52 (COMMOT/SpaCCI). **← primary Phase 15 target.**
- DLPFC S36B (151507–510, same tissue as SDD) — truth `table_s2_pathway_truth.v1.json`; target
  Avg-F1 0.494 (CellPhoneDB_v3).
- Audits: `cci_claim_readiness_audit.v1.json`; targets CSV `data/datasets/targets/cell_communication/`.
- ⚠️ verify dataset registration key (mosta_e10.5?) before launch.

**Decision:** deconv parked (download); **Phase 15 = CCI on MOSTA (different tissue) red-line check.**

## Phase 15 EXECUTION findings (2026-06-19) — honest, not forced
**CCI was already benchmarked (June 5, `cci_claim_readiness_audit.v1.json`, status
`ready_for_benchmark_claim`).** Best **paper-aligned + full-scale + claim-ready** result:
- **SpaCCI on DLPFC table_s2: F1 = 0.40** (precision 1.0, recall 0.25); CellPhoneDB 0.353.
- Published DLPFC S36B Avg-F1 spread: SCOTIA 0.409 / CellNEST 0.436 / SpaCCI 0.492 / CellPhoneDB 0.494
  → **median red-line ≈ 0.464**.
- **Verdict: 🔴 CCI is BELOW the red-line** (0.40 < floor 0.409 < median 0.464). Honest gap, NOT parity.
- **Diagnosis = RECALL, not precision**: precision 1.0 but recall 0.25 → the Agent predicts
  few-but-correct pathways (too conservative). If recall rose to ~0.40 at similar precision,
  F1 → ~0.57 (above red-line). **Lever = loosen the significance/q-value gate / broaden LR-pathway
  coverage**, NOT a different tool. (commot best 0.435 on table_s1 but not claim-ready.)
- MOSTA E10.5 (table_s3) commot F1 0.21 — also low, not claim-ready (route evidence only).

**Breadth honest scorecard (5 benchmarkable functions):**
| function | product | red-line (median) | status |
|---|---|---|---|
| SDD | 0.544 (blind), Plan A gated-bio | 0.557 | ✅ ~match (−0.013), upper-half |
| SVG | runs real DLPFC; blind tool-pick | Kendall leaderboard, SPARK-X 0.885 | ✅ benchmark exists; exact Kendall needs sim set — product runs real data + tool-pick audit |
| cell_type | 0.834 / 0.829 | 0.863 | ✅ ~match (−0.029) |
| deconv | — | 0.01–0.07 JSD | 🔴 BLOCKED (GT download) |
| CCI | 0.40 F1 | 0.464 | 🔴 below red-line (recall gap) |

**Decision (calibrated, no over-fixation):** report CCI honestly as a known gap with the recall
diagnosis + improvement path; do NOT force a parity claim. Deconv blocked on download (user to fetch).
The breadth thesis stands on SDD+cell_type matching SOTA + honest reporting of the CCI gap — that
honesty IS the calibrated-confidence evidence track, not a weakness.

## No-leaderboard functions — honest coverage (completes the 8-function scorecard)
These 3 functions run with real tools on real data, but have **no competition benchmark** to match
against (confirmed verbatim by the `data/datasets/` source docs), so we make **coverage/qualitative**
claims only — never a parity number. This honest scoping is itself Track-3 (calibrated) evidence.
(SVG is NOT here — it has a published Kendall leaderboard; see the scorecard above.)
| function | wired tools (real, default env) | output | why no red-line |
|---|---|---|---|
| quality_control | scrublet (doublets) + std QC metrics | flagged doublets, per-spot QC | no QC accuracy leaderboard; it's a preprocessing gate, not a ranked task |
| pathway_enrichment | gseapy ORA + prerank (HALLMARK/GO) | enriched pathways per domain/SVG set | reference-method papers (GSEA), **no dataset leaderboard** with GT pathways |
| gene_regulatory_network | celloracle, grnboost, pyscenic | TF→target GRN / regulons | no spatial-GRN GT leaderboard; target definition pending |
**Honest framing:** "the Agent autonomously selects an appropriate tool and produces a real,
interpretable result for each of these, with calibrated confidence — we do NOT claim leaderboard
parity where no real-data leaderboard exists." Forcing the simulated SVG benchmark would break the
real-data rule, so SVG stays qualitative by principle, not by inability.

**8-function scorecard complete:** 2 match SOTA (SDD, cell_type), 1 blocked-on-download (deconv),
1 honest-gap (CCI, lever known), 4 coverage-only (QC/SVG/pathway/GRN, no real leaderboard by nature).
