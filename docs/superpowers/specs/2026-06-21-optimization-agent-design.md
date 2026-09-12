# Optimization Agent — design spec (Phase 24 P2.5)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> **Status:** self-approved under the 2026-06-21 10h autonomous mandate (user authorized
> "proceed to the next step directly, no intervention needed"). User to review on return. Supersedes the interactive-approval
> gate of the brainstorming skill (user instruction > skill).
> **Grounded in:** `docs/tier2/phase24_p1_fidelity_audit.md` (P1), the P2 resolver, the SDD
> machinery map + S1 calibration (see `docs/tier2/phase24_calibration_signature.md`).

## 1. Purpose
Deliver the product's capability #2 (**data-adaptive tuning + self-acceptance** — adaptive config selection
with blind self-acceptance) and #3 (**calibration**): a blind, data-adaptive `{tool × config}`
selector that picks the candidate a **calibrated blind objective** prefers, accepts it **only if
it beats a default by a margin** (else **reverts to default → zero downside**), and **logs every
decision** as calibration evidence.

## 2. The reframing that shapes this design (from S1)
S1 re-ran the 12-slice DLPFC objective study. **SDD seed/signal selection is ceiling-locked:**
the current `pas_min` already achieves mean ARI 0.5685 (3/6 beat SOTA) ≈ ORACLE 0.5930, and **no
blind signal/composite beats it** (emb_sil has the best pooled rho +0.769 but per-slice sign-flips
→ worse selection). Therefore:
- The optimization Agent **cannot "improve" SDD** — that is a *proven* ceiling, not a tuning gap.
- Its value on SDD = the **safe accept/revert framework** (it must *revert to default* there,
  demonstrating zero-downside + respecting the ceiling — capability #3 honesty).
- Its **improvement** value lives on the **fidelity axis** (deconv/cell_type config), where the
  P1 audit proved large config sensitivity (epochs 2 vs 200; smoke-ref vs full-ref → 0.48 vs 0.88).

So the deliverable is a **function-agnostic framework**, demonstrated two ways: SDD = safe/ceiling
control; fidelity-axis = headroom improvement.

## 3. Core component — a PURE function (testable, no GPU/LLM)
`agent_runtime/optimization_agent.py`:

```
@dataclass Candidate:  id:str; config:dict; signals:dict[str,float]; meta:dict  # meta: k, n_domains, n_obs
@dataclass ObjectiveSpec: weights:dict[str,float]; directions:dict[str,int]  # +1 higher-better, -1 lower-better
@dataclass Decision: accepted_id:str; reverted:bool; basis:str; default_id:str;
                     scores:dict[str,float]; vetoed:dict[str,str]; margin:float; log:list[dict]

select_optimized_candidate(candidates, default_id, objective, *, margin, veto) -> Decision
```

**Algorithm:**
1. **Veto gate** — drop degenerate candidates (blind-decidable only): K outside `[k_min,k_max]`,
   collapsed (≤1 effective cluster), or extreme imbalance (largest cluster > `max_frac`). Record reason.
2. **Calibrated score** — composite `score(c) = Σ_s weight[s] · direction[s] · z(signal[s])` over the
   surviving set, using the frozen `ObjectiveSpec`. (SDD: weights={pas:1.0}, dir={pas:-1} — S1 says
   PAS-min is best; emb_sil reserved as a documented secondary, weight 0 until it earns its keep.)
3. **Rank** survivors by score (best = highest composite).
4. **Accept/revert (the net-new piece)** — let `best` = top survivor, `default` = the default candidate.
   Accept `best` **iff** `score(best) − score(default) ≥ margin` AND `default` was not itself vetoed;
   else **revert to `default`**. `margin` is the calibrated near-tie noise band (SDD: ~0.02, matching
   the existing `_select_best_domain_col` band / `pas_biology_select` 0.012, derived from inter-seed noise).
5. **Provenance** — `Decision.log` records every candidate's signals, z-scores, composite, veto reason,
   the margin test, and accepted-vs-reverted + basis (`blind_objective` | `reverted_default` | `default_vetoed`).

**Iron rules enforced by construction:** ① blind-only (signals never include GT); ② search is the
caller's small mechanistic candidate set (function does not brute-force); ③ margin-accept; ④ full log.

## 4. Calibration & honesty
- The `ObjectiveSpec` + `margin` are **frozen offline** from `objective_study.json` (S1) — GT (ARI) is
  used **only** to choose/weight signals and size the margin, **then frozen**. At run time the function
  sees only blind signals. This is the plan's honesty boundary (GT offline-once, never per-dataset).
- Calibration is **already implemented + auditable** via `scripts/tier2_objective_analyze.py`
  (reproduces the S1 per-signal Spearman + selection-ARI table from `objective_study.json` — no new
  tool needed). The **frozen SDD objective** is therefore:
  `ObjectiveSpec(weights={'pas': 1.0}, directions={'pas': -1})` with `margin = 0.02` (PAS units;
  matches the existing near-tie band in `_select_best_domain_col` / `pas_biology_select`).
  `emb_sil` is documented as a secondary signal (best pooled rho +0.769) but kept at **weight 0**
  until it demonstrably beats PAS-min selection — S1 shows it does **not**, so PAS-min stands.

## 5. Generality — the fidelity-axis demonstration
Same function, different candidates/signals:
- candidates = `{smoke_config, paper_config}` for a tool (e.g. cell_type STAMapper smoke vs full-ref).
- signals = marker self-consistency / prediction-confidence entropy (cell_type) or reconstruction
  residual (deconv) — blind.
- Expected: the blind signal prefers `paper_config` (which has higher *true* accuracy), so the Agent
  **accepts paper_config** → demonstrates self-acceptance improving results where headroom exists, and
  validates P1/P2 (fidelity matters) with a blind detector. Signal calibration for these is a
  follow-on (needs their own offline study); scoped as the stretch demo.

## 6. Integration (staged; framework first)
- **Now (S2/S3):** ship the pure function + calibration tool + validate on `objective_study.json`
  replay (no new runs). This is the complete, self-contained core deliverable.
- **Later (S4+):** minimal wiring — the restart loops (`analyst_agent.py:2843/3675`) emit candidates;
  `orchestrator._select_best_domain_col:2375` delegates the accept/revert to this function (it already
  assembles per-column PAS/biology). Keep the existing behaviour as the `default`, so wiring is
  zero-downside by construction.

## 7. Testing (TDD)
Pure-function unit tests: veto drops degenerate (bad K / collapsed / imbalanced); accept when margin
beaten; revert when within margin; revert when default is the best; default-vetoed path; provenance
completeness; **SDD replay on `objective_study.json` never regresses vs `pas_min`** (the zero-downside
guarantee, on real data). No GPU/LLM in tests.

## 8. Honest expected outcomes
- **SDD-DLPFC:** Agent ≈ current pipeline + safety; mostly reverts to default; **does not beat the
  ceiling** (and says so). This is a *correct* result, not a failure.
- **Fidelity axis:** Agent accepts paper-config and improves true metrics where the audit predicts
  headroom — the capability-#2 "win," with a blind detector (capability #3).
- The pair = the defensible narrative: **improves where headroom exists, provably safe where it doesn't.**
