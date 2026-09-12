# Pre-registrations

Each file here fixes an experiment's unit, statistic and accept/reject criteria
**before** the experiment ran. They were drafted in `.planning/`, which is
gitignored as transient scratch — and a pre-registration that is not in version
control cannot demonstrate that it preceded the result it constrains. They are
copied here verbatim so the commit date is the evidence.

| File | Question | Status |
|---|---|---|
| `sdd_consensus_seeds.md` | Does a GraphST 5-seed majority-vote consensus beat a single draw on DLPFC-12? | criteria fixed, not yet run to completion |
| `sdd_consensus_pool_ensemble.md` | Does graphst×5 + stagate×5 inside the existing Visium pool beat 0.5813? | criteria fixed, not yet run |
| `svg_consensus_median_rank.md` | Does multi-tool median-rank SVG consensus raise downstream ARI over SPARK-X alone? | criteria fixed, not yet run |

The rule these share: the unit is fixed (all twelve DLPFC sections, no slice
picking), the statistic never changes after seeing results, best-of-N is never
reported, and ground truth appears only at the final scoring step — never in a
seed, a vote, a pool membership rule or a parameter.
