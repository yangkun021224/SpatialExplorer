# SpatialExplorer — Task Plan (forward-looking · after the 2026-06-26 run19 wrap-up)

> Current status, metric verdicts, three-capability evidence → see `docs/tier2/HANDOFF.md` (the single relay entry point).
> This file keeps only the **north star + hard constraints + completed-phase summary + forward plan (R3–R5)**. Historical detail is in the git history.

## 0. North star
The product = an autonomous LLM agent that runs 8 functions end-to-end on unfamiliar data / no GT / no leaderboard. Metrics are a "certificate" of capability.
Targeting **Nature Methods**: the selling point = three blind capabilities (tool selection / tailored tuning + self-acceptance / calibration), with the honest claim "match SOTA, beat it where information permits, and safely revert to default where not".

## 1. Hard constraints (must not be violated)
- ≤2 parallel GPUs (prevent reboot), nohup (prevent disconnection), commit each phase.
- Never: hand-edit outputs / peek at GT for decisions / swap datasets to game scores / break blind selection / GT threshold tuning (leakage red line).
- The product runs to completion autonomously: fix "the code that causes the shortcoming" → rerun; no patches, no hand-filling results.
- GT only calibrates blind signals offline, once, across the entire benchmark set → freeze → 100% blind runs on unfamiliar data.
- Download >2min → stop, give the user a URL manifest (download protocol).

## 2. Completed (Phase 24, 2026-06-22)
- **P1 audit / P2 fidelity resolver / P2.5 optimization agent / P3 clean full run / calibration evidence** — all ✅.
- Metrics: 8/9 match/beat/approach; CCI-MOSTA after the species bug fix 0.21→0.392 (+87%).
- Three capabilities quantified: #1 oracle-recovery 95.9% + beat 3/6; #2 self-acceptance 3/3 correct + SDD 12/12 zero downside; #3 calibration caught two traps (pooling confound / cross-dataset Goodhart).
- See `docs/tier2/HANDOFF.md` §1–3 + the 9 evidence documents.

## 2b. Completed (run4+VLM+run19 wrap-up, 2026-06-26)
- **run4 (8 datasets) reproduction + major VLM predictive-visualization overhaul ✅**; **freeze tag `freeze-run19-20260625` (fe5d25c)**.
- **run19 official 19-dataset benchmark ✅ (19/19 rc=0, no failures; self-healing supervisor ran to completion, MOSTA had one gateway hang → cleared and reran cleanly)**: 9 benchmarks **5 beat/match · 3 defensible lags · 1 deferred**; DLPFC-12 blind mean ARI 0.5814>0.557 (blind selection equals oracle on 11/12 slices); SVG 17/18 beat HVG; cell_type retina 0.874/hypo 0.8578; deconv JSD 0.1476; CCI-MOSTA 0.4638.
- **All 153 VLM images verified**: cards 18/19 accurate, watermark 19/19, GRN abstract 19/19 (the only defect: the degenerate-SDD "6-domain" fallback on seqfish). See `docs/tier2/run19_final_results.md`.

## 3. Forward plan (R3–R5, targeting NM)
### R3 — calibration breadth (★ current next step, needs new datasets)
- Goal: extend cell_type (currently 2 slices) / deconv (currently 1 slice) calibration to **5+ datasets/functions**, proving cross-dataset generalization (SDD already has 12 slices, sufficient).
- Deliverables: a unified multi-function calibration signature figure (NM money figure) + a per-function oracle-recovery-rate/Spearman table.
- **Blocker**: need to download new cell_type and deconv datasets with reference/GT → follow the download protocol, give the user a manifest first.

### R4 — real unlabeled deployment + orthogonal validation
- Blind selection + self-acceptance produce a trustworthy report on real GT-free data; corroborated with orthogonal biological evidence (markers/pathways/known interactions).

### R5 — manuscript + reproducible package
- Manuscript (three capabilities = methodological innovation) + reproducible-package wrap-up. Fallback: Nat Commun / Genome Biology.

## 4. Awaiting the user's decision
- R3's specific dataset selection + download (the user sets the direction / provides the data).
- Whether to wire the calibrated signals (coverage/entropy/recon-residual) into the product's live flow (integration risk vs marginal value, not required).

## 5. Error log (lessons learned)
- The old "7 beats" = a wrong baseline row + protocol deviation (SVG best-of-two) + same-tool category confusion → all retracted.
- Hand-patching notebooks / writing scripts to fill in prediction figures = helping the product cheat → corrected, switched to "fix code + rerun".
- Pooled correlation is a trap (emb_sil pooled 0.77 → within-slice 0.13) → calibration must be done at decision granularity (within-dataset).
