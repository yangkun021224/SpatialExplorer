---
name: Spatial Domain Detection
category: spatial_domain_detection
tools: [banksy, stagate, graphst, novae, bayesspace, spagcn]
---
## Overview
Identify spatial domains (tissue regions with coherent gene expression) using graph-based, Bayesian, or deep-learning spatial clustering methods. This is typically the first analytical step.

## Workflow
1. **Spatial graph construction** — Tool: squidpy | Build spatial neighbor graph with `sq.gr.spatial_neighbors()`
2. **Domain detection (primary)** — Tool: banksy/stagate/graphst/novae | Run spatial-aware clustering with the ACTUAL library
3. **Domain detection (secondary)** — Tool: a DIFFERENT tool from above | Run a second, genuinely different method for robustness
4. **Visualization** — Tool: squidpy/scanpy | Plot domains on tissue coordinates with `sc.pl.spatial()`
5. **Validation** — Tool: squidpy | Compute Moran's I (`sq.gr.spatial_autocorr`) for spatial coherence of domain labels

## Key Considerations
- Compare at least 2 methods for robustness — they MUST be truly different algorithms (not the same leiden call with two column names)
- Validate detected domains against H&E morphology if image is available
- Check spatial continuity: domains should form contiguous regions, not scattered spots
- **NEVER rename a leiden call to pretend it is BANKSY / STAGATE / GraphST / Novae / SpaGCN.** If the real library cannot be imported or its call fails, the fallback column MUST use the suffix `_leiden_fallback` (e.g., `stagate_leiden_fallback`) so downstream evaluation knows the real method did not run.
- If multiple methods are requested but only one real library is available, run that real library for one column and explicitly use the `_leiden_fallback` suffix for the others — do NOT silently copy one output across multiple tool-named columns.
- **DO NOT wrap tool calls in broad `try / except` that silently falls back to leiden.** Prefer letting the real library raise the exception. The orchestrator has a tool-fidelity retry layer that will catch silent failures (explicit `<tool>_leiden_fallback` column, or `<tool>_domains` byte-identical to a `*_leiden_fallback` column) and automatically ask you to fix the specific tool call up to N times (configured in `config/runtime.yaml`). If you MUST use `try / except`, the `except` block is ALLOWED to create only `<tool>_leiden_fallback` — **never** copy fallback values into the canonical `<tool>_domains` column.

## Output Requirement
The analysis code MUST add a NEW categorical column to `adata.obs` containing the detected spatial domains. **Column name must reflect the actual algorithm that ran**:

| If this library actually ran | Column name |
|---|---|
| BANKSY (`import banksy`) | `banksy_domains` |
| STAGATE (`import STAGATE_pyG`) | `stagate_domains` |
| GraphST (`import GraphST`) | `graphst_domains` |
| Novae (`import novae`) | `novae_domains` |
| BayesSpace (R bridge) | `bayesspace_domains` |
| SpaGCN (`import SpaGCN`) | `spagcn_domains` |
| **leiden used as fallback because the real lib failed** | `<tool>_leiden_fallback` (e.g. `stagate_leiden_fallback`) |

Do NOT overwrite or reuse `cluster`, `leiden`, or `louvain` — those are pre-existing annotations.

## Reference code — use these ACTUAL library calls

### STAGATE
```python
import torch, scanpy as sc, STAGATE_pyG as STAGATE
STAGATE.Cal_Spatial_Net(adata, rad_cutoff=None, k_cutoff=6, model='KNN', verbose=True)
STAGATE.Stats_Spatial_Net(adata)
adata = STAGATE.train_STAGATE(adata, hidden_dims=[512, 30], n_epochs=1000,
                               lr=0.001, device=torch.device('cpu'))
sc.pp.neighbors(adata, use_rep='STAGATE')
sc.tl.leiden(adata, key_added='stagate_domains', resolution=0.5)
```

### GraphST
```python
import GraphST, scanpy as sc, torch
model = GraphST.GraphST(adata, device=torch.device('cpu'))
adata = model.train()  # produces adata.obsm['emb']
sc.pp.neighbors(adata, use_rep='emb')
sc.tl.leiden(adata, key_added='graphst_domains', resolution=0.5)
```

