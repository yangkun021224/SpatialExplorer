# Environment snapshots (2026-09-28)

Exact package lists of the 13 environments the code references, taken from the machine that ran the full baseline
(`outputs/final_19_benchmark_20260928`), for reproducing it. Environments on that machine that the code does not
reference (deepaden, dgt, smrtnet, smrtnet_u, spacedeconv-env) are not listed.

| File | Environment | How it was listed |
|---|---|---|
| `spatial-explorer.pip.txt` | `~/envs/spatial-explorer` (main, Python 3.11) | `pip freeze` |
| `<env>.conda.txt` | conda envs under `~/miniforge3/envs` (r_spatial, cellcharter_env, modern_pyg, legacy_pyg, mender_env, nicheformer_env) and `~/envs/spatialexplorer_r_qc_bioconda2` | `conda list --export` |
| `r_spatial.R_packages.tsv` | R packages in r_spatial, including those installed from inside R | `installed.packages()` |
| `<env>.packages.txt` | uv venvs celloracle_env, deepcell_env, scenicplus_env | `importlib.metadata` |
| `spatialexplorer_r46_toolfix_*.R_packages.tsv` | R library folders used through `R_LIBS` | each package's DESCRIPTION |

The June 2026 archive `SpatialExplorer_2_env.tar.gz` predates BANKSY (pybanksy), the BASS R setup and cellcharter_env;
restore from these lists, or refresh the archive, to reproduce this version.
