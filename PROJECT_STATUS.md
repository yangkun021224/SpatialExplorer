# PROJECT_STATUS — SpatialExplorer

> **Positioning (updated 2026-05-30):** SpatialExplorer is an **autonomous multi-platform spatial-transcriptomics analysis agent** (Visium / Xenium / Stereo-seq) — input platform data, auto-select tools, output an analysis report. The success bar is **competitive with an average/typical tool**, demonstrating autonomous-analysis capability — **NOT** beating SOTA / published-paper numbers. Older "beat all baselines / Nature Methods headline ARI" language throughout this file is historical context; the live goal is multi-platform breadth + autonomy. **P1 three-platform end-to-end validation and P1.1 Xenium/MOSTA small-baseline comparison are complete**; immediate next work is planner/tool-selection cleanup for very large SDD runs. Independent of `/mnt/f/MetricImprover`.

**Tag**: `milestone-dlpfc-0.54` @ `eb5d656`
**Latest code stabilization** (2026-05-30): `cd144ee` — direct execution + honest metrics stabilization; `73b7eba` — verified Novae local override for large SDD runs. Code/data baseline before cleanup commits: `e0dc5c4` — 4 new SDD tools integrated (ADEPT/BASS/Spatial-MGCN/SPACEL), 5 new datasets registered (Xenium MS1/2/3 + MOSTA E11.5/E12.5), Xenium GT upgraded to Salas Allen Brain Atlas P56.
**Target venue**: Nature Methods (historical aim — current positioning prioritizes multi-platform breadth over headline metric; see positioning note above)
**Status**: production pipeline stable. P1 representative runs are clean on all three platforms: DLPFC 151673 ARI **0.6465**, Xenium MS1 ARI **0.1989**, MOSTA E11.5 ARI **0.3251**. P1.1 small baselines show the next tool-selection target clearly: Xenium MS1 BANKSY **0.6123** vs agent Novae **0.1989**; MOSTA E11.5 ADEPT **0.4296** and SPACEL **0.4090** vs agent Novae **0.3251**. DLPFC seeded bless golden remains **0.5240** (replay strict-pass × 3). **139-tool baselines apparatus** (21 spatial_domain_detection, 4 newly integrated 2026-05-29 with smoke-verified ARI). 17-slice FINAL dataset roster + supplementary legacy.

For a concise Chinese live snapshot and next plan: `docs/CURRENT_PROJECT_STATUS.md`. For workflow / first-read / soft guardrails: `HANDOFF.md`. For Claude Code rules: `CLAUDE.md`. For authoritative dataset+baseline matrix: `SpatialExplorer_FINAL_Datasets_and_Baselines.md`.

---

## 1. What the system does

Autonomous multi-platform spatial-transcriptomics analysis agent. Given a supported Visium / Xenium / Stereo-seq dataset, it produces a complete Jupyter notebook + `result.json` with per-column ARI/NMI. Six LLM-mediated agents coordinate plan debate, code generation, replan, and cross-modal validation. No human in the loop.

**Current benchmarks (single-provider `claude-sonnet-4-6` via the `.env.local` proxy, currently `https://9527code.com`)**:

| Dataset | ARI | NMI | Best column | Output |
|---|---|---|---|---|
| DLPFC 151673 P1 (7 layers) | **0.6465** | 0.7445 | `graphst_domains` | `outputs/p1_three_platform_20260530/dlpfc_151673/` |
| Xenium MS1 P1 (17 regions) | **0.1989** | 0.3717 | `novae_domains_17` / `novae_domains` | `outputs/p1_three_platform_20260530/xenium_v1_mouse_brain_section_1_novae_override/` |
| MOSTA E11.5 P1 (19 organs) | **0.3251** | 0.4180 | `novae_domains_19` / `novae_domains` | `outputs/p1_three_platform_20260530/mosta_e11_5_novae_override/` |
| DLPFC 151673 (7 layers) | **0.5356** | 0.6445 | `graphst_domains` (n=7) | `dlpfc_20260423_232808/` |
| Mouse Brain (15 classes) | **0.7946** | 0.8223 | `spatial_leiden_novae_fallback` | `mouse_brain_20260420_104351/` |
| Breast Cancer | N/A (no GT) | — | `novae_domains` | `breast_cancer_20260420_104412/` |

The P1 runs used `--max-steps 1 --fast-mode --direct-mode --tool-selection-mode hybrid`; each completed one SDD step with zero failed steps and no column-persistence warnings. Same-commit historical DLPFC re-run variance was **0.40–0.55**; the verified GraphST local override produced the stronger P1 DLPFC result above, while verified Novae zero-shot avoided long LLM-generated BANKSY+Novae code on large Xenium/Stereo-seq datasets.

**P1.1 small-baseline comparison** (`outputs/p1_1_small_baselines_20260530/`; all new runs used `--no-h5ad`):

| Dataset | Agent P1 ARI/NMI | Completed baseline references | Excluded / failed records |
|---|---:|---|---|
| Xenium MS1 | **0.1989 / 0.3717** (`novae_domains`) | BANKSY **0.6123 / 0.7367** (1226.6s); Novae **0.2218 / 0.3734** (166.8s) | GraphST gated (`n_obs=162033 > max_spots=25000`); STAGATE gated (`>20000`); SPACEL load failed (`openai` missing) |
| MOSTA E11.5 | **0.3251 / 0.4180** (`novae_domains`) | ADEPT **0.4296 / 0.6239** (1927.3s); SPACEL **0.4090 / 0.6251** (82.6s); Novae **0.2560 / 0.4141** (703.4s) | GraphST gated (`n_obs=30124 > max_spots=25000`); STAGATE gated (`>20000`); full-gene BANKSY stopped for memory risk before result |

Novae fairness note: both agent P1 and baseline Novae attempted the mouse checkpoint first, but the local host only had cached `MICS-Lab/novae-human-0`; network access to fetch `MICS-Lab/novae-mouse-0` failed, so all reported Novae numbers here used the same cached human fallback checkpoint.

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│ run_agent.py::main                                                   │
│   ├─ _apply_api_config()                → materialize FLASHAPI_* → ANTHROPIC_*
│   ├─ _load_data(dataset, clean_obs=True) → adata, summary, gt_col
│   ├─ _ensure_visium_hires_in_uns?        (Visium adata loaded via sc.read_h5ad
│   │                                        may have empty uns['spatial']; phase 6 candidate)
│   ├─ DataScoutAgent.scout(...)           → DataScoutReport (profile + topology + tool_recommendations)
│   │                                        saved to outputs/<run>/scout_report.json
│   └─ Orchestrator.run(scout_report, morphology_summary)
└─────────────────────────────────────────────────────────────────────┘
                                 ↓
