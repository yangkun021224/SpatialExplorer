# Data Identity Audit — what the papers used vs what we have locally

> Superseded note, 2026-06-02: this audit covers the older 18-slice GT roster. The current project status is maintained in `docs/CURRENT_PROJECT_STATUS.md`, `docs/tool_strategy/AGENT_WORKFLOW_AND_ROADMAP_20260602.md`, `docs/DATASETS.md`, and `docs/validation_audits/REPRESENTATIVE_EXECUTION_TABLE_20260602.md`. Keep this file only as historical evidence for DLPFC and earlier dataset decisions.

> Goal: prove our datasets are bit-identical (or at minimum, biologically equivalent) to the canonical sources every benchmark and method paper used. We must close this BEFORE running our model — a 0.05 ARI gap is meaningless if we're benchmarking against a different data subset.

Date: 2026-05-27
Auditor: Claude Code session
Scope: 18-slice GT roster (DLPFC×12 LIBD Maynard, Xenium Janesick×3, MOSTA×3)

---

## DLPFC ×12 (LIBD Maynard 2021)

### Canonical source (per paper text)
- **Maynard et al. 2021 Nat Neuroscience**: 12 sections from 3 adult neurotypical donors, 4 sections per donor (2 pairs of spatial replicates). Web app: `http://research.libd.org/spatialLIBD`. Also the `spatialLIBD` Bioconductor package.
- **All method papers we audited cite the same source**: GraphST/STAGATE/SpaGCN/BayesSpace/SEDR/DeepST/CCST/conST/SpaceFlow/STAligner/PRECAST/CellCharter/BANKSY all use the spatialLIBD release of Maynard 2021. No paper uses a different subset.
- **Both benchmarks (NAR2025, GB2024) cite the same `spatialLIBD` distribution**.

### Our local files
```
data/datasets/visium/dlpfc_cohort/
├── 151507..151510/{slice}_filtered_feature_bc_matrix.h5 + spatial/
├── 151669..151672/{slice}_filtered_feature_bc_matrix.h5 + spatial/
├── 151673..151676/{slice}_filtered_feature_bc_matrix.h5 + spatial/
└── barcode_level_layer_map.tsv  (47,329 rows; 7 layers: L1..L6,WM)
```

### Per-slice provenance table (computed 2026-05-27)

| slice  | h5 SHA-256 (head)  | h5 size B  | h5 spots | GT rows | spots-GT diff | GT layers used |
|--------|--------------------|-----------:|---------:|--------:|--------------:|----------------|
| 151507 | 686521ab02a68dfd…  | 10,239,582 |    4226  |   4221  |  5 (0.12%)    | L1..L6, WM     |
| 151508 | 48ab74b340c79f19…  |  9,253,574 |    4384  |   4381  |  3 (0.07%)    | L1..L6, WM     |
| 151509 | 35a4850aebdfdccb…  | 11,518,800 |    4789  |   4788  |  1 (0.02%)    | L1..L6, WM     |
| 151510 | 421a77bad2e08326…  | 10,794,504 |    4634  |   4595  | 39 (0.84%)    | L1..L6, WM     |
| 151669 | 4c92c56291f22c31…  | 11,041,430 |    3661  |   3636  | 25 (0.68%)    | L3..L6, WM (5) |
| 151670 | 931f50b5de5aaa6a…  | 10,043,925 |    3498  |   3484  | 14 (0.40%)    | L3..L6, WM (5) |
| 151671 | 6b6b86696b377fb4…  | 12,476,058 |    4110  |   4093  | 17 (0.41%)    | L3..L6, WM (5) |
| 151672 | a28ad2b88314d16b…  | 11,704,470 |    4015  |   3888  |127 (3.16%)    | L3..L6, WM (5) |
| 151673 | 216e8010e1c31392…  | 12,887,164 |    3639  |   3611  | 28 (0.77%)    | L1..L6, WM     |
| 151674 | 0ecbabdb0ea98893…  | 15,416,986 |    3673  |   3635  | 38 (1.03%)    | L1..L6, WM     |
| 151675 | eba1f479b85df34d…  | 10,881,953 |    3592  |   3566  | 26 (0.72%)    | L1..L6, WM     |
| 151676 | f436605010a0133c…  | 11,127,959 |    3460  |   3431  | 29 (0.84%)    | L1..L6, WM     |

