# Fig 1 — Model Schematic: complete-understanding + drawing spec

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> Prepared 2026-07-01 from a full code re-read (6 parallel read-only subsystem maps, all file:line
> verified against current HEAD on `fix/run1-round1`) + the frozen science docs (run19, R4, innovation
> statement, three-capability scorecard, evolution). Purpose: (1) a single source of truth for the
> architecture so the Nature Methods Fig 1 is *accurate*, and (2) the concrete drawing blueprint.
> **No pipeline was run to produce this — reading only.** Tooling decision: Fig 1 is a **deterministic
> matplotlib vector** (PDF/SVG + 600-dpi PNG), NOT gpt-image-2 (which garbles labels). The 2K/4K raster
> rules govern the illustrative concept panels, not this schematic.

---

## 0. The one-paragraph mental model (verified)

`run_agent.py` does deterministic setup → **DataScout** profiles the data (topology/scale/sparsity/platform)
→ a deterministic **gating blueprint** turns the 8 functions into an ordered, dependency-aware step list
(each marked `ready`/`proxy`/`blocked`) → a **shared step loop** executes each step, **trying verified
runner/template code first and only falling back to LLM codegen if no template exists** → per-step blind
tool/column selection (PAS), blind confidence, integrity gates → post-run report + deterministic figures +
watermarked concept panels. **The LLM Planner↔Analyst↔Moderator debate is a SEPARATE goal-driven mode and
is bypassed entirely on the benchmark (`--core8-pipeline`) path.** The headline numbers therefore come from
deterministic tool code + platform-conditioned tool pool + within-pool PAS refinement, *not* from an LLM — which is exactly why swapping the
orchestration LLM (sonnet-4-6 → opus-4-8) barely moves any metric (innovation_statement §3).

---

## 1. Control-flow spine (what actually runs on the benchmark path)

`run_agent.py::_main_body` (`:2553`) stages:
1. `_load_data` (`:2580`) → adata + `gt_col`.
2. `apply_fidelity_env` / `fidelity_resolver` (`:2594-2618`) — size-gated paper-faithful **config** (caps+epochs+ranges); `--benchmark`→`force_full`; **SDD excluded**; user env always wins (`setdefault`).
3. cache → `data/adata_cache.h5ad` (`:2623`).
4. `DataAnalystAgent` (non-Visium only; LLM+kernel; fail-open) (`:2635`).
5. Morphology H&E summary (VLM, best-effort) (`:2668`).
6. `DataScoutAgent.scout` → profile+topology+tool recs (mostly deterministic; silhouette-K) (`:2688`).
7. `_build_agents` (`:2728`).
8. **Branch** (`:2744`):
   - **`--core8-pipeline` (the benchmark path):** `orchestrator.run_core8_pipeline` → `build_core8_pipeline_blueprint` (gating: ready/proxy/blocked + DAG order) → `build_core8_steps` (pure converter, `predefined=True`) → `self.run(preset_steps=…)` **NO DEBATE**.
   - **goal-driven:** `orchestrator.run(user_goal=…)` → `debate_plan` (Planner⇄Analyst⇄Moderator). **Goal-mode only.**
9. Accuracy verification (blind if no GT) (`:2897`); save `result.json`, return `success_rate ≥ 0.5` (`:2950`).

**Shared step loop** (`orchestrator.run`, one loop, two feeders): per step →
`AnalystAgent.execute_step_direct` (`analyst_agent.py:217`) = **dispatch**: `_verified_direct_code_override`
first (`:251`); only if it returns `None` → `llm_call` **codegen fallback** (`:257`). Then Jupyter kernel →
`executor.fix_code` repair loop (≤3, LLM) → SDD auto-leiden safeguard → atomic persist h5ad. Post-step:
interpret (LLM) • VLM cross-modal check • validate • consistency • **blind PAS/biology domain pick** •
`inject_fix_step` (budgeted: `MAX_FIX_STEPS_PER_RUN=2`, VLM-replan 1).

**Agents:** Planner (LLM plan gen/revise/inject-fix), Analyst (two hats: debate-reviewer `review_plan` +
executor `execute_step_direct`), Moderator (LLM round scorer, goal-mode only), Interpreter
(LLM narrative + VLM figure read + deterministic marker annotation), VLMInterpreter (cross-modal
MATCH/PARTIAL/CONFLICT/UNCLEAR), DataAnalystAgent (non-Visium repair). Default LLM `claude-sonnet-4-6`.

