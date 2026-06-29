# deconvolution N-member averaging consensus — design & justification (v2 optimization #2)

> Extends the validated ct_consensus pattern to DECONVOLUTION. DSTG (TensorFlow GCN) has UNSEEDED weight
> init → real run-to-run variance; we run N members and deploy the **element-wise MEAN of the N proportion
> matrices** (renormalized) — a variance-reduction ensemble. Twin of `ct_consensus_design.md`. GT only
> scores. Status: implemented + tested; verification on SpatialBenchmarking pending §6.

## 1. Problem
DSTG's TF weight init is unseeded (no `set_random_seed` call anywhere in the GCN path; the lone token at
`deconvolution_adapters.py:959` is an alias assignment, not a call). So a single DSTG run is one stochastic
draw. Empirical probe (3× at a FIXED seed, sb_dataset12, epochs=200): run-to-run JSD **0.1321**, per-spot
proportion swings up to **0.29**. That init coin-flip lands directly in the deployed deconvolution number.

## 2. The lever
Run DSTG N times (default N=5) and deploy the **element-wise mean** of the N proportion matrices (spots ×
cell types), renormalized so rows stay on the simplex. Members diverge via the unseeded TF init (a per-member
seed adds pseudo-spot/bootstrap diversity but is not required). The per-spot **cross-member variance** is a
GT-free confidence analog (low variance = high agreement).

## 3. Why it is legitimate (same red lines as ct_consensus)
| Red line | How satisfied |
|---|---|
| Uniform, not target-tuned | averaging a stochastic regressor is dataset-agnostic; applied to every DSTG run |
| Never reads GT | the mean is over predicted proportions; GT touched only at scoring |
| No tuning toward JSD 0.064 | N and the mean are generic; no target enters the code |
| Not best-of-N | the MEAN combines N→1; it ties the luckiest single member but cannot exceed it (which would require GT) |

## 4. Honest expectation
PRIMARY win = **reproducibility** — it eliminates the ~0.13-JSD init coin-flip, replacing a per-run lottery
with a stable deployed number. SECONDARY = a small, consistent JSD improvement over the *expected* single run
(beats mean-of-members; probe ~0.01). It is **not** a JSD-leaderboard jump and is sold as variance
elimination, consistent with calibrated-honesty.

## 5. Implementation (grounded)
- File: `src/spatial_explorer/core5/deconvolution_adapters.py`.
- Pure `proportion_consensus(members) -> (consensus, confidence)`: align on member[0] index+cols,
  element-wise mean, renorm rows; confidence carries per-spot `mean_member_variance`. Unit-tested without TF.
- Loop in `_run_original_gcn_deconvolution_adapter`: env `SPATIAL_EXPLORER_DECONV_N_MEMBERS` (default 5);
  **N=1 reproduces the legacy single-run path exactly**. N>1 → members in `out_dir/member_i/`, deploy the mean
  via the existing `_write_deconvolution_contract` + a `dstg_consensus_confidence.v1.csv`; quorum ≥2 survivors.
  This also covers SD2 (shared code path) for free.
- Tests: `tests/test_deconv_consensus.py` (7 — averages NOT best-of, renorm, confidence, single-member,
  N-member loop, N=1 passthrough).

## 6. Results — VERDICT: ACCEPT (2026-06-28; `scripts/deconv_consensus_verify.py`, N=5, paper epochs=200)
| dataset | member JSD mean | SD | **consensus (deployed)** | Δ vs mean | vs best member |
|---|---|---|---|---|---|
| sb_dataset10 | 0.4953 | 0.027 | **0.4717** | −0.0236 | 0.4717 > min 0.4547 |
| sb_dataset11 | 0.5565 | 0.036 | **0.5476** | −0.0089 | 0.5476 > min 0.4847 |
| sb_dataset12 | 0.4123 | 0.022 | **0.3674** | −0.0449 | **beats best member (min 0.3923)** |
| sb_dataset13 | 0.4554 | 0.020 | **0.4283** | −0.0271 | 0.4283 > min 0.4173 |
| sb_dataset14 | 0.3863 | 0.012 | **0.3683** | −0.0180 | **beats best member (min 0.3718)** |

**Uniformity gate → ACCEPT**: consensus JSD < member_mean on ALL 5 datasets (lower = better). The consensus
beats the *average* member by 0.009–0.045 JSD everywhere, and beats even the *best* member on 2/5 — a strong
variance-reduction signature (cleaner than ct_consensus, because DSTG is more stochastic than STAMapper, member
SD 0.012–0.036). The per-spot `mean_member_variance` confidence is emitted (0.0025–0.011 across datasets).

Honest reading: PRIMARY win is reproducibility — each dataset's deployed number is now a stable consensus
instead of a single draw from a member spread of SD 0.012–0.036. SECONDARY = a consistent JSD improvement over
the expected single run. We do NOT report best-of-N. DEPLOYED default N=5 (already the deployed default).

## 7. Scope note
Twin of ct_consensus (cell_type). Together they show the **blind variance-reduction consensus generalizes
across functions** (majority-vote for discrete cell-type labels; averaging for continuous proportions), each
with a GT-free per-unit confidence. Neither chases a forbidden target.
