# PROJECT_STATUS — SpatialExplorer

**Tag**: `milestone-dlpfc-0.54` @ `eb5d656`
**HEAD**: `eb5d656` — `docs(milestone-dlpfc-0.54): update CLAUDE/PROJECT_STATUS/HANDOFF/README`
**Target venue**: Nature Methods
**Status**: production pipeline stable. DLPFC best ARI **0.5356**. Mouse Brain best ARI **0.7946**.

For workflow / first-read / soft guardrails: `HANDOFF.md`. For Claude Code rules: `CLAUDE.md`.

---

## 1. What the system does

10x Visium autonomous analysis agent. Given an `.h5ad` (or a Visium `.h5` + `spatial/` sidecar), it produces a complete Jupyter notebook + `result.json` with per-column ARI/NMI. Six LLM-mediated agents coordinate plan debate, code generation, replan, and cross-modal validation. No human in the loop.

**Current benchmarks (single-provider `claude-sonnet-4-6` via flashapi)**:

| Dataset | ARI | NMI | Best column | Output |
|---|---|---|---|---|
| DLPFC 151673 (7 layers) | **0.5356** | 0.6445 | `graphst_domains` (n=7) | `dlpfc_20260423_232808/` |
| Mouse Brain (15 classes) | **0.7946** | 0.8223 | `spatial_leiden_novae_fallback` | `mouse_brain_20260420_104351/` |
| Breast Cancer | N/A (no GT) | — | `novae_domains` | `breast_cancer_20260420_104412/` |

Same-commit re-run variance: **0.40–0.55** on DLPFC. The parallel-tool strategy introduced in `milestone-dlpfc-0.54` raises the ARI floor; the ceiling is still LLM seed-dependent.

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
All mock the LLM. Unit tests (`tests/test_*.py`) don't read `tools.json`. Integration tests (`tests/integration/`) use the real `ToolSelector` + `nbformat` + synthetic adata fixture. `test_orchestrator_real.py` is a PowerShell e2e harness (not pytest).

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

### Typical
```powershell
cd F:\Resource\SpatialExplorer_Standalone
$env:PYTHONUTF8="1"; $env:PYTHONUNBUFFERED="1"; $env:PYTHONPATH="src;vendored"
python -u run_agent.py --dataset dlpfc         --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset mouse_brain   --max-steps 4 --fast-mode --direct-mode
python -u run_agent.py --dataset breast_cancer --max-steps 4 --fast-mode --direct-mode
```

### Tests
```bash
# Unit only
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -m "not integration" -v

# Full (unit + integration)
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="src;vendored" python -m pytest tests/ -v
```

### Scout-only (debug)
```powershell
python -u run_agent.py --dataset dlpfc --no-scout --max-steps 4 --fast-mode --direct-mode
# disables DataScoutAgent; planner falls back to LLM-only tool selection
```

---

## 8. API configuration

Single provider: `claude-sonnet-4-6` via flashapi. GPT-5 / dual-provider removed 2026-04-20.

**`.env.local`** (git-ignored) supports either form:

```bash
# Option A: prefixed (materialized to ANTHROPIC_* by _apply_api_config)
FLASHAPI_BASE_URL=https://ai.flashapi.top/v1
FLASHAPI_AUTH_TOKEN=sk-...
FLASHAPI_MODEL=claude-sonnet-4-6

# Option B: flat (used as-is)
ANTHROPIC_BASE_URL=https://ai.flashapi.top/v1
ANTHROPIC_AUTH_TOKEN=sk-...
ANTHROPIC_MODEL=claude-sonnet-4-6
```

`ANTHROPIC_AUTH_TOKEN` is also aliased to `ANTHROPIC_API_KEY` at multiple startup points. Parent-shell `ANTHROPIC_MODEL` overrides `.env.local` (it uses `load_dotenv(override=True)`) — clear it first if you switch models.

---

## 9. Workflow

- **User**: runs scripts in PowerShell, pastes logs / run paths back
- **Claude Code** (VSCode-integrated agent): edits code, `git commit`, reports diff + hash. Does **not** run `run_agent.py` or long-running tests.
- **Conversational Claude**: reads artifacts (`run_log.txt`, `result.json`, `main_notebook.ipynb`), writes instruction blocks for Claude Code, interprets results.

All Claude Code commits follow `<type>(<scope>): <description>`. Reports include `git diff --stat` + commit hash.

---

## 10. Tag history

| Tag | Commit | Date | Headline |
|---|---|---|---|
| `milestone-dlpfc-0.54` | `eb5d656` | 2026-04-23 | DLPFC ARI 0.5356 — parallel-tool strategy + registry expansion |
| `phase5.x-complete` | `7e9bb5a` | 2026-04-20 | Architecture-ready (accessor protocol, integration test layer, AGENT_COLUMN_TOKENS) |
| `phase5-regression-2026-04-20` | `7dd215d` | 2026-04-20 | Mouse Brain 0.7946 / DLPFC 0.4425 baseline |
| `phase5-complete` | `7850247` | 2026-04-19 | Phase 5 main merge (6 design-debt fixes) |
| `phase4-complete` | `97458d5` | 2026-04-18 | VLM + Moderator + morphology + replan (DLPFC 0.3545, Mouse Brain 0.4922) |
| `phase3-complete` | `309d0bb` | 2026-04-17 | DataScoutAgent → Planner consumption |
| `phase2-complete` | `8280d3b` | 2026-04-16 | 108-tool registry, STAGATE→BANKSY auto-switch |
| `phase1-complete` | `5695c89` | 2026-04-15 | Direct mode + tool-card injection (Mouse Brain 0.677→0.7197) |
