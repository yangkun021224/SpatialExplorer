# Breadth Red-Line Table — 8 core functions (verification anchors)

> Compiled 2026-06-19 from `tier2_targets.csv`, `gate_decision.md`, `breadth_celltype.md`,
> `objective_study_findings.md`, and `baselines/.../protocols.yaml`.
> **Purpose:** for each function, the "red line" = published-method **median** — the product's
> blind run must land in the upper half (≥ median, or within config/exec variance ≈ −0.03–0.07),
> never clearly below. This is the calibration evidence ("Agent reaches expert level"), NOT a
> universal-beat claim.

## The table

| # | Function | Real-GT benchmark? | Dataset(s) | Metric | Spread min/median/SOTA | Red line | Product status |
|---|---|---|---|---|---|---|---|
| 1 | quality_control | **no** | — | — | — | — | coverage-only (qualitative) |
| 2 | **spatial_domain_detection (SDD)** | **yes** | DLPFC 6-slice (Visium) + STARmap (imaging) | ARI/NMI | 0.307 / **0.557** / 0.613 | **0.557** | ✅ conditional-go, blind mean 0.544 (−0.015), beat 2/6 |
| 3 | spatial_variable_genes (SVG) | **simulated only** | 50_datasets (sim) | Kendall-τ | 0.89 / ~0.915 / 0.94 | ~0.915 | ⚠️ sim violates real-data rule → not a clean anchor |
| 4 | **cell_type_annotation** | **yes** | MERFISH hypothalamic + retina (2 tissues) | Accuracy | 0.863 / **0.863** / 0.90 | **0.863** | ✅ 2 tissues: 0.834 / 0.829 (−0.029/−0.071) |
| 5 | **deconvolution** | **partial** | seqFISH+ (10k genes) | JSD/RMSE | RCTD 0.01 … DestVI 0.07 | 0.01–0.07 | ⛔ GT proportions file missing locally (download) |
| 6 | cell_communication (CCI) | **partial/weak** | DLPFC S36B (Visium) | Avg-F1 | — / **0.494** / — | 0.494 | ⚠️ same tissue as SDD; smoke-mode default (500 cells) |
| 7 | pathway_enrichment | **no** (method-paper only) | — | AUC | 0.92–0.99 | — | coverage-only (qualitative) |
| 8 | gene_regulatory_network (GRN) | **no** | — | — | — | — | target def pending |

## Strategic read (reshapes the breadth phase)
- **Only 4 functions can carry a red-line claim**: SDD ✅, cell_type ✅, deconv (needs GT
  download), CCI (needs full-scale config + a *diverse* tissue — current bench is same-tissue/weak).
- **SVG, QC, pathway, GRN = coverage/qualitative**, not beat-the-median. Honest framing: the
  product *runs* them correctly and reports honestly; we do NOT claim leaderboard parity where no
  real leaderboard exists.
- **Implication for NM positioning**: the thesis cannot rest on "match SOTA on all 8" (only ~4
  have benchmarks). Weight shifts to: (i) the ~4 benchmarked functions matching SOTA = calibration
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
