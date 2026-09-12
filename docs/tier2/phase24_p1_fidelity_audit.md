# Phase 24 · P1 — Tool-Fidelity Audit (actual config vs paper full config)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> **Method:** 8 parallel read-only audit agents (one per function) read every product adapter +
> the DIRECT templates in `analyst_agent.py` + the vendored paper source under `vendor/core5_tools/`,
> cross-checked against installed-package defaults. All headline anchors re-verified by hand against
> source. **Zero code changed.** Date: 2026-06-21.
> Deliverable for **P1**: this table, for user review, before any P2 code change.

---

## 0. TL;DR — what the audit found

**Fidelity is not one gap, it is THREE classes of gap.** Sorting every finding into these three is the
key to deciding what is worth fixing:

1. **Subsample caps** (`max_cells` / `max_genes` / `max_reference_cells` / `max_spots`): the deployment
   path runs reference-based + QC/pathway/GRN tools on tiny subsamples ("bounded-smoke"). *Partially*
   lifted by `--benchmark`. Cheap to fix.
2. **Training under-tuning** (epochs / iterations / permutations far below paper): the bigger, quieter
   problem. **NOT fixed by `--benchmark`** (one exception: STAMapper epochs). Cheap-to-expensive.
3. **Under-scoping / algorithmic truncation** (whole pipeline stages skipped — pySCENIC motif pruning,
   SCING bagging, SCENIC+ real eGRN, ADEPT DE-refinement, COMMOT p-values, SD2 autoencoder): needs
   **code changes**, and several are genuinely infeasible from the inputs we have (need GPU / scATAC /
   cisTarget DBs). Hardest, lowest ROI.

### Per-function verdict (deployment path = unknown new data, no flags)

