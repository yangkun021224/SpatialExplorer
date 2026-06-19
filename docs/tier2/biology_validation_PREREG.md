# Plan A — Biology Weak-Supervision Selection: PRE-REGISTRATION

> **Written 2026-06-19, BEFORE the full 12-slice results are computed.** The point of
> pre-registering is to fix the decision rule and the in-sample/held-out split *before*
> seeing the held-out numbers, so the criterion cannot be overfit to them post-hoc.
> The verdict doc (`biology_validation.md`) will report results against THIS rule verbatim.

## Hypothesis
`biology-select` — pick the candidate clustering whose ARI-agreement with a **literature
marker pseudo-labeling** (Maynard-2021 DLPFC cortical-layer markers → per-spot argmax layer)
is highest — is a **robust, out-of-sample net-positive blind selector** for SDD, versus the
current criterion `pas-select` (pick the lowest-PAS candidate). It is legitimate weak
supervision: a real analyst uses known marker genes; the marker set never looks at GT labels.

## Data
- 12 DLPFC slices × 8 GraphST seeds; per-candidate signal panel
  {pas, emb_sil, expr_sil, marker, balance} + biology-agreement `mbio` + true ARI.
- **True ARI is EVALUATION-ONLY** — never an input to any selector.
- **Marker set is a FIXED literature prior** (`LAYER_MARKERS` in `tier2_objective_biology.py`),
  never tuned to these slices.

## Splits — declared now, before held-out results exist
- **In-sample (ORIGINAL 4)** — criterion was developed on these: `151507, 151510, 151669, 151676`.
- **Held-out (NEW 8)** — the honest test: `151508, 151509, 151670, 151671, 151672, 151673, 151674, 151675`.
- **K-stratum** (marker-set coverage differs):
  - K=7 full cortex (L1–L6+WM): sample-1 + sample-3 = `151507/508/509/510/673/674/675/676`.
  - K=5 sample-2 (no L1/L2; the 6-layer marker set over-covers): `151669/670/671/672`.

## SOTA anchors (fairness redline)
Only 6 of 12 slices have a verified in-repo BenchmarkST per-slice best (same protocol/ARI impl).
The other 6 are left `None` — **never fabricated**. `#beat-SOTA` is reported ONLY over the
anchored slices. Anchors: 507=.508, 508=.571, 510=.496, 669=.541, 673=.638, 676=.586.

## Decision rule — pre-committed

### Primary (evaluated on the HELD-OUT NEW 8)
- **P1 (non-inferiority/gain):** `mean ARI(biology-select) ≥ mean ARI(pas-select) − 0.005`.
- **P2 (direction consistency):** `spearman(mbio, ARI) > 0` on **≥ 6 / 8** held-out slices.

### Secondary (trap avoidance, all 12)
- **S1 (no new traps):** no slice where `biology-select < pas-select` by **> 0.03**.
- **S2 (stratified honesty):** K=7 and K=5 reported separately; a K-specific win is a
  *conditional* result, not a global one.

## Outcomes — pre-committed (no post-hoc redefinition)
- **A — clean win** (P1 ∧ P2 ∧ S1, holds on BOTH K strata):
  → ship biology-agreement as the product's **primary blind SDD selector**; the per-tissue
  marker panel is **supplied by the LLM agent** (embodies "Agent uses knowledge to optimize");
  PAS retained as tiebreaker/fallback. Then re-run the 6-slice SDD gate for non-regression.
- **B — conditional win** (helps K=7 but not K=5, OR P1 holds but P2 marginal):
  → ship as a **GATED selector**: use biology-agreement only when a confident tissue-appropriate
  marker panel exists AND K matches expected cortical layering; else fall back to PAS.
  Still a valid "Agent picks the right criterion per data" story.
- **C — does not generalize** (P1 fails on held-out, OR S1 violated):
  → **do NOT ship as selector.** Record as honest evidence that *strengthens* the quantified
  blind-selection ceiling (even external knowledge has bounded blind lift). Keep PAS. Shift
  innovation weight to the deployment/capability axis. This is a legitimate result, not a failure.

## Anti-overfitting commitments
- Marker set frozen — no per-slice tuning, no adding markers after seeing results.
- Hybrid PAS+biology criteria (z-score blends) are **reported but NOT allowed to override** the
  primary decision — on the 4-slice study they reintroduced the PAS traps; the held-out NEW-8
  test is the sole arbiter.
- No fabricated SOTA for the 6 unanchored slices.
- Whatever the outcome (A/B/C), it gets written up honestly — a negative result is published as
  ceiling evidence, not buried.