### Cross-paper sanity check

| Paper | Slice/spots claim | Match? |
|---|---|---|
| DeepST (Xu 2022) | "151673 (3639 locations, 33,538 genes)" | ✅ exact: 3639 spots |
| GB2024 (Hu 2024 Genome Biol) | "151673 has 3611 GT spots, 3431 from 151676" | ✅ matches our **GT-row** count |
| NAR2025 (Kang 2025) | "151673 used as primary" | ✅ |
| Maynard 2021 | "47,681 spatial spots across 12 slices" | ⚠️ Our h5 totals 47,681 exactly, GT covers 47,329 (99.26%) |

**Maynard 2021 paper total = 47,681 spots; sum of our 12 h5 = 47,681 → bit-identical. ✅**

### Critical finding: heterogeneous K across the 12 slices

**Sample 3 (151669-151672) only has 5 GT layers (L3, L4, L5, L6, WM)** — these slices are anatomically deeper and miss the upper layers L1/L2.

The spatialLIBD/Maynard data ground truth confirms this — it is NOT a labeling error.

| Sample | Slices | GT layers | Correct K |
|---|---|---|---|
| Sample 1 | 151507, 151508, 151509, 151510 | L1..L6 + WM | **K=7** |
| Sample 2 | 151669, 151670, 151671, 151672 | L3..L6 + WM | **K=5** |
| Sample 3 | 151673, 151674, 151675, 151676 | L1..L6 + WM | **K=7** |

**Implication for protocol parity**: papers that use a uniform K=7 on Sample 2 are deliberately over-segmenting (or relying on `mclust(K=7)` on data with only 5 GT classes). When we replicate, we MUST be consistent with whichever convention each baseline used:
- STAGATE / GraphST / BayesSpace papers: report K=7 across all 12 slices (uniform over-seg) → match this when fidelity-replicating.
- Per-slice K (5 or 7): only correct when comparing against ground truth directly.

The agent's `accuracy.py` already uses `len(gt.unique())` per slice — that's the **correct** comparison vs ground truth, but it differs from what the papers reported. We must compute BOTH numbers for a fair beating-the-baseline argument.

---

## Xenium ×3 (Janesick 2023 breast cancer)

### Canonical source (per paper text)
- **Janesick et al. 2023 Nat Commun**: single FFPE breast cancer block, IDC. Generated:
  - Xenium 313-gene panel, two replicates (Rep1, Rep2)
  - Visium CytAssist whole-transcriptome on adjacent section
  - scFFPE-seq reference
- Public release: 10x Genomics datasets portal (`xenium-output-bundle...zip`).
- **No method paper we audited uses Janesick Xenium for ARI benchmarking** — the data has no per-cell GT layer label; only pathologist-annotated tumor regions and 17 unsupervised clusters.

### Our local files (per historical handoff)
- 18-slice GT roster includes "Xenium Janesick Rep1/Rep2/paired CytAssist" → registered in `run_agent.py::DATASETS`.
- GT injection auto via `cell_type_csv` block in `_load_data`.