| Function | Benchmarked? | Deploy-path fidelity | One-line verdict |
|---|---|---|---|
| **SDD** | ✅ leaderboard | 🟢 **FULL** | graphst/stagate/banksy run paper config and *exceed* it (5-seed PAS). **Don't touch.** |
| **SVG** | ✅ leaderboard | 🟢 mostly full | sparkx/nnsvg/spark screen full transcriptome; only **Spanve** is capped to 500 genes. 1-line fix. |
| **deconv** | ✅ leaderboard | 🔴 **WORST** | epoch starvation across the board (DSTG 2, SD2 2, stereoscope 10/20000, c2l 40/30000…) + QC cutoffs zeroed. |
| **cell_type** | ✅ leaderboard | 🔴 env-gated | full config is **NOT default** (it's manual env); STAMapper deploy epochs=20 vs paper 350. |
| **CCI** | ✅ leaderboard | 🔴 severe | CellNEST `num_epoch=1` vs **60000**; CellPhoneDB perms 50/1000; COMMOT iters 50/10000 (hardcoded). |
| **QC** | ❌ no leaderboard | 🟠 mixed | 2500-cell cap; scrublet filter gutted; CellBender epochs=2/150. scDblFinder/DropletUtils clean. |
| **pathway** | ❌ no leaderboard | 🟠 weak | GSEA perms=20 vs 1000 → FDR meaningless; GMT hardcoded HALLMARK regardless of tissue. |
| **GRN** | ❌ no leaderboard | 🟠 under-scoped | caps + GENIE3 100/1000, CellOracle bagging 5/20; pySCENIC/SCING/SCENIC+ pipelines truncated. |

### Corrections / refinements to the handoff's "known anchors"

- ✅ **CONFIRMED**: deconv `DSTG/SD2 epochs=2`; CCI `CellNEST num_epoch=1` (paper **60000**, + single run vs 5-run ensemble).
- 🔁 **EXTENDED**: epoch starvation is far broader than the 3 named tools — see deconv/CCI/pathway/QC/GRN tables.
- 🔁 **REFINED (cell_type)**: the handoff says "full-config branch epochs=50 (hippocampus 0.8843)". Actually:
  deploy default is **epochs=20**, `--benchmark` sets **60**, paper API is **350** (tutorial 1000). The 0.8843 came
  from a **manual** `SPATIAL_EXPLORER_STAMAPPER_EPOCHS=50` + raised reference — it is **env-gated, not the default**,
  and the only in-product preset (`cell_type_trial.py`) tunes epochs *down* (5/2), never up.
- 🆕 **SDD is clean (new)**: graphst inherits pkg `epochs=600`, stagate hardcoded `n_epochs=1000`, banksy `λ=0.8` —
  all paper config, no subsample cap, and they *exceed* paper via 5-seed multi-restart + blind-PAS-best.
  The handoff's `GRAPHST_SEEDS=0,1,2` is **stale** — the default is now `0,1,2,3,4` (5 restarts).
- 🆕 **`--benchmark` only lifts CAPS, not epochs (new, structural)**: the flag `setdefault`s 12 cap env vars
  (STAMapper/SVG/deconv/CCI max_*), and **STAMapper epochs=60 / n_pass=8** — but sets **no** deconv/CCI/pathway/GRN
  training-iteration env. So even the "headline benchmark" command runs deconv at epochs=2 and CellNEST at num_epoch=1
  unless you *also* manually export each tool's `*_EPOCHS` / `*_NUM_EPOCH` / `*_ITERATIONS`.

---

## 1. The fidelity architecture (cross-cutting)

**One switch: `--benchmark`** (`run_agent.py:2403-2423`). It `setdefault`s (so an explicit user env still wins):

```
STAMapper: MAX_SPATIAL=100k, MAX_REFERENCE=100k, MAX_GENES=5000, EPOCHS=60, N_PASS=8   ← only tool whose TRAINING is lifted
SVG:       INPUT_MAX_GENES=0 (unbounded), MAX_GENES=2000
deconv:    MAX_SPOTS=100k, MAX_REFERENCE=100k, MAX_GENES=5000                            ← caps only, NO epochs
CCI:       MAX_CELLS=10000, MAX_LR_PAIRS=0                                               ← caps only, NO epochs; only COMMOT-native reads CCI_MAX_CELLS
+ pops DECONV_RETAINED_PREDICTION_CSV (deconv runs fresh/blind)
```

Everything else is per-tool env knobs (hundreds of `SPATIAL_EXPLORER_*`). The product's own `--benchmark` help text
admits the deployment defaults *"silently produce fake-low metrics"* (`run_agent.py:2052`).

**Implication for P2:** the handoff's planned rule **"`n_spots < 50k` → full config"** is exactly right, but it must
cover **axis 2 (epochs/perms)**, not just axis 1 (caps), because `--benchmark` already does axis 1 and the leaderboard
gaps live in axis 2.

---

## 2. SDD — 🟢 FULL FIDELITY (do not touch)

Entry: `analyst_agent.py:519` (`_verified_direct_code_override`, gates `spatial_domain_detection`). No subsample cap on SDD.

| Tool | Param | Deploy | Paper | Verdict |
|---|---|---|---|---|
| graphst | epochs | 600 (pkg default, not overridden) | 600 (`GraphST.py:22`) | ✅ OK |
| graphst | restarts | 5 seeds + blind-PAS-best (`:3693`) | single run | ✅ exceeds |
| stagate | n_epochs / hidden | 1000 / [512,30] (`stagate_runner.py:66`) | 1000 / [512,30] | ✅ OK |
| banksy | λ / k_geom / pca | 0.8 / 15 / 20 (`banksy_runner.py:44`) | 0.8 / 15 / 20 | ✅ OK |
| **adept** | training path | minimal `train_ADEPT` (1000 ep, single seed) | paper `train_ADEPT_use_DE` (DE-guided + imputation) | 🟡 MODERATE (algorithmic; no env) |
| **novae** | fine-tune | zero-shot, `model.fit()` never called | paper fine-tunes | 🟡 MODERATE (algorithmic; no env) |

Workhorses (graphst/stagate/banksy) are paper-faithful — this is why SDD already matches SOTA. ADEPT/Novae are weaker
*modes*, not under-tuned epochs; fixing them needs code, and SDD is already at parity, so **low ROI**.

---

## 3. SVG — 🟢 mostly full (1 real cap)

Entry: `analyst_agent.py:1531` (`max_genes = getenv('SPATIAL_EXPLORER_SVG_MAX_GENES','500')`).

| Tool | Param | Deploy | Paper | Verdict |
|---|---|---|---|---|
| **spanve** | input gene set | **variance-truncated to top-500** (`svg_adapters.py:276-290`) | screen all genes | 🔴 SEVERE (only on deploy; `=2000`/`--benchmark` fixes) |
| nnsvg | normalization | plain lib-size log1p, no `filter_genes` (`:456-458`) | `filter_genes` + scran `logNormCounts` | 🟡 MODERATE (off-recipe) |
| sparkx / spark / nnsvg | genes tested | **full transcriptome** (ignore `max_genes`) | full | ✅ OK |
| sparkx/spark/nnsvg/spanve | stat params | mixture-kernel / poisson / AMMD-k10 / nodist — all match | paper | ✅ OK |

Note: SPARK's paper gene/cell filter is *disabled* (keeps more genes, not fewer) — fine. **Only Spanve is hurt by the 500 cap**;
since blind selection usually picks sparkx/nnsvg, real-world SVG impact is small — but the 1-line default raise is free.

---

## 4. deconv — 🔴 WORST (17 tools; epoch starvation + zeroed QC)

Entry: `analyst_agent.py:2214-2402` (per-tool `getenv('SPATIAL_EXPLORER_DECONV_*','<default>')`). `--benchmark` lifts caps, **not epochs**.

| Tool | Param | Deploy | Paper | Verdict |
|---|---|---|---|---|
| **DSTG** | epochs | **2** (`:2366`) | 200 (`train.py:26`) | 🔴 SEVERE (100×) |
| **SD2** | epochs | **2** (`:2378`) | 100 (`train.py:34`) | 🔴 SEVERE (50×) + autoencoder step skipped |
| **stereoscope** | sc/st_epochs | **10/10** (`adapters:2507/2512`) | 20000/20000 (`parser.py:83,113`) | 🔴 SEVERE (~2000×) |
| **cell2location** | spatial/ref epochs | **40/20** (`:2288/2287`) | 30000/250 (`_model.py:170`) | 🔴 SEVERE |
| **DestVI** | spatial/ref epochs | **20/20** (`:2275/2274`) | 2000/300 (`_destvi.py:582`,`_condscvi.py:360`) | 🔴 SEVERE |
| **Tangram** | num_epochs | **20** (`:2229`) | 1000 (`mapping_utils.py:149`) | 🔴 SEVERE |
| **RCTD** | gene/fc cutoffs, CELL_MIN | **0/0/0/0, 1** (`:1538-1541,1536`) | 1.25e-4/0.5/2e-4/0.75, 25 (`spacexr.R:43-44`) | 🔴 SEVERE (QC disabled) |
| **CARD** | minCountGene/Spot | **0/0** (`:1742-1743`) | 100/5 (`utilities.R:98`) | 🔴 SEVERE (QC disabled) |
| **SpiceMix** | use_spatial / max_iter | **[False] / 10** (`:2852/2840`) | [True] / hundreds | 🔴 SEVERE (disables the method's core) |
| all ref-based | max_genes / ref-cap / per-type floor | 300 / 160–1200 / **2 cells/type** | full | 🟡→🟢 with `--benchmark` (caps only) |
| **SpatialDWLS** | solver | analytic damped-WLS, no epoch knob | same | ✅ OK (clean) |

`--benchmark` → caps to 100k. Epochs need manual `SPATIAL_EXPLORER_DECONV_{DSTG,SD2,TANGRAM}_EPOCHS`, `{STEREOSCOPE_SC,ST}_EPOCHS`,
`CELL2LOCATION_EPOCHS`, `DESTVI/CONDSCVI_EPOCHS`, + RCTD/CARD cutoff envs. **Feasibility:** stereoscope 20k / c2l 30k are GPU-only and
slow; DSTG 200 / SD2 100 / Tangram 1000 are tractable. SpatialDWLS (the SOTA winner blind-selection usually picks) is already clean.

---

## 5. cell_type — 🔴 full config is env-gated, NOT default

Entry: `analyst_agent.py:812` → `cell_type_adapters.py:2197` (`run_cell_type_adapter`). Per-tool epoch/cutoff envs read inside each adapter.

| Tool | Param | Deploy | --benchmark | Paper | Verdict |
|---|---|---|---|---|---|
| **STAMapper** | n_epochs | **20** (`adapters:408`) | 60 | 350 (`pipeline.py:56`) | 🔴 SEVERE (even benchmark < paper) |
| **STAMapper** | n_pass / ref-cap | 5 / 5000 (`:409,396`) | 8 / 100k | 100 / all | 🔴 SEVERE (starves minority classes) |
| **scANVI/scVI** | max_epochs | **20** (`:1975-1976`) | — | ~400 heuristic | 🔴 SEVERE + CPU-only |
| **Tangram** | num_epochs / density | 100 / uniform (`:2154,2157`) | — | 1000 / rna_count_based | 🔴/🟡 |
| **RCTD** | gene/fc cutoffs, CELL_MIN | 0/0/0/0, 1 (`:1812-1816,1810`) | — | paper values (≠0), 25 | 🔴 SEVERE |
| **CellTypist** | use_SGD / epochs | True / 5 (`:1880,1883`) | — | False (full LR) / 10 | 🟡 MODERATE |
| **SingleR** | de.method/fine.tune/quantile | classic / TRUE / 0.8 | — | same | ✅ OK (cleanest) |
| celltrek/sctype/spatialanno/celldex | — | self-declared bounded contracts | — | n/a | N/A by design |

**Key:** nothing in-product makes paper config the default; the 0.8843 was a manual env run. SingleR is the only clean tool.
The `max_reference_cells=5000` + `max_genes=500` defaults are the documented cause of minority-class mode-collapse (hypothalamic 0.48).

---

## 6. CCI — 🔴 severe (permutation/epoch starvation; `--benchmark` nearly useless here)

Entry: `analyst_agent.py:1127-1399` (per-tool `getenv('SPATIAL_EXPLORER_CCI_*','<default>')`).

| Tool | Param | Deploy | Paper | Verdict |
|---|---|---|---|---|
| **CellNEST** | num_epoch / runs | **1 / 1** (`:1237`) | **60000 / 5-run ensemble** (`run_CellNEST.py:26`) | 🔴 SEVERE (~60000×; one forward pass, not training) |
| **CellPhoneDB** | iterations | **50** (`:1168`) | 1000 (`cpdb_statistical_analysis_method.py:15`) | 🔴 SEVERE (20×) |
| **COMMOT** | cot_nitermax | **50** (`cci_adapters.py:1727`, **hardcoded, no env**) | 10000 (`_spatial_communication.py:266`) | 🔴 SEVERE (code-edit only) |
| **SpaCCI** | nboot | **effectively 1** (cap forces n<500 → 0 → clamp 1) | ~1000 auto (`modeling.R:195-200`) | 🔴 SEVERE (hidden) |
| **SpatialDM** | n_perm | 20 (`:1319`) | 1000 (`main.py:133`) | 🟡 MODERATE (z-score analytic softens it) |
| **CellNEST/CellChat** | hidden / nboot | 32 / 50 | 512 / 100 | 🟡 MODERATE |
| per-tool | `*_MAX_CELLS` | 48–160 | full | 🔴 SEVERE; `--benchmark` only feeds COMMOT-native |
| CellPhoneDB/SpaCCI/SpatialDM/COMMOT | thresholds/pvalue | 0.1 / 0.05 etc. — match | paper | ✅ OK |

**`--benchmark` only sets `CCI_MAX_CELLS=10000` + `CCI_MAX_LR_PAIRS=0`**, which only the COMMOT-native adapter reads; every other tool
keeps its own `*_MAX_CELLS` and its low epochs/iterations. **Feasibility:** CellPhoneDB/SpatialDM/SpaCCI permutation lifts are cheap CPU
and should be defaults; full CellNEST (60000 ep × 5) is the one genuinely heavy GPU job.

---

## 7. QC — 🟠 no leaderboard, but real under-tuning

Entry: `analyst_agent.py:622` (`_direct_qc_template`, overrides LLM code). Adapter defaults in `qc_adapters.py`.

| Tool | Param | Deploy | Paper | Verdict |
|---|---|---|---|---|
| all adapters | subsample | **2500 cells × 4000 genes** (`qc_adapters.py:335`) | full | 🔴 SEVERE |
| **scrublet** | min_counts/min_cells/min_gene_var_pctl | **1/1/0** (`:357-361`) | 3/3/85 (`scrublet.py:130`) | 🟡 MODERATE (filter gutted) |
| **CellBender** | model/epochs/z_dim/z_layers | **ambient/2/8/16** (`:428-432`) | full/150/64/512 | 🔴 SEVERE (only epochs env-tunable) |
| **SoupX** | rho / clusters | fixed 0.05 / none (`:647,697`) | `autoEstCont` + clusters (recommended) | 🟡 MODERATE |
| scDblFinder / DropletUtils | params | nfeatures 1352 / niters 10000 / lower 100 | same | ✅ OK |

No doublet/ambient GT for DLPFC → every QC result is self-labeled `benchmark_claim_ready: False` regardless. Fixing improves report
credibility, never a parity number.

---

## 8. pathway — 🟠 no leaderboard; FDR currently meaningless

Entry: `analyst_agent.py:1697-1771`. GMT at `:1698`; perms at `:1726/1733/1769`.

| Tool | Param | Deploy | Paper | Verdict |
|---|---|---|---|---|
| **gseapy/clusterProfiler/fgsea** | permutations | **20** (`:1726/1733/1769`) | 1000 / 1000 / 10000 | 🔴 SEVERE (finest p = 1/20 = 0.05 → BH-FDR meaningless; self-labeled `bounded_bridge_smoke`) |
| GSEA tools | min/max gene-set size | 3 / 5000 | 15 / 500 (gseapy) | 🟡 MODERATE |
| **all tools** | gene-set library | **HALLMARK `h.all.v7.0` hardcoded for every tissue** (`pathway_adapters.py:16-20`) | tissue-appropriate (GO:BP/KEGG/brain) | 🟡 MODERATE (mismatch on brain data) |
| decoupler ORA/activity, AUCell | params | match paper | paper | ✅ OK |

`perms 20→1000` is **one-line and free** (input is a small ranking). No benchmark branch exists — even the contract scripts default to 20.

---

## 9. GRN — 🟠 no leaderboard; caps + truncated pipelines

Entry: `analyst_agent.py:1850` (`_direct_grn_template`). Falls back to a coexpression-correlation proxy if all adapters fail.

| Tool | Param | Deploy | Paper | Verdict |
|---|---|---|---|---|
| all GRN | max_cells / max_genes / max_tfs | 80–400 / 40–1400 / 8–50 | full | 🔴 SEVERE (caps) |
| **GENIE3** | nTrees | 100 (`:1924`) | 1000 (`GENIE3.R:50`) | 🟡 MODERATE |
| **CellOracle** | bagging / threshold_number / clusters | 5 / 1000 / 2 (`:1956-1958,1952`) | 20 / 10000 / all | 🟡→🔴 |
| **pySCENIC** | ctx + AUCell motif pruning | **NOT RUN** (stops at adjacency) | full prune | 🔴 SEVERE (under-scoped) |
| **SCING** | bagging consensus + CMI prune | **NOT RUN** (single network) | bagging | 🔴 SEVERE (under-scoped) |
| **SCENIC+** | engine | **sklearn ExtraTrees surrogate (n_est=25)** | real eGRN | 🔴 SEVERE (proxy, not the method) |
| GRNBoost2 / pySCENIC-adjacency / SCING-GBM | per-tree | SGBM n_est=5000 / 500 — match | paper | ✅ OK |

Per-tree settings are paper-faithful; the damage is caps + skipped pipeline stages. **Feasibility:** SCENIC+/SCRIPro need paired scATAC +
species cisTarget DBs → can't reach paper from expression-only input even with env vars. All GRN outputs self-labeled `not_full_paper_leaderboard`.

---

## 10. Prioritized P2 fix list (impact × cost)

> Principle (handoff): raising fidelity is **legitimate** ("running full config ≠ cheating"). The lever is a deployment-default rule
> **`n_spots < threshold` AND no user override → paper config**, covering axis-2 (epochs/perms), logged for the calibration trail.

### TIER 1 — cheap (CPU/1-line) + high value → do first
| Fix | Site | Benchmarked? |
|---|---|---|
| pathway perms `20 → 1000` | `analyst_agent.py:1726/1733/1769` | ❌ (but FDR currently meaningless → credibility) |
| SVG Spanve cap `500 → 2000` | `analyst_agent.py:1531` | ✅ |
| CCI CellPhoneDB iters `50 → 1000`; SpatialDM n_perm `20 → 1000` | `analyst_agent.py:1168,1319` | ✅ |
| CCI COMMOT cot_nitermax `50 → 10000` (code edit) | `cci_adapters.py:1727` | ✅ |
| CCI raise per-tool `*_MAX_CELLS` so SpaCCI recovers nboot | `analyst_agent.py:1166–1399` | ✅ |
| deconv DSTG `2→200`, SD2 `2→100`, Tangram `20→1000` | `analyst_agent.py:2366,2378,2229` | ✅ |
| cell_type STAMapper epochs `20→350`, n_pass→100, ref→all (the proven 0.8843 lever, made default for small data) | adapters `:408,409,396` | ✅ |
| QC scrublet filter `3/3/85`, lift 2500/4000 cap | `analyst_agent.py:622` / `qc_adapters.py:335` | ❌ |
| pathway tissue-aware GMT (GO:BP for brain) | `analyst_agent.py:1698` | ❌ |

### TIER 2 — needs GPU + minutes-hours (feasibility-gated; gate on `n_spots`/time budget)
- deconv: cell2location `40→30000`, stereoscope `10→20000`, DestVI `20→2000` (GPU-only realistically)
- CCI: CellNEST `num_epoch 1→60000` × 5-run ensemble (GPU, hours)
- cell_type: scANVI/scVI `20→~400` on GPU

### TIER 3 — code changes / under-scoping / partly infeasible (lowest ROI)
- GRN: wire pySCENIC ctx+AUCell, SCING bagging, **real** SCENIC+ eGRN (needs cisTarget DBs / scATAC) — mostly infeasible from expression-only
- deconv: SpiceMix spatial re-enable; RCTD/CARD QC cutoffs restore (code)
- SDD: ADEPT `train_ADEPT_use_DE`, Novae fine-tune (SDD already at parity → skip)

### Recommended architecture for P2
A single **fidelity resolver** (extend the `run_agent.py:2403` `_bench_env` block + per-function template entry points) that,
on the deployment path, sets paper-config when `(no user env override) AND (data size ≤ per-tool feasibility threshold)`, and
**logs every (tool, chosen config, reason)** — this log is both the fidelity fix *and* the foundation the P2.5 optimization Agent
extends from `{tool}` to `{tool × config}`.

---

## 11. Entry-point map (the one place to patch each function)

| Function | Primary patch site | Notes |
|---|---|---|
| SDD | `analyst_agent.py:519` (`_verified_direct_code_override`) | already full; only ADEPT/Novae are code-level |
| SVG | `analyst_agent.py:1531` | raise `SVG_MAX_GENES` default |
| deconv | `analyst_agent.py:2214-2402` | the `getenv(...,'<default>')` literals are the deploy defaults |
| cell_type | `cell_type_adapters.py:2197` ← `analyst_agent.py:812` | resolve per-tool epoch/cutoff env once before dispatch |
| CCI | `analyst_agent.py:1127-1399` | + `cci_adapters.py:1727` (COMMOT, no env) |
| QC | `analyst_agent.py:622` (`_direct_qc_template`) | + `qc_adapters.py` defaults (CellBender non-env args) |
| pathway | `analyst_agent.py:1697-1771` | perms + GMT |
| GRN | `analyst_agent.py:1850` (`_direct_grn_template`) | caps + GENIE3/CellOracle; pipeline stages need code |
| **cross-cutting** | `run_agent.py:2403-2423` (`--benchmark` `_bench_env`) | extend to set axis-2 (epoch/perm) env, not just caps |

---

## 12. Honesty boundary (carry into P2 / paper)

- The **5 benchmarked functions** are where fidelity → leaderboard numbers. SDD is already full; SVG/deconv/cell_type/CCI have real,
  legitimate gains from Tier-1 fixes. This is **not** cheating (running a tool at its published config is fidelity, not leakage).
- The **3 non-benchmarked functions** (QC/pathway/GRN) gain *credibility*, never a parity number — keep reporting them as coverage/qualitative.
- **`--benchmark` should be made honest**: today it claims "full scale" but leaves deconv/CCI training under-tuned. P2 should either fix
  the flag to cover axis-2, or rename what it promises.
- Feasibility is real: stereoscope/cell2location/CellNEST at paper epochs need GPU + time; SCENIC+ needs data we don't have. The deployment-
  default rule must be **size/feasibility-gated**, and every auto-decision logged — that log is the calibration evidence the thesis rests on.
