# Why a direct GraphST re-run does not reproduce run19 — resolved

Written 2026-09-12, while verifying the repository state before freezing the baseline.

## The discrepancy

Re-running GraphST directly through `scripts/run_baseline.run_graphst` gave numbers
well below the run19 blind results:

| section | direct re-run | run19 blind | gap |
|---|---|---|---|
| dlpfc151507 | 0.4531 | 0.492 | −0.039 |
| dlpfc151508 | 0.4826 | 0.497 | −0.014 |
| dlpfc151509 | 0.4736 | 0.510 | −0.036 |

Three sections, all lower, none higher. That pattern is not seed noise around a
common mean — it is a systematic offset, so something about the two procedures
differed. The run also emitted `WARNING: adata.X seems to be already
log-transformed`, which pointed suspicion at the input normalisation.

## The cause

**The normalisation was a red herring. The deployed GraphST is not a single run.**

`AnalystAgent._runtime_code_template_override("graphst", …)` — the template the
agent actually executes — runs **five restarts** with seeds 0–4 and keeps the one
with the lowest PAS:

```python
_gst_seeds = [... os.getenv('SPATIAL_EXPLORER_GRAPHST_SEEDS', '0,1,2,3,4') ...]
for _seed in _gst_seeds:
    ...
    _pas = _compute_pas(_labels, _gst_sp).get('pas')
    print(f'GRAPHST_RESTART: seed={_seed} pas={_pas:.4f} ...')
    if _gst_best is None or _pas < _gst_best[0]:
        _gst_best = (_pas, list(_labels), list(_ag.obs_names), _seed)
print(f'GRAPHST_SELECTED: seed={_gst_best[3]} pas={_gst_best[0]:.4f} '
      f'of {len(_gst_seeds)} restarts (blind PAS-best)')
```

`scripts/run_baseline.run_graphst` takes a single `seed` argument and runs once.
**I was comparing one draw against a blind best-of-five.** The gap is what that
comparison is worth, not a defect in either path.

## Evidence from the frozen run19 artefacts

Every one of the twelve DLPFC sections recorded the selection line, and the winning
seed is not always the same one — so this is a live selection, not a fixed seed
dressed up as a search:

| section | selected | section | selected |
|---|---|---|---|
| 151507 | seed=1 pas=0.0085 | 151669 | seed=0 pas=0.0063 |
| 151508 | seed=3 pas=0.0096 | 151670 | seed=4 pas=0.0077 |
| 151509 | seed=0 pas=0.0098 | 151671 | seed=4 pas=0.0056 |
| 151510 | seed=4 pas=0.0094 | 151672 | seed=4 pas=0.0039 |
| 151673 | seed=0 pas=0.0186 | 151674 | seed=0 pas=0.0151 |
| 151675 | seed=3 pas=0.0121 | 151676 | seed=3 pas=0.0125 |

All twelve say `of 5 restarts (blind PAS-best)`. Seeds 0, 1, 3 and 4 all win
somewhere; seed 0 alone would have been wrong on eight of twelve.

## Is best-of-five a red-line violation?

No, and the distinction matters enough to state precisely.

The forbidden thing is selecting on ground truth — picking the restart with the
best ARI, or tuning anything toward a target metric. **The selector here is PAS,
computed from labels and coordinates only.** Ground truth is not read at this
point in the pipeline and cannot be. The procedure is the same blind-selection
principle the whole system rests on, applied within a tool instead of between
tools.

What it does mean is that the deployed configuration **must be described as
"GraphST, 5 restarts, blind PAS-best"** wherever the DLPFC numbers appear — never
as "GraphST". Reporting it as a single run would overstate reproducibility for
anyone trying to repeat it, which is exactly the confusion this document exists to
end.

## Consequence for the reproduction recipe

A direct re-run that intends to reproduce run19 must run all five seeds and select
on PAS. `scripts/run_baseline.run_graphst(adata, n_clusters, seed)` is a
single-member call and reproduces a *member*, not the pipeline.

## Consequence for pre-registration #1

`docs/tier2/prereg/sdd_consensus_seeds.md` asked whether a five-seed consensus
beats "a single draw". **The deployed baseline was never a single draw**, so that
contrast was mis-specified. A correction is recorded at the top of that file. The
honest question is narrower: does *majority-vote consensus over the five* beat
*PAS-best of the five*, which is a comparison between two ways of using the same
five members rather than five-versus-one.