**Fail-open asymmetry (draw honestly):** Analyst review fail → auto-approve (score 7); Moderator fail →
neutral 5.0/continue; DataScout fail → continue without; VLM fail → `confidence=None` (refuses a fake
score); whole per-step body wrapped → mark `failed`, run continues.

**Traps (do NOT mis-draw):** `agent_runtime/executor.py` is the **offline leaderboard manifest runner**, not
the live kernel (live = CellVoyager `IdeaExecutor`). `--benchmark` = scale/config only, not a flow branch.
`core8-preview` = no-execution path. `proxy` ≠ `blocked` ≠ `ready` (proxy still executes).

---

## 2. The three blind capabilities (precise; the paper's spine)

### Capability #1 — autonomous GT-free, platform-aware tool selection (platform pool drives; PAS refines within)
**Two TRACKS × two LAYERS. The headline benchmark flows through the LIVE track.**
- **Layer 1 — static candidate SET (blind, dataset-independent):**
  - *Reporting/dry-run track* (auditable, non-executing): `selection_policy.select_candidate_tools` + `BASE_PRIORS` (`selection_policy.py:155-251`; SDD `graphst 7.0 > banksy 6.5 > stagate 6.0 > spagcn 5.4 > …`), top-4.
  - *LIVE execution track* (produces numbers): `analyst_agent._direct_tools_for_step` / `_fallback_verified_direct_tools` (`:2579-2625`) — platform-conditioned verified pair (≤2) from **observable** platform/n_vars (visium→[graphst,stagate]; n_vars<500→[banksy,graphst]; merfish→[banksy,novae]; starmap→[banksy,graphst]).
  - Both are static/blind; the analyst *realizes* the same prior BASE_PRIORS *states*.
- **Layer 2 — data-driven reported PICK (blind, per-dataset):** `orchestrator._select_best_domain_col` (`:2384-2496`) computes **PAS** on each produced `<tool>_domains` column (`ground_truth.compute_pas`, MENDER % abnormal spots, k=10, **GT-free, no GT arg**), picks **min-PAS** (lower=more coherent), tie margin **0.02**, drops degenerate n_domains<2 (OPT-17); **biology only breaks ties** via `biology_markers.pas_biology_select` (tie margin **0.012**). Chosen PAS emitted as `SDD_BLIND_PAS=<v>` (`orchestrator.py:1469`).
- **Priors landscape:** ON=BASE_PRIORS + RESOURCE_RISK_PENALTIES (ungated, static). OFF by default=`DATASET_PRIORS`/`OBJECTIVE_PRIORS` (only if `SE_ALLOW_SELECTION_LEAKAGE`). **`_PILOT_PLATFORM_PRIOR` (`tool_selector.py:306-352`) is UNGATED but confined to advisory/scout/shadow ranking — never touches the live pick; the handoff gate blocks any order change → manual review.** (paper one-liner ready.)
- **K is GT-derived on the benchmark path (OPT-0 disclosed)** but fed identically to *all* candidate tools, so it does **not** bias inter-tool PAS comparison; deployment uses `estimate_k_blind` (silhouette). GT-column non-hijack guard prevents picking the GT `cluster` column.
- **Platform pool sets the ≤2-tool pair; PAS decides within it** (code comments: DLPFC-151508 PAS picks stagate over graphst; DLPFC-151673 PAS picks graphst over stagate) — PAS overrides the platform default only when one in-pool tool is decisively more coherent (i.e. 1/12 on DLPFC); it is a within-pool refinement, not the primary selector.
- **Evidence:** DLPFC-12 blind mean ARI **0.5814 > GraphST 0.557**, **11/12 = oracle**, oracle-recovery **95.9%**; R4 = 4 distinct blind SDD tools across 6 tissues.