### Novae (zero-shot, pre-trained)
**🚨 CRITICAL — Novae 1.0.x API has TWO non-negotiable prerequisites BEFORE any `Novae(...)`, `.fit()`, `.compute_representations()`, or `.assign_domains()` call. Skipping them raises `AssertionError: Column 'novae_sid' not found`.**

**STEP 0 (REQUIRED FIRST — do this before importing the model):**
```python
import novae
# Build novae's internal spatial-neighbor graph. This populates
# adata.obs['novae_sid'] which every later Novae call REQUIRES.
novae.spatial_neighbors(adata)
# For pixel-unit coordinates (e.g. Visium), also set the micron scale:
# novae.settings.scale_to_microns = 0.2125
```

**STEP 1 — USE ZERO-SHOT ONLY. Fine-tuning is forbidden in this pipeline: on >50k cells it takes 40+ minutes on CPU and adds no measurable quality vs the pretrained checkpoint.**

```python
# REQUIRED — zero-shot path. Do NOT call .fit() — it is unsupported here.
model = novae.Novae.from_pretrained("MICS-Lab/novae-human-0")
model.compute_representations(adata, zero_shot=True)
model.assign_domains(adata, n_domains=n_clusters_target, key_added='novae_domains')

# Verify the column landed in adata.obs — the orchestrator hard-checks this.
assert 'novae_domains' in adata.obs.columns, "novae_domains was not written to adata.obs"
print(f"PRODUCED_COLUMN: adata.obs['novae_domains'] (n_categories={adata.obs['novae_domains'].nunique()})")
```

**FORBIDDEN PATTERNS** (these caused real failures in prior runs):
- ❌ Calling `novae.Novae(adata)` without first running `novae.spatial_neighbors(adata)` → AssertionError
- ❌ Calling `model.fit()` — fine-tuning is unsupported in this pipeline (40+ min on CPU, no quality gain). Use only `from_pretrained` + `compute_representations(zero_shot=True)`.
- ❌ Wrapping the entire block in `try/except` that silently falls back to leiden and writes the result to `adata.obs['novae_domains']` — that pretends Novae ran when it did not.
- ❌ Computing `model.predict(...)` or storing labels in a local variable WITHOUT assigning `adata.obs['novae_domains'] = ...`. The orchestrator validates by reading the saved h5ad — labels not on `adata.obs` are lost.

If Novae fails after the zero-shot path is attempted correctly, write the fallback to `adata.obs['novae_leiden_fallback']` (NEVER to `novae_domains`).

### BANKSY (Python port)
```python
import banksy
from banksy.initialize_banksy import initialize_banksy
from banksy.run_banksy import run_banksy_multiparam
banksy_dict = initialize_banksy(adata, coord_keys=('array_row','array_col','spatial'),
                                 k_geom=6, nbr_weight_decay='scaled_gaussian',
                                 max_m=1, plt_edge_hist=False, plt_nbr_weights=False,
                                 plt_agf_angles=False)
results_df = run_banksy_multiparam(adata, banksy_dict=banksy_dict, lambda_list=[0.2],
                                    resolutions=[0.7], color_list=None,
                                    max_m=1, annotation_key=None, save_fig=False,
                                    variance_balance=False, match_labels=False)
adata.obs['banksy_domains'] = results_df.iloc[0]['labels'].copy()
```

### LAST-RESORT fallback (real lib unavailable) — use HONEST naming
```python
# Use ONLY when the chosen tool's import or call fails.
# Column MUST be suffixed `_leiden_fallback` so evaluation knows the real
# tool did not run.  DO NOT name this 'stagate_domains' or 'banksy_domains'.
import squidpy as sq, scanpy as sc
sq.gr.spatial_neighbors(adata, coord_type="generic", n_neighs=6)
sc.tl.leiden(adata, adjacency=adata.obsp["spatial_connectivities"],
             key_added=f"{tool_id}_leiden_fallback", resolution=0.5)
```

## Output Files
| File | Description |
|------|-------------|
| spatial_domains.png | Domain map overlaid on tissue coordinates |
| domain_comparison.png | Side-by-side comparison of 2+ methods |
| domain_markers.csv | Top marker genes per domain from `sc.tl.rank_genes_groups` |
