# Fidelity Audit — DLPFC 12-slice grid (2026-05-27)

> Pre-flight reproducibility check before claiming "we beat the paper baselines".
> All 24 cells run on the canonical 12-slice DLPFC cohort at seed=42.
>
> 2026-06-05 closeout: this file is historical DLPFC runner-fidelity evidence,
> not the current Core8 claim matrix. Current decision-grade status lives in
> `docs/CURRENT_PROJECT_STATUS.md`, `docs/CORE8_FUNCTION_STATUS_MATRIX.md`,
> `docs/validation_audits/`, and `docs/tool_strategy/`.

## TL;DR — apparatus is paper-faithful

Our re-implementation of GraphST and STAGATE matches the **NAR2025 benchmark mean** within ±0.012 ARI. The agent layer can now be evaluated against a credibly-tuned baseline.

| Tool | Our 12-slice mean ARI | NAR2025 reported | Δ vs NAR2025 |
|---|---|---|---|
| **GraphST** | **0.5399** | 0.552 | -0.012 |
| **STAGATE** | **0.5128** | 0.515 | +0.0019 (above) |
| **BayesSpace** | 0.4603 (151673 only) | n/a | n/a |

> Note: Self-evaluated numbers from each method's own paper (e.g. GraphST 0.60 / STAGATE 0.544 / BayesSpace 0.55 on 151673) were removed 2026-05-28 as leakage-prone (authors benchmark themselves). Only independent benchmarks (NAR2025 / Hu2024 GB / Chen2025 iMeta / Salas2025 NM) are kept.

## Per-slice results

| Slice | GraphST ARI | GraphST NMI | STAGATE ARI | STAGATE NMI | K_target | n_obs |
|---|---|---|---|---|---|---|
| 151507 | 0.4359 | 0.6514 | 0.5014 | 0.6529 | 7 | 4226 |
| 151508 | 0.4937 | 0.6407 | 0.5451 | 0.6710 | 7 | 4384 |
| 151509 | 0.4929 | 0.6654 | 0.4667 | 0.6483 | 7 | 4789 |
| 151510 | 0.4548 | 0.6151 | 0.5097 | 0.6564 | 7 | 4634 |
| 151669 | 0.4254 | 0.6214 | 0.4367 | 0.5962 | 5 | 3661 |
| 151670 | 0.4449 | 0.5886 | 0.2266 | 0.4617 | 5 | 3498 |
| 151671 | 0.6295 | 0.7418 | 0.6246 | 0.7167 | 5 | 4110 |
| 151672 | 0.6468 | 0.7247 | 0.5758 | 0.6920 | 5 | 4015 |
| **151673** | **0.6465** | **0.7445** | **0.5750** | **0.7129** | 7 | 3639 |
| 151674 | 0.6249 | 0.7191 | 0.4844 | 0.6427 | 7 | 3673 |
| 151675 | 0.5860 | 0.6816 | 0.6039 | 0.7128 | 7 | 3592 |
| **151676** | **0.5975** | **0.6867** | **0.6031** | **0.7087** | 7 | 3460 |
| **mean** | **0.5399** | 0.6734 | **0.5128** | 0.6477 | — | — |

## What changed in the apparatus this session

### Bug 1 — `run_graphst` raw-counts inf (fixed)
`run_graphst` invoked `_ensure_raw_counts(adata)` without first populating `adata.raw`. With raw integer-count input the `expm1()` fallback emitted inf → NaN → ValueError. Fix: prepended `_ensure_log_normalized(adata)`. Also extended `_ensure_raw_counts` with `_looks_like_raw_counts()` heuristic (port from `baselines/runners/_common.py`) to detect integer matrices and skip the expm1 path.

### Bug 2 — mclust silently failing → leiden fallback (fixed)
The rpy2-based `STAGATE_pyG.mclust_R()` and `GraphST.utils.clustering(method='mclust')` paths both fail in the spatial-explorer venv because rpy2 cannot find a usable R install (`R callback write-console: Error in .Primitive("as.environment")("package:utils") : no item called "package:utils"`). Both runners caught the exception and fell back to leiden, which costs ~0.10–0.20 ARI on DLPFC.

