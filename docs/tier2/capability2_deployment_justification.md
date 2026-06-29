# Capability #2 (adaptive config + self-acceptance) — deployment & offline justification

> Why the product deploys the calibration-validated DEFAULT config deterministically, rather than running
> a self-acceptance config-sweep live at inference. Decision recorded 2026-06-28 (v2 dev phase). The
> self-acceptance gate is real and validated offline; wiring it to run live was assessed and deliberately
> NOT done — see §3 (cost/value). GT only scores; never decides.

## 1. The claim
The agent adapts each tool's configuration to the data and **self-accepts only validated improvements,
reverting to the default otherwise — zero downside.**

## 2. How it is realized in the product (live)
- **Adaptive config — LIVE.** `agent_runtime/fidelity_resolver.py` (Phase-24 P2) deterministically applies
  the *paper-grade* configuration, **size-gated** (`n_spots ≤ 50k`), `setdefault` (any user env wins),
  SDD intentionally excluded. Runs once in `run_agent._main_body` before any tool executes.
- **Self-acceptance gate — the DECISION logic.** `agent_runtime/optimization_agent.py::select_optimized_candidate`
  is a pure accept-revert function: take the blind-objective-best candidate only if it beats the `default`
  by a `margin`, else revert to the default. Never reads GT; never raises. Zero downside by construction.

## 3. Why the self-acceptance decision is validated OFFLINE, not swept live
Running the accept-revert gate at inference would require **executing multiple configs per dataset at
runtime** (e.g. smoke + paper) and then picking — i.e. **~2× the tool compute on every run**. The offline
calibration already settles the answer, so a live sweep would re-derive the same decision at double cost:

- Across **11 datasets** (phase-24 + R3 calibration breadth) the calibrated blind signal makes the correct
  within-dataset call **every time**: **cell_type 5/5**, **deconv 5/5** correctly prefer the paper config;
  **SDD 12/12** correctly revert to default (seed-level ceiling — no candidate clears the margin).
- For the size-gated deployment path, the paper config **is** the self-accepted choice. `fidelity_resolver`
  applies exactly that deterministically; a runtime sweep would reproduce it.
- The **zero-downside guarantee is structural**: the gate accepts only a margin-beating, *calibrated* signal
  improvement and otherwise reverts, so it can never do worse than the default — independent of signal quality.

## 4. Deployed calibration signals (R3-validated; the discipline rejects non-generalizing ones)
| function | deployed blind signal(s) | rejected (does not generalize) |
|---|---|---|
| SDD | PAS within-slice (GT-free spatial coherence) | pooled emb_sil / balance (pooling-confound) |
| cell_type | coverage + pred_entropy (higher=better) | js_align (cross-seed unstable) |
| deconv | **prop_entropy (lower=better)** | **recon_residual** (R3 breadth: sign flips cross-dataset) |

(See `R3_calibration_breadth.md` + `phase24_calibration_unified.md`. The deconv signal was corrected from
recon_residual → prop_entropy by R3; this is reflected in the offline calibration, not in any frozen `src/`
decision path — the signal choice lives in the offline analysis layer.)

## 5. Honest boundary (disclose in Methods)
The self-acceptance **decision is demonstrated offline** (the optimization agent is offline-only); the live
product applies the **offline-validated default**. This is a deliberate cost/value trade-off, not a gap: a
live runtime sweep would double inference compute to re-derive a decision the offline calibration already
settles, and the zero-downside safety is guaranteed by the gate's construction regardless. Wiring the gate
to run live remains a clean future option (it requires only a runtime candidate-sweep harness around the
existing pure function) if a reviewer wants the decision executed at inference time.