### Capability #2 — adaptive config + self-acceptance (THREE machineries — do not conflate)
- **A. `fidelity_resolver` (LIVE, deterministic):** the "adjust config by data" arrow. `run_agent.py:2596`, after load, before tools. `n_spots≤50k → paper config`; lifts **3 gap types** (subsample caps / training epochs / ranges); **SDD excluded**; user env wins; Tier-2 GPU only if `--benchmark`.
- **B. `optimization_agent` (OFFLINE-only):** the pure accept/revert gate — veto (degenerate k/collapse) → RAW calibrated score → **accept iff score(best)−score(default) ≥ margin, else REVERT to default**. **Zero-downside is structural.** NOT imported by run_agent/orchestrator/analyst (scripts+tests only).
- **C. LIVE instantiations of the gate's principle:** SDD PAS-best selection (picking PAS-best ≡ "revert to default" → why offline replay reverts **12/12**) + **N=5 consensus** (cell_type `consensus_vote`, deconv `proportion_consensus`; variance reduction, GT-free, **not** best-of-N, cannot exceed best member).
- **Calibrated blind signals (deployed):** SDD `pas`↓ (margin 0.02, veto k∈[2,20]); cell_type `coverage`+`pred_entropy`↑ (margin 0.05); deconv **`prop_entropy`↓** (margin 0.02). **Rejected:** `emb_sil` (pooled-confound), `js_align` (cross-dataset Goodhart, fails retina), `recon_residual` (sign-flip, retracted). Cross-dataset calibration is the discipline.
- **Evidence:** SDD 12/12 revert (zero downside); cell_type 5/5 + deconv 5/5 self-accept paper.

