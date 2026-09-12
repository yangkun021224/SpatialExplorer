# SpatialExplorer — Handoff Document (single relay entry point · after the 2026-06-26 run19 official benchmark)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> **A new session only needs to read this one file to pick up the current phase.** Evidence documents are in `docs/tier2/` (9 of them, with a map at the bottom);
> the authoritative metric verdicts are also in `benchmark_9_datasets.md`; the truth source is `data/datasets/targets/`; the forward plan is in `task_plan.md`.

## ⭐ Latest phase wrap-up (2026-06-30) — image fix + v2 re-check + EVOLUTION campaign + calibration wiring + cleanup

Done this session (all committed; git clean). Science for this phase is COMPLETE — next is the paper (see end):

1. **Image resolution — "fake 2K" solved (no upscaling, ever).** gpt-image-2 honors a discrete size set; off-list
   sizes silently degrade to ~1254px. **DEFAULT now `SE_IMAGE_SIZE=2048x2048` (true 2K, 0.7¥); 4K `3840x2160`
   opt-in only (needs `SE_IMAGE_QUALITY=high`, AZ group).** Hard floor `SE_IMAGE_MIN_LONG_EDGE` REJECTS+retries any
   degraded render (never enlarges); `_maybe_upscale` deleted; card title line removed. Wired in `image_bridge._img_body`.
   Full map `docs/tier2/gpt_image2_resolution_map.md`. (Committed; `.env.local` keys gitignored.)
2. **v2 re-check (only the 3 datasets whose adapters changed since freeze).** git-diff confirmed ONLY
   cell_type_adapters + deconvolution_adapters changed → re-ran retina/hypo/seqfish+ only; **other 7 benchmarks'
   code untouched → run19 numbers stand.** Result: **retina 0.874→0.8787, hypo 0.8578→0.8822 (both now BEAT
   STAMapper 0.863)**; deconv 0.1476 unchanged (blind-picked spatialdwls, not the consensus path). Doc
   `docs/tier2/v2_recheck_results.md`. Figures: 16 unchanged run19 datasets re-rendered NATIVE 4K; 3 v2 datasets kept 2K.