┌─────────────────────────────────────────────────────────────────────┐
│ Orchestrator.run                                                     │
│                                                                      │
│  ① _debate_plan()  ≤3 rounds                                         │
│      PlannerAgent.generate_plan_llm(scout_report, morphology_summary)│
│         └─ _build_scout_context_section injects scout markdown       │
│      AnalystAgent.review_plan(plan) → scores + verdict               │
│         └─ Python override: min≥7 AND mean≥8 → approved              │
│      ModeratorAgent.score_round(plan, review, scout, round)          │
│         └─ rubric: tool_align(0-3) + coverage(0-3)                   │
│                  + risk(0-2) + logic(0-2) → total ∈ [0,10]           │
│         └─ total ≥ 9.0 → early_stop                                  │
│            total ≤ 4.0 → force_revise                                │
│            else       → continue_debate                              │
│      if rejected: PlannerAgent.revise_plan_llm(feedback)             │
│                                                                      │
│  ② step loop                                                         │
│      for step in plan.steps:                                         │
│         AnalystAgent.execute_step_direct(step, past, domain_ctx)     │
│            └─ _build_direct_prompt assembles:                        │
│               · skill template markdown                              │
│               · tool_card_full for top 1-3 recommended tools         │
│               · ADATA / plotting / persistence rules                 │
│               · NAMING HONESTY rule (no leiden-as-STAGATE)           │
│               · optional KNN refinement block                        │
│            └─ single LLM call → code                                 │
│            └─ Python-level regex: replace n_clusters_target = ?      │
│               with scout's ground_truth_n_classes                    │
│            └─ persistent Jupyter kernel:                             │
│               setup → _ORIGINAL_COLS snapshot → user code → safety   │
│               write_h5ad → up to max_fix_attempts retries            │
│         column_normalizer.normalize_domain_columns()                 │
│            └─ rename <tool>_labels / _clusters → <tool>_domains      │
│            └─ on parallel step: abstain (don't pick a primary)       │
│         tool_fidelity.detect_silent_failures()                       │
│            └─ retry Analyst with error hint if leiden-fallback       │
│               silently replaced a declared tool (≤ N attempts)       │
│         InterpreterAgent.interpret_results(findings)                 │
│         if step.skill_category ∈ _VLM_SKILL_CATEGORIES:              │
│             VLMInterpreter.interpret_figures(new_pngs)               │
│                → [VLM_SUMMARY/OBSERVATIONS/CONSISTENCY/CONFIDENCE]   │
│         KnowledgeValidator.validate_findings(findings, step.goal)    │
│            → [CONFIRMED] / [EVIDENCE_MISSING] / [NOT_RUN]            │
│         sr.consistency_issues = _check_plan_execution_consistency()  │
│         if _should_inject_fix_step(sr) and fix_count < 2             │
│            and not step.is_fix_step:                                 │
│             fix = PlannerAgent.inject_fix_step(failed_step, reason)  │
│             if fix: plan.insert(idx+1, fix);                         │
│                     report.replan_events.append({...})               │
│                                                                      │
│  ③ finalize                                                          │
│      NotebookBuilder.build() → main_notebook.ipynb (embedded PNGs)   │
│      _scan_agent_columns + _find_accuracy() → ARI/NMI per column     │
│      report.to_dict() → result.json                                  │
└─────────────────────────────────────────────────────────────────────┘
```

Never-raise contracts: `VLMInterpreter.interpret_figures` / `ModeratorAgent.score_round` / `PlannerAgent.inject_fix_step` / `tissue_aware.get_morphology_summary` all return safe defaults on any failure. The main pipeline never blocks on them.

`--no-scout` disables `DataScoutAgent` and falls back to LLM-only tool selection (Phase 2 behaviour, useful for debugging).

---

## 3. File structure

### `run_agent.py` (CLI entry)
- `DATASETS` dict — per-dataset loader config (h5ad path, tissue context, paper summary, ground truth column, layer map)
- `_DATASET_PLATFORM` + `_resolve_data_path` — WSL2-compatible path resolution (`data/datasets/<platform>/<name>/`)
- `_load_data(dataset, clean_obs)` — loads adata, injects ground truth, drops residual obs columns, builds adata_summary
- `_apply_api_config` — materializes `FLASHAPI_*` → `ANTHROPIC_*` at startup

### `src/spatial_explorer/agents/` (13 files, ~5000 LOC)

| File | Role |
|---|---|
| `orchestrator.py` (1408 LOC) | Pipeline coordinator. `run()`, `_debate_plan()`, step loop, replan branch, report building |
| `planner_agent.py` (790 LOC) | `generate_plan_llm`, `revise_plan_llm`, `inject_fix_step`. System prompt includes parallel-tool rule |
| `analyst_agent.py` (938 LOC) | `execute_step_direct`, `review_plan`, `_build_direct_prompt`, `_format_tool_card_full` |
| `moderator_agent.py` (303 LOC) | `score_round` with 4-metric rubric; injects DATA CONTEXT section |
| `vlm_interpreter.py` (280 LOC) | `interpret_figures` + `VisualEvidence` dataclass |
| `interpreter_agent.py` (226 LOC) | Text-findings interpreter |
| `knowledge_validator.py` (166 LOC) | Evidence-grounding check; outputs `[CONFIRMED]`/`[EVIDENCE_MISSING]` |
| `column_normalizer.py` (317 LOC) | `normalize_domain_columns`: rename `<tool>_labels` → `<tool>_domains`; parallel-step abstain |
| `column_naming.py` (19 LOC) | `AGENT_COLUMN_TOKENS` frozenset — single source of tool-name tokens |
| `tool_fidelity.py` (235 LOC) | `detect_silent_failures`, `format_retry_hint` — catches `<tool>_domains` = leiden clone |
| `notebook_builder.py` (182 LOC) | Assembles `main_notebook.ipynb` with embedded figures |
| `llm_utils.py` (122 LOC) | `_completion_with_retry`, `llm_call`, `llm_call_json` |

### `src/spatial_explorer/data_scout/`

| File | Role |
|---|---|
| `data_profile.py` | 23-field dataclass (n_obs, sparsity, Moran's I, platform guess, species, ...) |
| `data_profiler.py` | `DataProfiler.profile(adata)` — ground truth or data-feature derived |
| `topology_classifier.py` | LLM classifier: `layered / discrete_patches / mixed / uniform / other`; accepts `morphology_summary=None` |
| `scout_report.py` | `DataScoutReport` dataclass + `save_json` + `morphology_summary` field |
| `data_scout_agent.py` | `DataScoutAgent.scout(...)` — orchestrates profile → topology → tool_match |
| `topology_result.py`, `tool_match.py` | Helpers |

### `src/spatial_explorer/tissue_aware/`

| File | Role |
|---|---|
| `summary.py` | `get_morphology_summary(adata, ...)` — never-raise entry for H&E summaries |
| `morphology_analyzer.py` | `TissueMorphologyAnalyzer.analyze_tissue(he_image_path, ...)` — VLM call |
| `image_accessors/base.py` | `HEImageAccessor` ABC |
| `image_accessors/visium.py` | `VisiumAccessor` — reads `uns['spatial'][lib_id]['images']['hires']` |
| `image_accessors/__init__.py` | Registry-based `extract_he_png` router |
| `spatial_planner.py`, `spatial_validator.py`, `region_mapper.py`, `utils.py` | Helper modules |

### `src/spatial_explorer/tool_registry/`

| File | Role |
|---|---|
| `tools.json` | ~200 WSL2 linux-verified tool entries. Key fields: `id, name, tier, trigger_conditions, anti_conditions, code_template, code_template_notes, alternatives` |
| `tool_selector.py` | `ToolSelector.select_tools(task, mode="hybrid", top_k)` — rule first, LLM supplement |
| `tool_match.py` | `match_by_data_features(profile, topology)` + tie-breakers |
| `verified_tools*.json` | Archive snapshots of verification runs |

### `src/spatial_explorer/skills/`

| File | Role |
|---|---|
| `templates/spatial_domain_detection.md` | Primary ARI-driving skill: parallel tools, `_leiden_fallback` contract |
| `templates/deconvolution.md` | `dominant_cell_type` contract + DLPFC layer markers |
| `templates/*.md` (18 more) | One per skill category (SVG, cell type, niche, trajectory, ...) |

### `src/spatial_explorer/prompts/`
`.txt` templates loaded via `open().read().format(...)`. Key files: `moderator.txt`, `vlm_interpreter.txt`, `inject_fix_step.txt`, `coding_guidelines.txt`, `coding_system_prompt.txt`, `DeepResearch_Analyses.txt`.

### `src/spatial_explorer/benchmark/`
Offline evaluation harness: `extract_agent_analyses.py`, `run_agent_text_mode.py`, `run_base_llm.py`, `run_llm_judge.py`, `metrics.py`. Used for ablations and paper tables.

### `src/spatial_explorer/bridges/`
`r_tools/common.py` — subprocess wrapper for R tools. `python_tools/` — shims for `celloracle`, `mesmer`, `scenicplus` that isolate heavy imports.

### `src/spatial_explorer/config.py` + `config/runtime.yaml`
Single-source thresholds. `CONFIG.retry.max_fix_steps_per_run`, `CONFIG.moderator.vlm_conflict_min_confidence`, `CONFIG.fidelity.detect_silent_tool_failure`. Class-level hardcoded constants in `orchestrator.py` remain as fallbacks.

### `vendored/cellvoyager/` (do not modify)
Forked CellVoyager with three patched files:
| File | Patch |
|---|---|
| `agent.py` | tissue-aware params + `_run_multiscale()` / `_run_flat()` dual path |
| `hypothesis.py` | morphology context injection + `spatial_context` param |
| `execution/legacy.py` | `_LiteLLMClientShim` + `_fix_json_placeholders` + `_extract_json` + 5× retry + `%matplotlib inline` |

### `tests/` (17 unit + 4 integration)
All mock the LLM. Unit tests (`tests/test_*.py`) don't read `tools.json`. Integration tests (`tests/integration/`) use the real `ToolSelector` + `nbformat` + synthetic adata fixture. `test_orchestrator_real.py` is an end-to-end harness invoked directly with `pytest` (or `python -m pytest tests/test_orchestrator_real.py -v`) inside the WSL venv — historically described as "PowerShell e2e harness" but that's stale; run it from WSL like everything else.

### Output layout
```
outputs/<dataset>_<timestamp>/
  main_notebook.ipynb, result.json, run_log.txt, scout_report.json
  data/adata_cache.h5ad
  sub_notebooks/stepN_*.ipynb
  figures/*.png, csv/*.csv
```

---

## 4. Key modules — detail

### 4.1 `DataScoutAgent`

Runs **before** the LLM debate. Three stages:

1. **Profile** — `DataProfiler.profile(adata)` → `DataProfile` (23 fields including top genes by Moran's I, sparsity percentiles, platform guess, species guess)
2. **Topology** — `TopologyClassifier.classify(profile, morphology_summary=None)` → `TopologyResult` (label + confidence + reasoning). If `morphology_summary` is provided, a `## Histology Observation` section is injected into the LLM prompt.
3. **Tool match** — `ToolSelector.match_by_data_features(profile, topology)` → top-5 tools per category (default `spatial_domain_detection`)

`top_k_per_category=5` (bumped from 3 in `milestone-dlpfc-0.54`). DLPFC scout output:
```
topology: layered (high confidence)
spatial_domain_detection:
  #1 GraphST   score=7.00
  #2 Novae     score=7.00
  #3 SpaGCN    score=7.00
  #4 STAGATE   score=7.00
  #5 BANKSY    score=5.80
```

### 4.2 Planner-Analyst-Moderator debate

- Max 3 rounds; commonly early-stops at Round 1 when analyst approves
- **Moderator rubric** (`moderator.txt`):
  | Axis | Range | What it checks |
  |---|:---:|---|
  | `tool_alignment_with_scout` | 0–3 | did plan pick scout-recommended tools |
  | `step_coverage` | 0–3 | does plan cover the user goal |
  | `risk_mitigation` | 0–2 | does plan avoid tool `anti_conditions` |
  | `scientific_logic` | 0–2 | step ordering + dependency sanity |
- **Analyst Python override**: `min_score ≥ 7 AND mean ≥ 8 → approved`. Recomputed even if LLM self-verdict disagrees.
- **Parallel-tool rule** (in Planner system prompt): when scout's top-2 or top-3 scores are within 0.5 of each other, the planner must list **all of them** in `selected_tools` and the step runs them in parallel. ARI on each produced column selects the winner downstream.

### 4.3 `AnalystAgent.execute_step_direct`

Single LLM call → Python code → Jupyter kernel. Prompt assembled in `_build_direct_prompt`:

1. Step metadata (name, goal, skill category, suggested tools)
2. Tool-knowledge section: top 1–3 tools get `_format_tool_card_full` (trigger/anti/template/notes); tools 4–8 get brief cards
3. Strict requirements (output column contract, `adata.write_h5ad(ADATA_PATH)` mandatory)
4. ADATA API constraints (avoid `adata[:, idx].X[:, 0]`, use `adata.obs.loc[mask, col]`, etc.)
5. Scanpy + squidpy API warnings (version-specific)
6. NAMING HONESTY rule — `<tool>_domains` only when the tool actually ran, else `_leiden_fallback`
7. Optional: KNN refinement block for `spatial_domain_detection` / `cell_type_annotation` / `niche_analysis`
8. VISIUM spot size + p-value handling rules
9. Upstream context: obs columns produced by prior steps; "best" column for groupby
10. Skill guidance (from `skills/templates/<skill>.md`) + past-step findings (last 15 lines)

Kernel sequence: setup cell → `_ORIGINAL_COLS = set(adata.obs.columns)` → user code → safety-net `write_h5ad`. `executor.max_fix_attempts` retries on kernel errors; `tool_fidelity.detect_silent_failures` wraps the whole thing and re-invokes with error context if it detects `<tool>_domains` is a clone of a leiden-fallback column.

**Deterministic n_clusters injection**: after code gen, a Python regex replaces the first occurrence of `n_clusters_target = <int>` / `n_clusters = <int>` with `domain_context["n_classes"]` (ground-truth-derived). Prompt also tells the LLM but the regex guarantees compliance.

### 4.4 Replan (`[FIX]` step injection)

- `_should_inject_fix_step(sr)` returns True if `sr.status == "failed"` OR `sr.consistency_issues` non-empty
- `_fix_reason_from_result(sr)` formats the reason string (`step raised: ...` / `consistency: ...` / `vlm_conflict: ...`)
- `PlannerAgent.inject_fix_step(failed_step, reason, findings, remaining_plan, scout_report)` → `AnalysisStep | None`
- Fix step gets `is_fix_step=True`, `[FIX]` name prefix, inserted at `idx+1`
- **Limits**: `MAX_FIX_STEPS_PER_RUN=2` total, fix steps themselves don't trigger further fixes (recursion guard)
- **Audit**: each injection appended to `report.replan_events[]` which is serialized to `result.json`

### 4.5 Column normalization & tool fidelity

- `column_normalizer.normalize_domain_columns(h5ad_path, step, expected_n_classes, existing_columns)`:
  - Single-tool step: rename `<tool>_labels` / `<tool>_clusters` → canonical `<tool>_domains`
  - Parallel-tool step (detected via `step.scale_name`): abstain — don't pick a primary
  - Rely on `AGENT_COLUMN_TOKENS` frozenset from `column_naming.py`
- `tool_fidelity.detect_silent_failures(h5ad, tools, findings, detect_shadow_copies=True)`:
  - Returns list of tools whose output column is byte-identical to a `*_leiden_fallback` column
  - Driven by `CONFIG.fidelity` and `CONFIG.retry.tool_call_max_attempts`

### 4.6 Never-raise contracts

| Component | Failure default |
|---|---|
| `VLMInterpreter.interpret_figures` | Empty `VisualEvidence` (UNCLEAR verdict, confidence=None) |
| `ModeratorAgent.score_round` | `{verdict: "continue_debate", error: "..."}` |
| `PlannerAgent.inject_fix_step` | `None` (replan silently skipped) |
| `tissue_aware.get_morphology_summary` | `None` (no `## Histology Observation` section) |

This is the project's robustness backbone. Nothing decorative — without these the pipeline's 100% success-rate on e2e regressions would not hold.

---

## 5. Stable modules (soft guardrails)

Prefer to leave these alone. Change them only with a stated reason and a plan to validate.

**ARI-critical (changing these caused measurable drops)**
- `planner_agent.py` scout top-2/3 within 0.5 → parallel rule
- `data_scout_agent.py` `top_k_per_category=5`
- `skills/templates/spatial_domain_detection.md` `<tool>_leiden_fallback` contract
- `skills/templates/deconvolution.md` `dominant_cell_type` contract
- `tool_fidelity.py` silent-failure detection + retry loop
- `tools.json` — adding tools is fine, deleting is not; changing a `code_template` requires a regression note in the commit message

**Pipeline-critical (changing these breaks the flow)**
- `orchestrator.py::run` lifecycle + kernel start/stop
- `analyst_agent.execute_step_direct` cell sequence (setup → snapshot → user code → persist)
- `_completion_with_retry` 2× retry policy in `llm_utils.py`
- Never-raise contracts on VLM / Moderator / inject_fix_step / morphology

**Defaults (change deliberately)**
- `MAX_FIX_STEPS_PER_RUN = 2`
- `MODERATOR_EARLY_STOP_THRESHOLD = 9.0`, `MODERATOR_FORCE_REVISE_THRESHOLD = 4.0`
- `VLM_CONFLICT_CONFIDENCE_THRESHOLD = 0.70`, `MAX_VLM_TRIGGERED_REPLANS_PER_RUN = 1`
- `_VLM_SKILL_CATEGORIES` whitelist
- `CONFIG.retry.*` / `CONFIG.moderator.*` in `config/runtime.yaml` — single source; class-level constants in code are fallbacks

---

## 6. Known tech debt

**D17 — DLPFC ARI plateau**
Published GraphST paper benchmark is 0.66 on DLPFC; the milestone is 0.5356. Probable floor: random seed variance in STAGATE / GraphST training. Phase 6 candidate: hard-seed `torch.manual_seed(0) + np.random.seed(0) + sc.settings.seed = 0` at the top of every `spatial_domain_detection` step, then re-run ×5 to characterize the distribution.

**D22 — BANKSY code-template fidelity**
Despite the `banksy_domains` naming contract, mouse_brain BANKSY runs still end up with `banksy_labels` and the `_leiden_fallback` rescue lifts ARI by compensating. Phase 6 candidate: tighten the analyst prompt's NAMING HONESTY rule + add a post-step assertion that fails the step if `banksy_domains` isn't present after a BANKSY call.

**D24 — Novae API drift**
`novae.assign_domains(num_workers=...)` was renamed upstream. Breast cancer run triggers a TypeError and falls back to leiden; normalizer catches it and produces `novae_domains`, but the real Novae path isn't being exercised.

**Morphology on DLPFC**
DLPFC `.h5` loaded via `sc.read_h5ad` leaves `uns['spatial']` empty, so `VisiumAccessor.can_handle` returns False and `get_morphology_summary` returns None. `topology.reasoning` still identifies "layered" from text cues alone. Injecting `hires` from the sibling `spatial/` dir is a Phase 6 candidate.

**Parallel-step outcome voting**
When the planner spawns GraphST + STAGATE + Novae in parallel, we rely on the post-hoc ARI scan to pick the best. On datasets without ground truth (breast_cancer), there's no way to pick — `_find_accuracy` just lists all candidates. Phase 6 candidate: proxy metric (silhouette, Moran's I on the labels, internal consistency with scout's top genes).

**Plan-stability variance**
Analyst Round 1 score=8 with one criterion=6 → rejected → Planner revises → drops a parallel tool → ARI drops. Observed on dlpfc_20260424_065111 (ARI 0.31 on the same code that produced 0.54 at 232808). Candidate: widen override to `min≥6 AND mean≥8` or freeze the parallel-tool list across revisions.

---

## 7. Running

### Typical (WSL Linux — Claude Code runs this itself via `Bash`)
```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg
PY=/home/indulge/envs/spatial-explorer/bin/python

# back-compat default run
$PY -u run_agent.py --dataset dlpfc         --max-steps 4 --fast-mode --direct-mode
$PY -u run_agent.py --dataset mouse_brain   --max-steps 4 --fast-mode --direct-mode
$PY -u run_agent.py --dataset breast_cancer --max-steps 4 --fast-mode --direct-mode

# reproducibility subcommands (Stage 1–8 of the enchanted-sleeping-orbit plan)
$PY -u run_agent.py bless   --dataset dlpfc --k 4
$PY -u run_agent.py replay  --dataset dlpfc --strict
$PY -u run_agent.py eval    --dataset dlpfc --k 30
```

Parallel datasets: launch each as a `Bash` background task (`run_in_background=true`). Per-process Jupyter kernels isolate state; only GPU is shared, so cap at `K_by_gpu` (≈ 2 on a 24 GB 4090 for DLPFC, more for lighter datasets).

### Tests
```bash
# Unit only
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:vendored \
  /home/indulge/envs/spatial-explorer/bin/python -m pytest tests/ -m "not integration" -v

# Full (unit + integration)
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:vendored \
  /home/indulge/envs/spatial-explorer/bin/python -m pytest tests/ -v
```

### Scout-only (debug)
```bash
$PY -u run_agent.py --dataset dlpfc --no-scout --max-steps 4 --fast-mode --direct-mode
# disables DataScoutAgent; planner falls back to LLM-only tool selection
```

> **Windows-side execution is forbidden.** No PowerShell, no cmd, no Windows Python. WSL Linux only, `/mnt/f/...` paths, colon `PYTHONPATH=src:vendored`.

---

## 8. API configuration

Single provider: `claude-sonnet-4-6` via the proxy configured in `.env.local`. The exact proxy host has rotated more than once — check `ANTHROPIC_BASE_URL` in the live `.env.local` for the current target, never hard-code a provider name. GPT-5 / dual-provider removed 2026-04-20.

**`.env.local`** (git-ignored) supports either form:

```bash
# Option A: prefixed (materialized to ANTHROPIC_* by _apply_api_config)
FLASHAPI_BASE_URL=<proxy_base_url>
FLASHAPI_AUTH_TOKEN=sk-...
FLASHAPI_MODEL=claude-sonnet-4-6

# Option B: flat (used as-is — current canonical form)
ANTHROPIC_BASE_URL=<proxy_base_url>
ANTHROPIC_AUTH_TOKEN=sk-...
ANTHROPIC_MODEL=claude-sonnet-4-6
```

`ANTHROPIC_AUTH_TOKEN` is also aliased to `ANTHROPIC_API_KEY` at multiple startup points. Parent-shell `ANTHROPIC_MODEL` overrides `.env.local` (it uses `load_dotenv(override=True)`) — clear it first if you switch models. **Never** edit `~/.bashrc` or `~/.claude/` SECRETS; only `.env.local` in this repo (the Claude Code CLI account is billed separately from the project proxy).

---

## 9. Workflow (post-2026-05)

- **Claude Code** (this WSL session): edits code, **runs** scripts itself via the `Bash` tool (foreground for quick checks, `run_in_background=true` for long runs / parallel datasets), reads artifacts (`run_log.txt`, `result.json`, `main_notebook.ipynb`), and `git commit`s. Reports include `git diff --stat` + commit hash. Slow downloads > 2 min: surface URL + target path to the user instead of waiting.
- **User**: supervises, sets priorities, may take over individual runs by saying "我自己跑". Default is now "Claude runs it."

All Claude Code commits follow `<type>(<scope>): <description>`.

---

## 10. Tag history

| Tag | Commit | Date | Headline |
|---|---|---|---|
| (untagged) bless v3 | `29a2a0a` | 2026-05-22 | Seeded golden DLPFC ARI 0.5240 / NMI 0.6189, replay strict-pass × 3 |
| `milestone-dlpfc-0.54` | `eb5d656` | 2026-04-23 | DLPFC ARI 0.5356 — parallel-tool strategy + registry expansion |
| `phase5.x-complete` | `7e9bb5a` | 2026-04-20 | Architecture-ready (accessor protocol, integration test layer, AGENT_COLUMN_TOKENS) |
| `phase5-regression-2026-04-20` | `7dd215d` | 2026-04-20 | Mouse Brain 0.7946 / DLPFC 0.4425 baseline |
| `phase5-complete` | `7850247` | 2026-04-19 | Phase 5 main merge (6 design-debt fixes) |
| `phase4-complete` | `97458d5` | 2026-04-18 | VLM + Moderator + morphology + replan (DLPFC 0.3545, Mouse Brain 0.4922) |
| `phase3-complete` | `309d0bb` | 2026-04-17 | DataScoutAgent → Planner consumption |
| `phase2-complete` | `8280d3b` | 2026-04-16 | 108-tool registry, STAGATE→BANKSY auto-switch |
| `phase1-complete` | `5695c89` | 2026-04-15 | Direct mode + tool-card injection (Mouse Brain 0.677→0.7197) |

---

## 11. Reproducibility architecture

Implemented 2026-05-21 (8 stages in `~/.claude/plans/enchanted-sleeping-orbit.md`). Lives at `src/spatial_explorer/reproducibility/`.

### 11.1 Subcommands
```bash
$PY -u run_agent.py bless   --dataset dlpfc --k 4    # K parallel candidates → outputs/golden/<ds>/
$PY -u run_agent.py replay  --dataset dlpfc --strict # nbclient bit-exact replay
$PY -u run_agent.py eval    --dataset dlpfc --k 30   # distribution sweep, resumable
```

### 11.2 Pre-registered scoring formula

```
score = 0.50·ARI
      + 0.20·NMI
      + 0.15·real_tool_ratio    (delivered canonical <tool>_domains / selected real tools)
      + 0.10·(1 − min(fix_count, 9) / 9)
      + 0.05·step_completion    (completed_steps / total_steps)
```

Weights pinned in `CONFIG.reproducibility` (k_bless=4, k_eval=30, weights above, golden_max_age_days=180). Override via env vars `SE_K_BLESS / SE_K_EVAL / SE_MAX_PARALLEL / SE_GPU_MEM_PER_RUN / SE_RAM_PER_RUN / SE_GOLDEN_MAX_AGE_DAYS`.

### 11.3 Six-dimensional replay gate

`reproducibility/replay.py::gate_check(golden_meta, current_h5ad, current_args, golden_max_age_days)` → halts on any failure:

| Gate | Trigger |
|---|---|
| data_sha256 | adata h5ad SHA256 mismatch |
| key_packages | 17 tracked packages (scanpy/anndata/torch/litellm/GraphST/STAGATE/novae/celltypist/…) version mismatch |
| python_minor | major.minor mismatch |
| cli_args | gating args (dataset/max_steps/fast_mode/direct_mode/tool_selection_mode/clean_obs/platform/no_scout) mismatch |
| age_days | exceeds `golden_max_age_days` (default 180) |
| prior_failures | unresolved entries in `replay_history` |

`--strict` halts on any failure; `--allow-regenerate` invokes Repair Agent.

### 11.4 Repair Agent — three-layer defense

`reproducibility/repair_agent.py::repair_notebook(failing_cell_index, error, traceback, ...)`:

- **L1 (Prompt)** `prompts/repair_agent.txt` — 5 allowed categories: `path_fix / deprecated_api / env_var / device_fallback / import_path`; 4 forbidden: real-tool removal, algorithm substitution, protected-kwarg changes, cell deletion
- **L2 (AST whitelist)** `reproducibility/ast_diff.py::validate_diff(old, new)` — parses AST, guards `REAL_TOOL_TOKENS = {graphst, stagate, banksy, novae, spagcn, bayesspace}` imports/calls and `PROTECTED_KWARGS = {n_clusters, n_top_genes, n_pcs, n_neighbors, resolution}` literals
- **L3 (Reviewer LLM)** `prompts/repair_reviewer.txt` — independent LLM reviews (error, old, new, AST signals), returns `{verdict: approve|reject, reason: ...}`

All three must approve; any reject → patch not applied. 35/35 tests pass.

### 11.5 Adaptive parallelism

`reproducibility/bless.py::compute_adaptive_parallelism(k_target, gpu_mem_per_run_gb, ram_per_run_gb, max_parallel)`:

```
K_actual = max(1, min(K_target, K_by_gpu, K_by_ram, max_parallel))
```

- `K_by_gpu = free_gpu_gb // gpu_mem_per_run_gb` (default 6 GB/run via `nvidia-smi`)
- `K_by_ram = free_ram_gb // ram_per_run_gb` (default 10 GB/run via `psutil`)

24 GB RTX 4090 typically yields K=2-3 for DLPFC.

### 11.6 Deterministic seed injection

`agents/notebook_builder.py::add_setup_cell(data_path, seed=42)` writes the FIRST cell of every generated notebook with:

```python
import os
os.environ.setdefault('PYTHONHASHSEED', '42')
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
import random; random.seed(42)
import numpy as np; np.random.seed(42)
import torch; torch.manual_seed(42); torch.cuda.manual_seed_all(42)
torch.backends.cudnn.deterministic = True
torch.backends.cudnn.benchmark = False
torch.use_deterministic_algorithms(True, warn_only=True)
adata = sc.read_h5ad(r'<data_path>')
```

`analyst_agent.py::_build_direct_prompt` adds DETERMINISTIC SEED REQUIREMENT enforcing literal `42` in every seed kwarg across scanpy / sklearn / GraphST / STAGATE_pyG / Banksy_py / TensorFlow.

GraphST is bit-exact across runs. STAGATE / BANKSY drift slightly (PyG scatter + CUDA atomic non-determinism) — accepted as K_eval=30 distribution rather than fought.

### 11.7 161/161 reproducibility tests passing

| File | Tests | Covers |
|---|---:|---|
| `tests/test_scoring.py` | 16 | scoring weights, ranking, defensive defaults |
| `tests/test_bless.py` | 16 | adaptive parallelism, serialize args, score candidates, golden meta |
| `tests/test_replay.py` | 23 | 6-dim gate, nbclient exec, replay_history |
| `tests/test_ast_diff.py` | 25 | L2 whitelist; allowed/forbidden categories |
| `tests/test_repair_agent.py` | 10 | L1+L2+L3 three-layer happy/sad paths |
| `tests/test_eval_harness.py` | 16 | CSV append, state checkpoint, summary stats |
| `tests/test_config.py` | 10 | ReproducibilityConfig load, env overrides |
| `tests/test_tool_fidelity.py` | 14 | hard gate validator, canonical/fallback detection |
| `tests/test_consistency_issues_preserved.py` | 5 | regression for G2 (`.extend()` vs `=`) |
| Other | 26 | column normalizer, prompt injection, naming, GT injection, platform gating |

---

## 12. Baselines apparatus (`baselines/`)

Separate **139-tool** reproducibility stack providing **average/typical-tool reference numbers** for comparison — independent of `src/spatial_explorer/`. (Role: show the agent is competitive with a typical tool, not beat SOTA.)

### 12.1 Tool registry

`src/spatial_explorer/tool_registry/tools.json` — **139 tools** across grouped install routes (135 → 139 after 2026-05-29 integration of ADEPT/BASS/Spatial-MGCN/SPACEL):

| Method | Count | Where |
|---|---:|---|
| `pip` | 52 | `main` image (spatial-explorer venv) |
| `R_bioconductor` / `R_cran` / `R_github` | 24 | `r_spatial` image |
| `api` (REST) | 31 | Not containerized; HTTP HEAD/GET |
| `vendored` | 6 | `main` image (PYTHONPATH-injected) + `mender` (vendored install) |
| `local_weights` | 9 | `main` image (volume-mounted from `tools/`, ~26 GB) |
| `isolated_uv_venv` | 3 | `celloracle` / `scenicplus` / `deepcell` images |
| `github` | 8 | `main` image |
| `binary` / `rust_cargo` | 2 | baysor (deferred opt-in) |
| conda-routed SDD additions | 4 | ADEPT / BASS / Spatial-MGCN / SPACEL via `legacy_pyg` / `r_spatial` |

Pruning history: 191 → 133 (removed 1 dup + 57 deprecated/cold) → 135 (restored nicheformer + spatialpca because they have first-class runners) → 139 (ADEPT/BASS/Spatial-MGCN/SPACEL). Backups: `tools.json.bak_pre_prune_191`, `tools.json.bak_pre_add_missing`.

### 12.2 11-image Docker architecture

```
baselines/docker/
├── Dockerfile.base          CUDA 12.1.1 + miniforge3 + TUNA apt + BFSU condarc
├── Dockerfile.main          spatial-explorer venv (uv pip install from main_requirements.txt 690 pkgs)
├── Dockerfile.cellcharter   py3.12 + scvi-tools
├── Dockerfile.modern_pyg    py3.10 + torch 2.1 + PyG 2.4 + cu121 (DeepST / SEDR / STAligner)
├── Dockerfile.legacy_pyg    py3.8 + torch 1.11 cu102 (CCST / conST / SpaceFlow — CPU forced on sm_89)
├── Dockerfile.mender        py3.9 CPU-only
├── Dockerfile.nicheformer   py3.10 + torch 2.5.1
├── Dockerfile.r_spatial     R 4.3 + Bioc 3.18 + libhdf5-dev + curl-shim for bioc cache
├── Dockerfile.celloracle    isolated env (existing ~/envs/celloracle_env spec)
├── Dockerfile.scenicplus    isolated env
└── Dockerfile.deepcell      isolated env (git+ install for deepcell-tf 0.12.10)
```

**Build status (2026-05-24)**: ✅ base + mender built. ⏳ Pending: r_spatial / main / nicheformer / legacy_pyg / cellcharter / modern_pyg / celloracle / scenicplus / deepcell. Known failures being fixed: celloracle (velocyto wheel), main (pyqt5-qt5 timeout), nicheformer (pyarrow source build), deepcell (yml fixed, needs restart).

### 12.3 6 conda envs (host-resident, used by Docker as conda env layer)

`/home/indulge/miniforge3/envs/`:
- `cellcharter_env` (py3.12 + scvi-tools + torchgmm + rpy2)
- `modern_pyg` (py3.10 + torch 2.1 + PyG 2.4)
- `legacy_pyg` (py3.8 + torch 1.11 + PyG 2.0)
- `mender_env` (py3.9, CPU only)
- `nicheformer_env` (py3.10 + torch 2.5.1)
- `r_spatial` (R 4.3 + Bioc 3.18 + 24 head packages installed via `r_spatial_postinstall.R`)

### 12.4 Smoke harness

- `scripts/smoke_test_all_tools.py` — connectivity check (retry×3 linear backoff): HTTP for APIs, `python -c "<import>"` for pip/github/vendored, `Rscript -e "library()"` for R, dir-existence for local_weights/binary, bridge module import + env-dir-exists for isolated
- `scripts/functional_smoke.py` — 26 top-tier tools run on toy 50-spot AnnData via subprocess (PROBE_HEADER seeds + load), captures last "OK" line; **26/26 PASS**
- `scripts/smoke_in_docker.sh` — runs the harness inside each image, writes `SMOKE_<image>.json`

**Host smoke baseline (2026-05-24)**: 108 PASS / 17 FAIL / 10 SKIP (17 FAIL are R head packages that need Docker's apt libs; 10 SKIP are geo-blocked APIs + deferred baysor + drift commot/cytospace/spatrack).

### 12.5 Independent baseline runners (21 SDD tools, no agent)

`scripts/run_baseline_unified.py` routes each tool to its env:

```python
TOOL_ROUTES = {
    # spatial-explorer venv
    "graphst": ("venv", "scripts/run_baseline.py"),
    "stagate": ("venv", "scripts/run_baseline.py"),
    "banksy":  ("venv", "scripts/run_baseline.py"),
    "novae":   ("venv", "scripts/run_baseline.py"),

    # conda-isolated Python tools
    "cellcharter": ("conda:cellcharter_env", "baselines/runners/cellcharter_runner.py"),
    "deepst":      ("conda:modern_pyg", "baselines/runners/deepst_runner.py"),
    "sedr":        ("conda:modern_pyg", "baselines/runners/sedr_runner.py"),
    "staligner":   ("conda:modern_pyg", "baselines/runners/staligner_runner.py"),
    "ccst":        ("conda:legacy_pyg", "baselines/runners/ccst_runner.py"),
    "const":       ("conda:legacy_pyg", "baselines/runners/const_runner.py"),
    "spaceflow":   ("conda:legacy_pyg", "baselines/runners/spaceflow_runner.py"),
    "adept":       ("conda:legacy_pyg", "baselines/runners/adept_runner.py"),
    "spacel":      ("conda:legacy_pyg", "baselines/runners/spacel_runner.py"),
    "spatialmgcn": ("conda:legacy_pyg", "baselines/runners/spatialmgcn_runner.py"),
    "mender":      ("conda:mender_env", "baselines/runners/mender_runner.py"),
    "nicheformer": ("conda:nicheformer_env", "baselines/runners/nicheformer_runner.py"),

    # R tools
    "bayesspace":  ("conda:r_spatial", "baselines/runners/r_tool_runner.py --tool bayesspace"),
    "precast":     ("conda:r_spatial", "baselines/runners/r_tool_runner.py --tool precast"),
    "spatialpca":  ("conda:r_spatial", "baselines/runners/r_tool_runner.py --tool spatialpca"),
    "bass":        ("conda:r_spatial", "baselines/runners/bass_runner.py"),
}
```

Smoke-verified DLPFC 151673 ARI highlights: ADEPT 0.5845, DeepST 0.5644, BASS 0.5457, SEDR 0.5344, SpatialPCA 0.4859, BayesSpace 0.4592, CellCharter 0.4417, PRECAST 0.4341, Spatial-MGCN 0.4109, SPACEL 0.3668. The 4 newest tools all match expected paper trends and are registered in `tools.json`.

### 12.6 CN mirror strategy

| Layer | Mirror |
|---|---|
| Docker registry | daocloud / 163 / Tencent / 1panel.live (`/etc/docker/daemon.json`) |
| apt | TUNA (`mirrors.tuna.tsinghua.edu.cn`) |
| conda | BFSU (`mirrors.bfsu.edu.cn/anaconda`) |
| pip | TUNA (`pypi.tuna.tsinghua.edu.cn`) |
| CRAN | TUNA |
| Bioconductor | TUNA (`mirrors.tuna.tsinghua.edu.cn/bioconductor`) |
| GitHub tarball | User-fetched into `baselines/envs/gh_tarball_cache/` (17 tarballs, 771 MB) |
| Bioc data | User-fetched into `baselines/envs/bioc_data_cache/`; curl-shim in Dockerfile intercepts |

---

## 13. Datasets — FINAL roster (2026-05-29, 17 main slices + supplementary legacy)

Authoritative document: `SpatialExplorer_FINAL_Datasets_and_Baselines.md` (root) + `data/datasets/DATASETS.md`. All `run_agent.py::DATASETS` + `_DATASET_PLATFORM` mappings up to date. Every spot/cell/gene count cross-checked against paper SI (NAR2025 Table S1 + Hu2024 GB MOESM1 + iMeta2025 SI S1 + Salas2025 SuppTable1).

### 13.1 Visium DLPFC LIBD HumanPilot (Maynard 2021 Nat Neuro) — 12 slices

`dlpfc_151507` … `dlpfc_151676`. GT: `layer_guess_reordered` (L1-L6 + WM, n=7; Br5595 group {151669-672} has n=5). Total 47,329 spots × 33,538 genes. GT injection via `layer_map_tsv` block in `_load_data`.

Paper pairing (all ✅ 100% same cohort): NAR2025 Table S1 + Hu2024 GB Dataset 1 + iMeta2025 SI S1.

Path: `data/datasets/visium/dlpfc_cohort/<sid>/<sid>_filtered_feature_bc_matrix.h5` + `data/datasets/visium/dlpfc_cohort/barcode_level_layer_map.tsv`.

### 13.2 Xenium V1 Mouse Brain MultiSection (10x Genomics, used by Salas2025 Fig 5h) — 3 slices ⭐NEW

`xenium_v1_mouse_brain_section_1/2/3`. Cell counts (cells.csv.gz verified vs Salas SuppTable1): MS1=162,033 / MS2=154,654 / MS3=158,047, each × 248 genes.

GT: **Salas Allen Brain Atlas P56 manual annotation** — extracted from the Xenium_benchmarking repo's `SpatiaLabels_Xenium_new_rep<N>.csv`, KDTree NN matched to our cells with `max_dist=50μm`. Result: ~24.5k cells labeled per slice with 17 anatomical regions (L1-L6, cc, alv, sp1, sp2/3, so, sg, sr, slm, mo, po, …). Rest = "Unlabeled" (Salas only annotated ROI cells = 15% labeled rate, matches their Fig 5h ARI-on-labeled-cells convention).

This is the **exact GT used by Salas 2025 Fig 5h** to benchmark Binning/BANKSY/Neighbor/SPACEL/STAGATE/SpaGCN/deepST.

Path: `data/datasets/xenium/mouse_brain_section_<N>/outs/` (unzipped, ~15GB each) + `ground_truth_salas.csv`. Salas SI in `docs/papers/benchmark/supplementary/Salas_Xenium_per_cell_GT/`.

### 13.3 Stereo-seq MOSTA Embryo (Chen 2022 Cell, same as Hu2024 GB Dataset 6) — 2 slices ⭐NEW

`mosta_e11.5` (30,124 bins × 26,854 genes, **19 organ annotations**) + `mosta_e12.5` (51,365 bins × 27,810 genes, **23 organ annotations**). GT: `adata.obs['annotation']`.

Paper pairing: ✅ Hu2024 GB Dataset 6 (100% same MOSTA URL + same E11.5+E12.5 slices). NAR2025 + iMeta2025 Stereo-seq rows use different Stereo-seq data (axolotl / olfactory bulb / hemi-brain / MOSTA E16.5 cell-bin), so only Hu2024 is paper-faithful comparison.

Path: `data/datasets/stereo_seq/mosta_e11.5/E11.5_E1S1.MOSTA.h5ad` + `mosta_e12.5/E12.5_E1S1.MOSTA.h5ad`.

### 13.4 Supplementary / legacy datasets (still registered, deprioritized)

- `xenium_janesick_breast_rep1/rep2` + `xenium_janesick_visium_paired` (no paper GT for benchmark comparison)
- `mosta_e9.5` / `mosta_e14.5` / `mosta_e16.5` (Hu2024 uses E11.5+E12.5, not these)
- `breast_cancer`, `mouse_brain_anterior/posterior`, etc. (legacy demos)

### 13.5 GT injection contract

`run_agent.py::_load_data(dataset, clean_obs=True)` checks `ds.get("cell_type_csv")` or `ds.get("layer_map_tsv")`. If present, joins via barcode→label, writes `adata.obs[ds["ground_truth_col"]]` as `pd.Categorical`. `_BASE_QC_COLS` whitelist preserves QC + spatial obs; `_EXCLUDED_PATTERNS` excludes `ground_truth_*` from agent column scanning (so `_find_accuracy` won't false-positive match the GT).
