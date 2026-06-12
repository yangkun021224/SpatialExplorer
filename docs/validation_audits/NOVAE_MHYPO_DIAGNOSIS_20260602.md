# Novae MHypo Diagnosis 2026-06-02

## Scope

Dataset: `benchmarkst_mhypo_0_04`

Question: whether low `novae_domains` scores in the guarded representative run are an orchestration regression or a Novae/tool-configuration fit issue.

## Baseline Evidence

- Standalone baseline log: `outputs/overnight_20260601/logs/baseline_benchmarkst_mhypo_0_04_novae.log`
- Standalone Novae result: ARI `0.0677`, NMI `0.1604`, PAS `0.153243`
- Guarded representative run: `outputs/verify_guarded_downstream_benchmarkst_mhypo_0_04_max6_final_noscout_20260602/`
- Guarded Novae result: ARI `0.1058`, NMI `0.1942`, PAS `0.177114`
- Guarded BANKSY result on the same run: ARI `0.4304`, NMI `0.5644`, PAS `0.046101`

Interpretation: Novae is low in both standalone and agent paths, so this is not a new orchestration regression.

## Parameter Sweep

Diagnostic script and outputs:

- `outputs/diagnose_novae_mhypo_20260602/diagnose_novae_mhypo.py`
- `outputs/diagnose_novae_mhypo_20260602/coord_stats.json`
- `outputs/diagnose_novae_mhypo_20260602/novae_mhypo_param_sweep.csv`
- `outputs/diagnose_novae_mhypo_20260602/novae_mhypo_param_sweep_top20.csv`

Coordinate nearest-neighbor distances:

- p50 `33.50`
- p75 `40.69`
- p90 `47.04`
- p95 `51.02`
- p99 `60.28`
- max local 10-NN distance `118.07`

Novae default Delaunay graph warned about a maximum neighbor edge of `1652.2` versus mean `29.1`, so radius/kNN alternatives were tested.

Best sweep rows:

| Graph setting | Assignment | Actual clusters | ARI | NMI | PAS |
|---|---:|---:|---:|---:|---:|
| `delaunay=False, n_neighs=10` | `resolution=0.5` | 5 | `0.1058` | `0.1846` | `0.159257` |
| `delaunay=False, n_neighs=10` | `resolution=0.8` | 7 | `0.1014` | `0.1787` | `0.197522` |
| `radius=60.28` | `resolution=1.0` | 10 | `0.0966` | `0.1731` | `0.372085` |
| `radius=60.28` | `resolution=0.8` | 7 | `0.0957` | `0.1726` | `0.325620` |
| default | `n_domains=8` | 8 | `0.0677` | `0.1604` | `0.153243` |

## Root-Cause Assessment

- Spatial graph tuning removes the extreme-edge warning, but does not materially improve ARI/NMI.
- `resolution` sweep performs slightly better than `n_domains`, matching Novae's warning for zero-shot mode, but the best result is still only ARI `0.1058`.
- Local HuggingFace cache contains `MICS-Lab/novae-human-0` only. The mouse checkpoint was not locally available during the overnight baseline and triggered a network/client failure before fallback to human.
- The MHypo panel has only `155` genes, and Novae reported only `18` highly variable genes. This targeted-panel setting is a likely poor fit for the current zero-shot Novae checkpoint.

## Decision

Do not modify the Novae runner based on this sweep: no tested parameter setting provides a meaningful improvement over the current guarded result.

For `benchmarkst_mhypo_0_04` and similar targeted MERFISH panels, report `banksy_domains` as the primary domain column. Keep `novae_domains` only as secondary/tool-comparison evidence unless a valid mouse checkpoint or a stronger Novae protocol is later verified.
