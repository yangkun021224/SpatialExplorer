# Biology-Selection Integration — Code Map (for Phase 14.3)

> Read-only map of the product's blind SDD-selection path, so a biology marker-agreement
> signal can be threaded in **without GT leakage**. Captured 2026-06-19. Line numbers are
> approximate (verify before editing). Only act on this if the 12-slice verdict = A or B.

## The selection flow (3 layers)
1. **Analyst template** (`agents/analyst_agent.py` ~2790–2864, `_baseline_runner_direct_template`):
   per-tool DIRECT code template. Loops `SPATIAL_EXPLORER_GRAPHST_SEEDS` (default `0,1,2,3,4`),
   runs tool on `adata.copy()` per seed, computes `_pas = _compute_pas(_labs, _sdd_sp).get('pas')`
   (~2849), keeps **lowest-PAS** (`_sdd_best`, ~2852), writes best labels to `adata.obs[_col]`,
   prints `SDD_SELECTED: seed=.. pas=.. (blind PAS-best)` + `PRODUCED_COLUMN:`.
   → This is the **per-seed restart** pick (one tool, many seeds).
2. **Orchestrator post-SDD** (`agents/orchestrator.py` ~1296–1339): after the SDD step, for each
   produced `*_domains` column computes `_col_pas[_c] = _compute_pas(...).get('pas')` (~1318), then
   `best = self._select_best_domain_col(new_cols, findings, platform_context, col_pas=_col_pas)`
   (~1327) → `domain_context["latest_domain_col"] = best` (~1333).
   → This is the **cross-tool/cross-column** pick (graphst vs stagate vs banksy …).
3. **`_select_best_domain_col`** (`orchestrator.py` ~2252–2339): tiered — ARI-from-findings (legacy)
   → **per-column PAS lowest** (~2298–2309; `min(scored)`, near-ties within +0.02) → platform
   priority → spatial_leiden → known-tool order → last col.
4. **Reporting** (`agent_runtime/core8_figures.py` ~611–752, `compute_sdd_metric_and_figures`):
   enumerates `pred_cols = [c ... endswith('_domains')]` (~640); computes PAS per col (~717);
   `blind_col = min(pas_by_col)` (~722); `selection_basis = "blind_pas"`; surfaces `oracle_*`
   separately (audit only). Tested by `tests/test_core8_sdd_blind_metric_selection.py`.

## compute_pas signature (`ground_truth.py` ~69–107)
`compute_pas(labels, spatial, k=10) -> {'pas': float|None, 'pas_k', 'pas_n_abnormal', 'pas_n_evaluated'}`
— lower pas = more spatially coherent. labels→str array; spatial→coords array.

## Where the LLM agent can supply tissue markers (the "Agent uses knowledge" hook)
`agents/planner_agent.py` ~412–427: the Planner user message already injects `## Tissue Type
{tissue_type}`. Natural home to add `## Tissue-Specific Domain Markers` (LLM proposes per-tissue
layer markers). Then thread the chosen marker panel via `domain_context` to orchestrator selection.

## Integration point for the marker-agreement signal (Outcome A/B)
Best site = **orchestrator ~1318**, alongside the per-column PAS loop. Add a parallel
`_col_marker_agreement[_c]` computed from a tissue marker panel (pseudo-label argmax → ARI vs the
candidate column), then pass both to `_select_best_domain_col(..., col_marker_agreement=...,
tissue_type=...)`. Selection rule per the verdict:
- **Outcome A (clean win):** marker-agreement is primary, PAS tiebreaker.
- **Outcome B (gated, current preview):** use marker-agreement ONLY when (i) a confident tissue
  marker panel exists AND (ii) K matches expected cortical layering (the K=5 sample-2 case, where
  the 6-layer panel over-covers, must fall back to PAS). Else PAS.
- Marker panel comes from the LLM agent per tissue — never from GT labels.

## Test patterns to mirror (`tests/test_runner_template_multirestart.py`)
Asserts templates contain `_compute_pas`, `SDD_RESTART:`, `SDD_SELECTED:`, `_sdd_best`,
`SPATIAL_EXPLORER_GRAPHST_SEEDS`, `adata.copy()`; and **ban** `original_domain`, `adjusted_rand`,
`ARI` (no GT leakage). New tests must keep the leakage ban and assert the marker-agreement path
is gated (no marker panel / wrong K → PAS unchanged).

## Leakage guardrails (must hold)
Marker panel = literature genes only (never GT). Selection reads only observable data (coords,
expression, markers). Keep the `original_domain` / `adjusted_rand` / `ARI` ban in all templates.