3. **EVOLUTION campaign (`docs/tier2/evolution/SUMMARY.md` — read this).** Rigorous leakage-free study of "can the
   blind agent EVOLVE its tool selection?" on the local SDD goldmine (`data/datasets/SDD/{iSTBench,BenchmarkST,
   NAR2025}`, 271 h5ad + precomputed ARI). **Honest verdict:** the selector is ALREADY platform-adaptive and
   provably pool-optimal (E4: graphst for Visium, banksy for MERFISH — each GT-best of the agent's pool; generalizes
   to held-out MERFISH, ARI 0.811); naive per-dataset meta-learning does NOT beat it (E1); the real evolution lever
   is GROWING THE TOOLBOX (1→7 methods=+0.06 ARI, E1/E2) + wiring the blind PAS/CHAOS signal (predicts low-ARI AUROC
   ≈0.68–0.72, E3) into calibrated confidence (E5). Master 2K figure `outputs/evolution_campaign/
   evolution_campaign_figure.png`. Paper use = a "limits & evolution" subsection. (E1–E5 + E4 all committed;
   verifier-audited — dataset counts honest at 78, AUROC reproducible, all scripts under `scripts/evolution/`.)
4. **Calibration WIRED for SDD (E3→E5 gap CLOSED, commit `16e04f6`).** The chosen domain column's blind PAS
   (GT-free) is now emitted into the SDD step and `core8_report.score_function_confidence` caps a clean SDD result
   high→medium when PAS>τ (τ=0.0226, offline-calibrated; GT never in the live decision; cap-only, never raises,
   absent-PAS→unchanged). Leave-one-out: confidence now tracks ARI (kept-high 0.574 vs capped 0.424), reversing
   the E5 uniform-high. **CONFIDENCE-LABEL-ONLY — no benchmark number changed; run19 stands, no re-run.** Full
   suite net-zero (40 pre-existing meta-fails / 1790 passed incl 6 new). Design `docs/tier2/sdd_confidence_calibration_design.md`;
   scripts `scripts/evolution/{calibrate,validate}_sdd_pas_confidence.py`; tests `tests/test_sdd_confidence_calibration.py`.
5. **Outputs cleanup:** pruned ~15G of old/intermediate reproducible outputs (opus48_test, v2_recheck_3, ct_consensus,
   r3_calibration, deconv_consensus, cci_integrity, test dir, logs — all documented + reproducible + backed up on E:).
   `outputs/` now holds only the authoritative + current: `final_19_benchmark/` (40G), `r4_deployment/` (7.4G),
   `evolution_campaign/` (461M). (outputs/ is gitignored — no code/repo impact.)

**Next step (the user's stated direction): the model architecture/schematic diagram + paper writing.** run19 numbers
stand (do NOT re-run baselines); v2 lifts cell_type; the evolution campaign supplies the "limits & evolution" section;
calibration is now a demonstrated (not just "identified") capability. R3/evolution/calibration are all DONE.

## ⭐ Latest phase wrap-up (2026-06-28) — publication packaging COMPLETE

This phase packaged the frozen run19 project for publication. **All done; git clean.**
- **Full English-ization**: the entire repo (code comments/docstrings/output strings + all docs) was translated to English and redundant comments trimmed. **Behavior unchanged — full test suite identical: 40 failed / 1764 passed / 18 skipped** (the 40 are pre-existing meta-test failures, not regressions). The only remaining non-English text is data-path string literals + 5 external-API match strings (each kept with an English comment).
- **Repo cleanup**: removed internal dev logs (`.planning/`) and redundant env-build conda specs (`baselines/envs/*.yml`; reproduction uses the packaged env archive). Other internal-looking docs (`docs/leaderboard10_20260609/` 37 files, root audit JSONs) are **code-referenced (85+ refs incl. truth CSVs) → NOT safely deletable**; the repo is already as lean as is safe.
- **Published to GitHub**: `https://github.com/yangkun021224/SpatialExplorer` (**PRIVATE**); `main` + tag `freeze-run19-20260625` both point to the English snapshot. Auth is via the `gh` CLI (token in `~/.config/gh`; `gh auth setup-git` already run). The repo is a clean **single-commit snapshot** (no 2.2G history). To push doc updates: commit locally → re-snapshot with `git archive HEAD` into a temp dir → `git init` + commit + `git push -f origin main` (and the tag).
- **Reproduction archives**: 7 external archives at `/mnt/f/Resource/`, named `SpatialExplorer_{1_code_fe5d25c,2_env,3_data,4_vendor,5_tools,6_baselines,7_results}.tar.gz`. Archive 1 (code) was regenerated from the English HEAD. **The user is uploading them to cloud; the `★____` link slots in `README.md` + `docs/REPRODUCE_run19.md` await the URLs.** The archive→extract-location map and full step-by-step (prereqs, placement, env restore, `.env.local`, run, verify) are in **`docs/REPRODUCE_run19.md`**.
- **Conversation history backed up** to `F:\Resource\对话历史\` (600 jsonl + memory + config), ahead of a possible Claude Code reinstall.

**Open items for the next session** (in order):
1. When the user provides the 7 cloud links → fill the `★____` slots in `README.md` + `docs/REPRODUCE_run19.md` → commit → re-push (force-snapshot as above).
2. (At submission) flip the repo public: `gh repo edit yangkun021224/SpatialExplorer --visibility public --accept-visibility-change-consequences`.
3. **The science for this phase is DONE** (R3 calibration breadth ✓, evolution campaign ✓, SDD calibration wiring ✓).
   **The next task is the paper: model architecture/schematic diagram + manuscript writing.** Do NOT re-run baselines.

## 0. Project positioning
The product = an autonomous LLM agent that, on **unfamiliar data, with no GT and no leaderboard**, performs 8 spatial-transcriptomics functions end-to-end.
**The real world has no reference; metrics are merely a "certificate" of the agent's capability, not the goal itself.**

**Core innovation = three blind capabilities:**
1. **Selecting & running the right tool** (GT-free, platform-aware) — the agent runs a platform-appropriate tool per function and validates the result with a GT-free coherence signal (PAS). The platform prior drives the choice; PAS refines within a ≤2-tool pool — NOT a data-driven "blind selector" (see `innovation_statement.md`).
2. ⭐ **Tailored tuning + self-acceptance** (adaptive optimization) — adjust configuration by data characteristics, self-evaluate blindly, keep only validated improvements, and revert to default when worse (**zero downside risk**).
3. **Knowing how well it did** (calibration) — blind confidence is calibrated against true quality.

Honest claim = blind runs across functions **match SOTA (not universal beating)**, and beat it where information permits (hippocampus 0.8843>0.863).

## 1. Current status — Phase 24 fully complete (2026-06-22)
| Sub-phase | Status | Output |
|---|---|---|
| **P1 fidelity audit** | ✅ | `phase24_p1_fidelity_audit.md` — fidelity = three gap types (subsampling cap / under-tuned training epochs / under-range); key finding: `--benchmark` only lifts the sampling cap, not epochs |
| **P2 central fidelity resolver** | ✅ | `fidelity_resolver.py` (pure function + 11 tests, zero regression) — `no user override ∧ n_spots≤50k → paper config`; SDD untouched; wired into `run_agent._main_body` |
| **P2.5 optimization agent** | ✅ | `optimization_agent.py` (veto gate → calibrated objective → **accept only beyond margin, else revert to default**, 8 tests); details in `phase24_p2.5_optimization_agent_results.md` |
| **P3 clean full run** | ✅ | `phase24_p3_clean_run_results.md` — 9 benchmarks reproduced on frozen code; cell_type full pipeline; CCI-MOSTA species bug fixed |
| **Calibration evidence (capability #3)** | ✅ | `phase24_calibration_signature.md` + `_unified.md` + `_three_capability_scorecard.md` |

**The git working tree is clean; all outputs of this phase are committed.** Stale outputs/ results cleared (7.7G), tier2 docs 16→9, removed redundant demos + old planning logs.

### 1b. Latest progress (2026-06-25, run4 + VLM wrap-up, freeze-ready)
- **run4 8-dataset reproduction** (`outputs/full_run_4/`, kept locally for reference) re-validates all fixes: SDD dlpfc ARI 0.6477 / starmap 0.5734 beat; cell_type retina 0.8721 / hypo 0.9081 beat STAMapper; CCI-MOSTA pathway-F1 0.4571; honest deconv seqFISH+ JSD 0.1476.
- **Major VLM predictive-visualization overhaul (commit `39e70dd`, full-suite net-zero: 40 baselines / 1764 pass)**: each dataset = a gpt-image-2 **concept image** (realistic tissue + tissue-adaptive geometry [cortex/retina = layered bands, embryo/tumor = regional blocks] + an **abstract gene network** + watermark "NOT MEASURED DATA") + a **deterministic PIL `00_analysis_card.png`** (precisely carrying: the **blind-selected tool** tool_used←tool_candidates, key results, real GRN regulators + cell-type names, confidence, honest disclaimer).
  - **Root-cause accuracy fix**: gpt-image-2 cannot reliably render obscure gene symbols (it once turned Crabp2→Grabp2) → the GRN figure was changed to an **abstract topology (no gene names drawn)**; real regulators (arboreto regulator→target + co-expression, two CSVs) are shown precisely only on the deterministic card.
  - **The scientific record is authoritative via the card + real matplotlib `figures/` + CSV; the gpt-image-2 panels are illustration only.** Verification: names/numbers programmatically checked against the truth for 8/8 datasets; only the seqfish concept image has 1 number-rendering defect (77 vs 71, correct both in the box + the card), not affecting results (results come from the CSV).
- **Temporary configuration (only the current 5 APIs, `.env.local` gitignored, not in global code)**: `SE_IMAGE_SIZE=1536x1024` (API-native 1.5K; change one line when 4K is supported), `SE_IMAGE_PARALLEL=5`, pending-aware (202), `SE_DATASET_CONCURRENCY=2` (2/key safe, 6/key hangs).
- **run19 official 19-dataset benchmark ✅ complete (2026-06-26, 19/19 rc=0, no failures)**: 9 benchmarks **5 beat/match · 3 defensible lags · 1 deferred**. SDD DLPFC-12 blind mean ARI **0.5814>0.557** (blind selection equals oracle on 11/12 slices); SVG **17/18 beat HVG**; cell_type retina 0.874 / hypo 0.8578 (≈STAMapper 0.863, run-to-run variation, run4 was once 0.9081); deconv JSD 0.1476 (honest, 0.064 not chased); CCI-MOSTA 0.4638 (≈89%, accepted); IPMN deferred. **All 153 VLM images verified: cards 18/19 accurate, watermark 19/19, GRN abstract 19/19** (the only genuine defect: the degenerate-SDD "6-domain" fallback on seqfish). Report in `docs/tier2/run19_final_results.md` (+ `outputs/final_19_benchmark/FINAL_REPORT.md`).
- **Next step = R3 calibration breadth** (see §4): extend cell_type/deconv calibration to 5+ datasets/functions → real unlabeled deployment → manuscript.

## 2. Honest metric verdicts (strictly checked against the original papers + targets/)
**AUTHORITATIVE verdict = run19 §1 / `run19_final_results.md`: 5 beat-or-match · 3 lag · 1 deferred.**
(The table below predates run19 and carries run4-era numbers; the **deconv** and **IPMN** rows were
stale-inflated and are corrected to run19 below — honest deconv = 0.1476 (a loss; 0.064 was an offline
target, never the blind result), IPMN = deferred (real SpaCCI 0.50; the old "0.80" was a keyword proxy —
see `cci_integrity_rescore.md`). The earlier "8/9 match/beat" count depended on those two inflated rows.)

| Function/data | Metric | agent | Same-protocol truth | Verdict |
|---|---|---|---|---|
| SDD DLPFC-12 | ARI | 0.5685 (12-slice mean) | GraphST 0.557 | 🟡 match/slightly higher |
| SDD STARmap (mVC) | ARI | banksy 0.5734 | ADEPT 0.594 | 🟡 match |
| cell_type hippocampus | Acc | **0.8837** (full pipeline) | STAMapper 0.863 | ✅ **beats** |
| cell_type retina | Acc | **0.8643** (full pipeline) | DV1 median 0.90 | 🟡 close (single slice −0.036) |
| deconv seqFISH+ | JSD↓ | **0.1476** (run19 blind) | Fig2 SpatialDWLS 0.064 | 🔴 lose (0.064 = offline target, deliberately not chased; NOT the blind result) |
| SVG DLPFC/her2st | downstream ARI | 0.4886 / 0.1301 | both beat HVG | ✅ beat HVG (the paper's core test) |
| CCI IPMN/MOSTA | F1 | **deferred** / 0.4638 (run19) | 0.82 / 0.52 | ⚪ IPMN deferred (real SpaCCI 0.50, positives-only; old "0.80" was a keyword proxy); 🔴 MOSTA lag (claim_ready=False) |

The old "7 beats" was caused by a wrong baseline row + protocol deviation + same-tool category confusion, all retracted. `data/datasets/targets/` itself is correct.

**CCI-MOSTA fix (2026-06-22, 0.21→0.392 +87%)**: root cause = a **species bug** (MOSTA E10.5 is a mouse embryo but used the human CellChat LR
library → `species_match=0` → near-zero recall). Two principled, blind, non-GT levers: ① `--species mouse`; ② lifting the artificial cap (160 cells/24 pairs
→ full 8494×500). pathway-F1: 0.21→0.300 (smoke) → **0.392** (full; P0.556/R0.303). Still −0.13 below 0.52, **no longer deeply chased** —
the remaining gap is a developmental-data recall bottleneck; tuning the threshold to reach 0.52 = GT tuning (leakage red line), and this metric is the weakest contract anyway. Details in `phase24_p3_clean_run_results.md`.

## 3. Evidence for the three capabilities (innovation quantified; GT for scoring only, not for decisions)
- **#1 autonomous GT-free selection** (platform pool + PAS refinement, NOT a smart selector): SDD matches the per-slice oracle 11/12; the pick is driven by the platform prior (see `innovation_statement.md` §2 caveats).
- **#2 self-acceptance**: cell_type/deconv **correctly accept 3/3** (hippocampus +0.42 / retina +0.25 Acc, deconv JSD 0.66→0.48); **SDD reverts to default 12/12 with zero downside** (ceiling locked in).
- **#3 calibration (the crux)**: trustworthy only after offline calibration against GT across datasets, then frozen. **Two traps caught**: ① pooling confound (SDD emb_sil pooled 0.77→within-slice 0.13; PAS is the within-slice optimum at −0.18) ② cross-dataset Goodhart (cell_type js_align hypo✓ retina✗ rejected; coverage/pred_entropy/recon-residual passed). Details in `phase24_calibration_{signature,unified}.md` + `three_capability_scorecard.md`.

## 4. Next phase (R3–R5, targeting NM)
- **R3 — calibration breadth (the NM main thrust, needs new datasets)**: extend cell_type (currently 2 slices) / deconv (currently 1 slice) calibration to **5+ datasets/functions**,
  proving the capability generalizes across datasets. **Need to download new datasets → follow the download protocol** (>2min → stop + give the user a URL manifest). SDD already has 12 slices (breadth sufficient).
- **R4 — real unlabeled deployment + online verification**: blind selection + self-acceptance produce a trustworthy report on real GT-free data + orthogonal biological validation; **new core capability = online verification** (`literature_agent` truly online, querying general methodological knowledge by data characteristics to corroborate blind selection) — **done only on genuinely new data** (no answer online → zero leakage), **never wired into the selection on already-published benchmarks**. Design principles detailed in `full_benchmark_run.md §14`.
- **R5 — manuscript**: manuscript + reproducible package; if the NM bar is not met, fall back to Nat Commun / Genome Biology.

## 5. Hard constraints (strictly enforced)
- **≤2 parallel GPUs** (prevent host reboot), **nohup/background** (prevent disconnection), **commit each phase**.
- **Never**: hand-edit outputs / peek at GT for decisions / swap datasets to game scores / break blind selection / GT threshold tuning (leakage red line).
- **The product must run to completion autonomously**: inspect the product's own outputs → find shortcomings → **fix the code that causes the shortcoming → rerun**; do not write scripts to fill in results for it, do not hand-patch notebooks/reports (= helping it cheat).
- GT is used only **offline, once, across the entire benchmark set** to calibrate blind signals → freeze → 100% blind runs on unfamiliar data. **≠ peeking at answers per dataset.**

## 6. Runtime environment (must read)
- Interpreter: `/home/indulge/envs/spatial-explorer/bin/python3`, `PYTHONPATH=src` (squidpy/instructor/GraphST/torch+cuda).
- How to run: `python3 run_agent.py --dataset <X> --core8-pipeline --benchmark [--reference-h5ad <ref> --reference-label-column celltype] --output-dir <dir>`.
- CCI native trial run: `scripts/run_cci_native_trial.py --tool commot --species <organism> ...` + scoring `scripts/score_cci_pathway_f1.py`.
- DLPFC standard = **12-slice mean** (151507–151676, GT=original_domain). baseline conda: micromamba `legacy_pyg`/`r_spatial`/`modern_pyg`.
- **`vendor/` (4.3G) gitignored** — on a new machine, run `scripts/extract_core5_tool_archives.py` to extract from the 16M archive (or set `SPATIAL_EXPLORER_TOOLS_ROOT`).
- env reproducible package: `/mnt/f/Resource/SpatialExplorer_Core8_Reproducible_Package_20260621/` (16GB, **do not delete**). `E:\data`=`/mnt/e/data` has a data/ backup.
- **data↔tool decoupled**: tool resources are built into `src/spatial_explorer/resources/`; `data/` can now be deleted/swapped, needed only when reproducing benchmarks (cell_type/deconv need the user's `--reference-h5ad`). Details in `docs/ARCHITECTURE_DATA_SEPARATION.md`.

## 7. Key files
- Product: `run_agent.py`, `agents/{orchestrator,planner_agent,analyst_agent,tool_fidelity}.py`,
  `agent_runtime/{fidelity_resolver,optimization_agent,selection_shadow_ranking,biology_markers}.py`, `ground_truth.py` (compute_pas).
- Tests: `pytest tests/test_optimization_agent.py` (8) `tests/test_fidelity_resolver.py` (11); full suite `pytest` (configured in pyproject).

## 8. docs/tier2 document map (9 files)
| Document | Contents |
|---|---|
| **HANDOFF.md** | This file — the single relay entry point |
| phase24_p1_fidelity_audit.md | P1: per-tool actual-vs-paper-config audit |
| phase24_p2.5_optimization_agent_results.md | P2/P2.5: fidelity resolver + optimization agent results and arguments |
| phase24_p3_clean_run_results.md | P3: 9-benchmark frozen-code reproduction results + CCI-MOSTA fix |
| phase24_three_capability_scorecard.md | Three-capability native-metric scorecard |
| phase24_calibration_unified.md | Capability #3: cross-function calibration evidence overview |
| phase24_calibration_signature.md | Capability #3: SDD calibration signature (pooled vs within-slice) raw analysis |
| benchmark_9_datasets.md | 9-benchmark metric definitions/verdicts (authoritative) |
| **run19_final_results.md** | **run19 official 19-dataset final results + all 153 VLM images verified (authoritative)** |
| benchmark_9_wiring_checklist.md | 9-benchmark wiring reference |
| **evolution/SUMMARY.md** | **Evolution campaign (2026-06-30): selector is platform-adaptive+pool-optimal; evolution = grow toolbox + wire calibration. Read first for the "limits & evolution" paper section** |
| evolution/E1_evolution.md | Selection-ceiling + toolbox-growth + cross-suite (E1/E2) raw analysis |
| evolution/E3_calibration.md | Blind-signal calibration (E3) + confidence-gap (E5) |
| gpt_image2_resolution_map.md | gpt-image-2 discrete-size map + the 2K-default / 4K-opt-in / no-upscale rule |
| v2_recheck_results.md | v2 re-check: retina/hypo now beat STAMapper; other 7 benchmarks code-unchanged |