### Capability #3 — calibration (the crux)
- **`core8_report.score_function_confidence` (`:96`)** — deterministic; from step evidence (status/validated/consistency/repair/fallback/bounded/proxy) assigns high→…→failed; **worst-step aggregation** per function; overall = worst function (pessimistic).
- **SDD blind-PAS cap (E3→E5, commit 16e04f6), the ONLY live-wired calibration:** τ = **`_SDD_PAS_CAP_MEDIUM_ABOVE = 0.0226`** (a **source-literal scalar**, core8_report.py:42 — NOT the dict from the design doc). Unit 1 orchestrator emits PAS; Unit 3 caps `high→medium` if PAS>τ. **Invariants: CAP-ONLY (guarded by `level=="high"`, never raises confidence), absent-PAS→unchanged, SDD-only, τ is compile-time (no runtime GT/JSON read → GT literally cannot reach the live label).**
- **Offline-calibrate-then-freeze:** `calibrate_sdd_pas_confidence.py` recomputes chosen PAS on run19+E4, pairs with ARI, calibration set = **domain-GT datasets only** (retina/hypo/ipmn EXCLUDED — their GT is cell-type, so PAS can't predict that ARI), fits τ maximizing balanced-acc (bad=ARI<0.40), then **hand-embeds 0.0226**. Validate LOO: kept-high ARI **0.574** vs capped **0.424**. E3 AUROC **0.68 (PAS) / 0.72 (PAS+CHAOS)**.
- **⚠ Only SDD confidence is live-wired.** cell_type/deconv calibrated signals feed the OFFLINE `optimization_agent`, **not** the live confidence badge — do NOT draw them into the live confidence node.
- **Honest limit (disclose):** the cap catches spatial-*incoherence* (hypo PAS 0.25→medium) but not GT-*semantics* mismatch (retina PAS 0.02 stays high, cell-type ARI 0.34); PAS |ρ|≈0.18 within-slice — "informative, not a guarantee."
- Confidence propagates **verbatim** into the VLM card ("render verbatim — do not upgrade").

---

## 3. The 8 functions (execution substrate + metric + gate-block)

**Frame:** SDD is architecturally distinct (no core5 adapter; verified runner/inline template). The other 7
have `core5/<fn>_adapters.py` invoked by a deterministic `_direct_<fn>_template`. **The LLM never authors
tool code** (codegen is last-resort fallback only). Two tiers coexist: an always-on bounded "bridge-smoke"
default + the blind-selected **headline tool** scored vs SOTA.
Substrate legend: VR=verified runner, VT=verified inline template, Rb=R-bridge subprocess, Py=in-process, Sub=isolated-venv subprocess.

| Fn | Headline tool (pool size) | Substrate | Metric | run19/v2 verdict |
|---|---|---|---|---|
| SDD | **GraphST** (15) | VT/VR | ARI (compute_ari_nmi) | **BEAT** DLPFC-12 0.5814>0.557, 11/12 oracle |
| SVG | **SPARK-X** (10) | Rb/Py/Sub | downstream-ARI `beats_hvg` | **BEAT** 17/18 |
| cell_type | **STAMapper** N=5 (12) | Sub/Rb/Py | Accuracy + macro-F1 | **MATCH→BEAT** retina 0.8787 / hypo 0.8822 (v2, both >0.863) |
| deconv | **SpatialDWLS** (16) | Rb/Py/Sub | median JSD (base-2 JS, ↓) | **LAG (honest)** 0.1476 (0.064 not chased) |
| CCI | **SpaCCI** (8) | Rb/Sub/Py | pathway-F1 (KEGG enrich, adj-p<0.05, hsa↔mmu) | **MATCH/LAG** MOSTA 0.4638; IPMN deferred (real 0.50) |
| pathway | **gseapy** (Hallmark) | Py/Rb | theme-recovery (no leaderboard) | DEFER |
| GRN | **arboreto GRNBoost2** | Py+Dask | structural validation (no leaderboard) | DEFER |
| QC | **Scrublet** | Py/Sub/Rb | downstream stability (no doublet GT) | DEFER |

**Gate-blocking (honest, not faked):** cell_type needs `SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD` → else
`celltype_proxy_labels='domain_proxy_<d>'` (no invented names); deconv needs `--reference-h5ad` → else
`status='not_run'` (helper RAISES, never fabricates); CCI/GRN analogous honest contracts (`n_edges=0,
blocked_by_resources=True`). `--treat-unlabeled` nulls GT/scoring (→blind-K), NOT the reference.

**Gotchas:** K GT-derived OPT-0 (regex-substituted into hardcoded n_clusters=7). deconv blind-picks
SpatialDWLS **not** consensus-GCN (DSTG/SD2 at BASE_PRIORS bottom; dataset priors favoring them are
leakage-disabled). CCI celltype-wiring leak: `select_cci_groupby_col` prefers the prediction col + blocks GT
tokens, but by design does NOT block a bare `cell_type` col (that IS the provided annotation for IPMN/MOSTA)
→ leakage-safety on STAMapper-style datasets depends on passing a prediction column as `preferred_groupby`.
Pathway default = **Hallmark**, not KEGG (KEGG only for the CCI metric). "6-domain" is a VLM-card display fix,
not an execution fallback.

---

## 4. The 4-layer integrity stack (defense-in-depth vs one cheat: swap real SDD tool → leiden fallback, report as real)

- **L1 PROMPT (soft):** `inject_fix_step.txt` "Tool fidelity HARD constraints" (real-tool preservation / transient-vs-permanent / no protected-kwarg change / no fallback laundering); codegen sentinels `REAL_TOOL_IMPORTED/RAN`; image `_NO_FABRICATION_CLAUSE`.
- **L2 AST (FAIL-CLOSED):** `ast_diff.validate_diff` 3 gates (remove real-tool import / real call replaced by fallback / protected-kwarg change). In repair: L1 LLM patch → **L2 validate_diff** → L3 reviewer LLM, all must approve. Planner **code-level** force-restores dropped tools ("we don't trust prompt compliance"). `_FORBIDDEN_GROUPBY` assert baked into DE code (no GT-column groupby).
- **L3 EXEC (detect→retry, fail-open):** `tool_fidelity.detect_silent_failures` (explicit `*_leiden_fallback` cols + **byte-exact shadow-copy** fraud detection) + `validate_spatial_domain_step` hard gate (did canonical `<tool>_domains` materialize?).
- **L4 SCORING/CLAIM (compute-but-withhold):** `score_function_confidence` caps + `claim_readiness` (strict-by-absence: needs both `benchmark_claim_ready` AND `metric_claim_gate`) + `scoring_arbitration_gate` (`ClaimGate` raises if claim_ready → dry-run can't leak a claim) + `cci_claim_audit` + `leaderboard10_integrity_audit`.
- Real-tool preservation exists in **4 places** (prompt / AST / planner backstop / hard-gate). Fail-CLOSED where it matters (AST + hard-gate); fail-open elsewhere (never blocks a run).

---

## 5. Outputs & figures (3 authority lanes)

- **Lane A — AUTHORITATIVE:** `csv/*.csv` (data source of truth) → `figures/*.png` (deterministic matplotlib, `core8_figures.py`, `_apply_pub_style` dpi 130-160, viridis, despined) → `predicted_visualizations/00_analysis_card.png` (PIL, EXACT text: blind pick `used←{candidates}[conf]`, real numbers, confidence, disclaimer, CCI="spatial-proximity PROXY", GRN="co-expression proxy/not validated").
- **Lane B — ILLUSTRATION only:** `NN_<view>.png` gpt-image-2 concept panels — PIL-stamped **"NOT MEASURED DATA"** watermark (model-independent), **abstract GRN** (unlabelled nodes, no gene names → kills typo fabrication). **OPT-IN** behind `--predict-visual`; **default `2048x2048` 2K** (code default; comments saying 4K/2048x1365 are stale). No-upscale hard floor `SE_IMAGE_MIN_LONG_EDGE`.
- **Abstain path:** low/proxy/blocked → no concept panel (`_plan_views` hard-drop) + claim withheld (L4).
- **GT-leak guard on figures:** `_GT_NATIVE`/`_agent_produced_label_cols` — matplotlib never plots GT as a "result"; GT only in the SDD-vs-GT comparison panel (post-hoc ARI/NMI).
- **Fig 2-5 reuse:** `enrich_outputs_with_figures` / `core8_figures.py` generators + `compute_*` (sdd/svg/celltype/cci/deconv) — already reused by `scripts/rerender_run19_4k.py`, `r4_rerender_figures.py`. Paper data figures do NOT depend on the image API.

---

## 6. Evidence ledger (frozen — for figures/claims; do NOT re-run)

- **run19 (frozen `freeze-run19-20260625`):** 9 benchmarks = **5 beat-or-match · 3 defensible lag · 1 deferred.** SDD DLPFC-12 **0.5814** (per-slice 0.492/0.497/0.510/0.481/0.683/0.591/0.643/0.671/0.633/0.602/0.600/0.573); STARmap 0.5734; SVG **17/18**; cell_type retina 0.874/hypo 0.8578 (run19) → **v2 0.8787/0.8822** (both >STAMapper 0.863); deconv JSD 0.1476; CCI-MOSTA 0.4638. VLM: 153/153 read, card 18/19, watermark 19/19, GRN-abstract 19/19 (1 seqfish 6-domain card defect).
- **R4 no-GT deployment (6 tissues):** 4 distinct blind SDD tools (graphst×3 brain, stagate×2 human, banksy heart); calibrated non-uniform confidence (heart medium, new brain low); quantitative leakage-free plausibility (`plausibility_summary.png`): Olig1→myelin, XBP1/BCL6/PAX5→Ig+chemokines, ESR1/GATA3→estrogen, GATA4/NKX2-5/MEF2A→sarcomere+OXPHOS. ⭐ **anterior(TBR1/cortical) vs posterior(NeuroD1/cerebellar): same tissue + same blind tool graphst, region-correct biology, verified clean dissociation** — the strongest "data-driven not templated" proof.
- **opus-4-8 ablation:** swapping the orchestration LLM barely moves any metric → results come from tool+config+PAS, not the brain. Kills "used a bigger model to game the score."
- **Three-capability scorecard:** #1 95.9% oracle-recovery + beat 3/6 slices; #2 12/12 revert + 3/3 (→5/5) accept; #3 within-slice PAS ρ −0.18 (best, correct sign), coverage/pred_entropy calibrated both datasets, js_align rejected.

---

## 7. Red lines & cautions (the "注意事项" — enforce in every figure/number)

1. **Never re-run frozen benchmarks** — run19's 19 datasets stand; v2 lifted cell_type. Figures read frozen outputs.
2. **GT only offline (scoring + one-time calibration), frozen; never in blind selection/inference.** In the diagram GT lives in a grey offline lane; the only thing crossing to live is the frozen scalar τ.
3. **Real tools, not proxies** — headline functions run verified runner/template code; reference-dependent functions are gate-blocked (honest `not_run`/proxy), never faked.
4. **No result-gaming** — deconv honest 0.1476 (0.064 = an offline target, deliberately not chased); IPMN honestly down-corrected 0.80→0.50; positioning = **match SOTA, beat where informed, safe-revert where not.**
5. **Figures:** Fig 1 schematic = deterministic vector (matplotlib). Concept panels = gpt-image-2 native 2K (SE internal default 2048×2048, quality=high), never upscaled. API keys only in gitignored `.env.local`.
6. **Honesty is a feature** — declining the 0.064 score-game, disclosing K=GT (OPT-0), CCI developmental ceiling, SVG protocol-sensitivity, seqfish 6-domain, PAS |ρ|≈0.18 ceiling → all stated up-front in Methods.
7. **Do not misrepresent in Fig 1** (the accuracy traps): (a) core8 is deterministic — debate triad is goal-mode only; (b) selection is 2-track/2-layer, live track = platform-conditioned verified pair, PAS decides; (c) `_PILOT_PLATFORM_PRIOR` ungated but advisory-only; (d) capability #2 = 3 machineries (fidelity_resolver LIVE, optimization_agent OFFLINE, PAS-select+consensus live); (e) only SDD calibration is live-wired to confidence; (f) LLM never authors tool code.

---

## 8. Fig 1 drawing spec (the honest architecture, one master schematic)

**Goal:** one Nature-Methods overview that a reviewer reads as "a single agent that, blind to GT, selects +
runs the right real tool per task, adapts config safely, and reports calibrated confidence — with GT quarantined offline."

**Proposed layout — left→right flow with a grey offline lane underneath (recommended):**
- **(a) Input** — unfamiliar tissue (h5ad), **NO GT, NO leaderboard**; DataScout profiles topology/scale/sparsity/platform.
- **(b) Deterministic core8 spine** — gating blueprint (8 functions, each `ready`/`proxy`/`blocked`, DAG order) → per-function lane. For each function: **blind selection → run REAL tool (verified runner/template) → blind self-score → confidence**. Label headline picks on arrows (SDD→GraphST, SVG→SPARK-X, cell_type→STAMapper, deconv→SpatialDWLS, CCI→SpaCCI, pathway→gseapy, GRN→GRNBoost2, QC→Scrublet). Reference-gate lock glyph on cell_type/deconv (→ honest abstain when no reference).
- **(c) The 3 blind capabilities as the centerpiece** (the innovation): ① 2-layer selection (static priors + blind PAS pick); ② adapt-config → self-score → **accept iff ≥margin else REVERT (zero downside)**; ③ blind PAS → **offline-frozen τ** → confidence label / abstain.
- **(d) Integrity stack** — a vertical gate column prompt→AST(fail-closed)→exec→scoring(compute-but-withhold), annotated "blocks real-tool→fallback substitution."
- **(e) Output** — 3 authority lanes: authoritative (CSV→matplotlib figures→reasoning card) vs illustration (watermarked concept panel) + abstain branch.
- **Grey offline lane (bottom, dashed, "GT SCORES, NEVER SELECTS"):** GT → K (benchmark OPT-0) + final ARI/NMI scoring + one-time calibration → frozen τ (the only arrow crossing up into live).
- **Side branch (dim, labeled "goal-driven exploration — not the benchmark path"):** Planner⇄Analyst⇄Moderator debate. Keep it visibly secondary so the honest "deterministic on benchmark" reading is clear.

**Alternative layouts** (decide with user): (A) linear flow + offline lane [recommended]; (B) hub-and-spoke with the 3-capability engine at the center and 8 functions around; (C) stacked method-panels a–d. Inset option: a real `00_analysis_card.png` thumbnail as the "honest output" exemplar.

**Tooling:** matplotlib `FancyBboxPatch`/`FancyArrowPatch`/`text` → `savefig` PDF+SVG (vector) + 600-dpi PNG;
match the repo house style (`_apply_pub_style`: DejaVu Sans, despined) for consistency with Fig 2-5. Build a
reusable `scripts/paper/fig1_schematic.py`. Iterate v0→NM quality. Zero API cost, zero pipeline run.

---

## 9. Fig 2-5 plan (assemble/polish from frozen assets — no re-run)

- **Fig 2 (blind selection works):** DLPFC-12 blind-vs-oracle (11/12) + per-slice ARI bars + PAS↔ARI calibration scatter. Source: `outputs/final_19_benchmark/*` SDD CSVs + `phase24_calibration_signature`.
- **Fig 3 (breadth ledger):** 8 functions / 9 benchmarks beat/match/lag/defer + blind tool per dataset + honest gaps. Source: `phase24_scorecard_figure.py`, run19 table.
- **Fig 4 (R4 no-GT deployment, central):** 6 tissues × plausibility heatmap + anterior/posterior dissociation + 4 blind tools. Source: `scripts/r4_plausibility_figure.py` → `plausibility_summary.png`.
- **Fig 5 (calibration + honesty + evolution):** confidence-tracks-ARI, watermark/abstain compliance, evolution companion (toolbox-not-selector, AUROC). Source: `r3_money_figure.py`, `scripts/evolution/campaign_figure.py`, `evolution_campaign_figure.png`.

---

## 10. Open decisions for the user (before drawing Fig 1)
1. Layout A (linear+offline-lane, recommended) vs B (hub) vs C (stacked panels).
2. Manuscript format (Markdown master / LaTeX / Word) — affects nothing about Fig 1 itself.
3. Whether Fig 1 includes the real reasoning-card inset.
4. Depth: single master overview (recommended for Fig 1) vs multi-panel a–f.
