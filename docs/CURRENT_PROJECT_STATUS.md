# SpatialExplorer — Current Project Status

Updated: **2026-06-22** (Phase 24 complete + phase wind-down/cleanup).

> **Single resume doc: `docs/tier2/HANDOFF.md`** (positioning, metric verdict, three-capability
> evidence, runtime, forward plan). This page is a one-paragraph snapshot only.

## Where the project is

The product is a blind LLM agent that runs the 8 core spatial-transcriptomics functions end-to-end on
**novel data with no ground truth**. Benchmarks are a **capability certificate**, not the goal. The
innovation is three blind capabilities: **(1) tool selection, (2) adaptive config + self-acceptance
(zero downside), (3) calibration.**

**Phase 24 is complete** (P1 fidelity audit → P2 resolver → P2.5 optimization Agent → P3 clean run →
calibration evidence). **Honest metric verdict: 8/9 match-or-beat-or-close**; CCI-MOSTA was the lone
"far-lag" and a real **species bug** fix took it 0.21 → 0.392 (+87%), now only −0.13 from target.
cell_type-hypothalamic beats STAMapper (0.8837 > 0.863). The earlier "7 supers" was retracted after a
rigorous cross-check; the defensible claim is **"blind selection matches SOTA, beats where information
allows, safely reverts where it can't."**

Honesty boundary (non-negotiable): GT is used **once, offline, across the whole benchmark set** to
calibrate/freeze the blind acceptance signals, then never again; novel-data runs are 100% blind.

## Next

R3 — calibration breadth (scale cell_type/deconv calibration to 5+ datasets; **needs new dataset
downloads → download protocol**) → R4 real unlabeled deployment → R5 manuscript. See
`docs/tier2/HANDOFF.md` §4 and `task_plan.md`.