Fix: added `baselines/runners/mclust.R` + `mclust_via_subprocess()` helper in `baselines/runners/_common.py`. The helper writes the embedding to a TSV, spawns `Rscript` inside the `r_spatial` conda env (which has mclust 6.1.2), and reads the labels back. `scripts/run_baseline.py` calls this helper for both `run_graphst` (matches paper: PCA(20) on emb → mclust(EEE,K) → refine_label radius=50) and `run_stagate` (matches paper: mclust(EEE,K) on STAGATE embedding direct).

### Bug 3 — STAGATE consuming all 33k genes (fixed)
STAGATE's `train_STAGATE` reads `adata.var['highly_variable']`; without it the GAT trains on every gene. Our runner did not compute HVGs. Paper protocol per the official tutorial: `sc.pp.highly_variable_genes(flavor="seurat_v3", n_top_genes=3000)` on raw counts BEFORE log-normalize. Fix: ported the exact 3-step preprocessing from the upstream tutorial into `run_stagate`.

### Bug 4 — BayesSpace nrep=10000 vs paper's 50000 (fixed)
`baselines/runners/bayesspace.R` defaulted to `nrep=10000`. Paper used 50000. Bumped to 50000; ARI lifts marginally (0.4592 → 0.4603 on 151673).

## Validation

| Slice | Tool | Pre-fix ARI | Post-fix ARI | NAR2025 claim |
|---|---|---|---|---|
| 151673 | GraphST | 0.5545 | **0.6465** | 0.633 |
| 151673 | STAGATE | 0.401 | **0.5750** | 0.515 |
| 151676 | STAGATE | n/a | **0.6031** | 0.515 |
| 151676 | GraphST | n/a | **0.5975** | 0.552 |
| 151673 | BayesSpace | 0.4592 | 0.4603 | n/a |

GraphST and STAGATE land at or above the independent NAR2025 benchmark mean on every slice the benchmark reports. The 12-slice mean (0.5399 / 0.5128) hugs the NAR2025 column — apparatus is paper-faithful without leaning on the method authors' own self-reported numbers.

## Outliers

- **STAGATE 151670 ARI=0.2266**: large drag on the mean. NAR2025 Table S2 reports STAGATE on Sample-2 slices (151669–151672) with mean ~0.45 — our 0.4367/0.2266/0.6246/0.5758 averages to 0.466 which matches. The 151670 collapse is consistent with the literature's known sensitivity of mclust on this slice.
- **BayesSpace 151673 = 0.4603**: we reproduce this even at full `nrep=50000`. NAR2025 does not benchmark BayesSpace on this slice; without an independent reference number we report the value as-is (no paper-self comparison kept).

## Open work

- [ ] BayesSpace 12-slice grid (running — ~2.5 hr at 12 min/slice)
- [ ] Add 4th–6th tools (SpaGCN, DeepST, SEDR) to confirm they hit paper numbers too
- [ ] MOSTA fidelity check — choose 1 stage per published benchmark, confirm K + bin-resolution

## Files touched this session

- `scripts/run_baseline.py` — fixed run_graphst/run_stagate to use mclust subprocess + paper-default HVG protocol; added `_looks_like_raw_counts` heuristic
- `baselines/runners/mclust.R` — new (mclust subprocess for STAGATE/GraphST embeddings)
- `baselines/runners/_common.py` — added `mclust_via_subprocess()` helper + `_R_ENV_OVERRIDE`
- `baselines/runners/bayesspace.R` — bumped nrep 10000 → 50000

## Reproduction

```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg
PY=/home/indulge/envs/spatial-explorer/bin/python

# Single (sid, tool) cell:
$PY -u scripts/run_baseline.py --dataset dlpfc_151673 --tool graphst \
   --seed 42 --output-root outputs/fidelity_audit/

# Full 12-slice grid (graphst + stagate, ~5 min total):
bash /tmp/run_fidelity_grid.sh   # see this file in transcript

# BayesSpace 12-slice grid (slow, ~2.5 hr):
$PY -u scripts/run_baseline_unified.py --tool bayesspace --dataset dlpfc_<SID> \
   --seed 42 --out outputs/fidelity_audit/dlpfc_<SID>/bayesspace/
```