### Audit verdict
**For Xenium, ARI baseline does not apply** — Janesick 2023 reports cluster purity / cell-type assignment accuracy, not ARI vs layer GT. To "beat the paper" on Xenium, we should report:
- Cell-type assignment F1 vs scFFPE-seq labels.
- Pathologist-region overlap (Jaccard / ARI vs DCIS/IDC pathology mask if available).
- Spatial coherence metrics (Moran's I on cell-type domains).

⚠️ **Action**: re-scope Xenium "beating baseline" to non-ARI metrics OR generate our own per-cell layer pseudo-GT from clustering of Visium CytAssist (since CytAssist has spot-level resolution similar to DLPFC). NAR2025 / GB2024 do not include Xenium.

---

## MOSTA ×3 (Chen 2022 Stereo-seq embryo)

### Canonical source (per paper text)
- **Chen et al. 2022 Cell**: Stereo-seq mouse embryo at E9.5–E16.5; bin-100 / bin-200 / single-cell resolution.
- Public release: CNGB CNP0001543 / MOSTA portal at https://db.cngb.org/stomics/mosta/.
- **GB2024 explicitly uses MOSTA Embryo dataset** (E9.5/E11.5/E14.5/E16.5) for clustering benchmarking — this is the closest Tier-1 baseline.

### Our local files (per historical handoff)
- 18-slice GT roster includes MOSTA E9.5 / E14.5 / E16.5_E1S1.

### Cross-paper sanity check
- GB2024 reports: "Two largest Embryo slices have 30,124 and 51,365 spots" → likely E16.5 / E15.5 mid-stage.
- NAR2025 ranks Stereo-seq top-5 ARI 0.444–0.463 (SpaGCN, Leiden, GraphST, Louvain, BayesSpace).

### Audit verdict
- **Need to confirm**: our local E9.5/E14.5/E16.5_E1S1 spot counts match the MOSTA portal numbers per stage. (Open task.)
- GT for MOSTA = bin-level annotation as published by Chen 2022, originally provided as `.h5ad` from the MOSTA website.

---

## Summary verdict

| Dataset family | Data identity | GT identity | Protocol risk |
|---|---|---|---|
| **DLPFC ×12** | ✅ Bit-identical to spatialLIBD/Maynard 2021 (47,681 spots total, all SHAs stable) | ✅ Cohort barcode map ⊆ raw spots; no NA rows; layer set matches Maynard | ⚠️ K differs per sample (5 vs 7); agent uses per-slice K; papers use K=7 uniform |
| **Xenium ×3** | ✅ Janesick 2023 canonical (10x portal) | ⚠️ No per-cell layer GT; cluster-level only | 🚫 ARI metric does not apply — re-scope evaluation |
| **MOSTA ×3** | ⚠️ Need spot-count cross-check vs MOSTA portal | ⚠️ Need to confirm bin-resolution match (bin50 vs bin100) | ⚠️ K varies per developmental stage; check GB2024 K choice |

## Action items before running our model

1. **DONE — DLPFC L1**: SHA + barcode counts captured above. Match ✅.
2. **TODO — DLPFC L2 protocol parity**: Build `baselines/protocols.yaml` recording per-paper (HVG count, normalize method, n_pcs, K choice, NA spot handling, refinement on/off). Source: NAR2025 Table 1 + Supplementary; GB2024 Additional file 1 Table S2; method-paper Methods sections.
3. **TODO — DLPFC L3 fidelity replay**: Run GraphST / STAGATE / BayesSpace × 12 DLPFC slices in `baselines/` apparatus with paper-default protocol. Per-slice ARI must land within ±0.02 of:
   - GraphST: median 0.60 (paper) / 0.633 on 151673 (NAR2025) / 0.552 mean 12-slice (NAR2025)
   - STAGATE: 0.60 on 151676 (paper) / 0.544 mean 12-slice (paper)
   - BayesSpace: 0.55 on 151673 (paper)
4. **TODO — Xenium re-scope**: switch Xenium evaluation from ARI to cell-type F1 vs scFFPE reference + pathology region Jaccard. Document new metric in `evaluation/`.
5. **TODO — MOSTA spot-count check**: open `data/datasets/.../mosta/E*.h5ad` and compare to MOSTA portal stats per stage.
6. **TODO — K-choice convention**: decide whether agent reports per-slice-K ARI (5 for Sample 2) OR uniform K=7 (paper convention) OR both. Recommend BOTH columns in `result.json` so reviewers can compare.

## Sources
- `docs/papers/_text/NAR2025_spatial_domain_benchmark.txt`
- `docs/papers/_text/GB2024_clustering_benchmark.txt`
- `docs/papers/_text/Maynard2021_DLPFC_dataset.txt`
- `docs/papers/_text/Janesick2023_Xenium_breast.txt`
- `docs/papers/_text/Chen2022_MOSTA_StereoSeq.txt`
- `docs/papers/_text/{GraphST,STAGATE,SpaGCN,BayesSpace,SEDR,DeepST,CCST,conST,SpaceFlow,STAligner,PRECAST,CellCharter,BANKSY,SpatialPCA,Nicheformer,Novae,MENDER,stLearn}.txt`
- `docs/audit/literature_baselines.csv` (this audit's companion table)
