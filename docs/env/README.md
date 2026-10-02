# Environment snapshots (2026-09-28, completed 2026-09-30)

These are the exact package lists of every environment the code uses, taken on the machine that ran the full baseline
(`outputs/final_19_benchmark_20260928`). `system.txt` records that machine: Ubuntu 22.04 on WSL2, an RTX 4090, R 4.6.0,
Julia 1.10.5, uv 0.11.7 and conda 26.3.2. The binary archives described in `REPRODUCE.md` contain the same
environments; these lists let you rebuild them on another machine.

Environment locations are no longer written into the code. Defaults are relative to `$HOME`, and
`SPATIAL_EXPLORER_ENVS_ROOT`, `SPATIAL_EXPLORER_CONDA_ROOT`, `SPATIAL_EXPLORER_CONDA` and
`SPATIAL_EXPLORER_HOST_PYTHON` override them (see `src/spatial_explorer/env_paths.py`).

## Used by the code

| Environment (default location) | Kind | Used for | Package list |
|---|---|---|---|
| `~/envs/spatial-explorer` | uv venv, Python 3.11 | main analysis interpreter | `spatial-explorer.pip.txt` |
| `~/envs/celloracle_env` | uv venv, 3.10 | CellOracle (GRN) | `celloracle_env.packages.txt` |
| `~/envs/deepcell_env` | uv venv, 3.10 | DeepCell | `deepcell_env.packages.txt` |
| `~/envs/scenicplus_env` | uv venv, 3.11 | SCENIC+ (needs multiome input; not deployable on these data) | `scenicplus_env.packages.txt` |
| `<repo>/.venvs/stamapper` | uv venv, 3.11 | STAMapper (cell type; the headline row) | `venvs_stamapper.packages.txt` |
| `<repo>/.venvs/scripro_uv310` | uv venv, 3.10 | SCRIPro (GRN candidate) | `venvs_scripro_uv310.packages.txt` |
| `<repo>/.venvs/paperbest_tf_py310` | uv venv, 3.10 | GPcounts (SVG) | `venvs_paperbest_tf_py310.packages.txt` |
| `<repo>/.venvs/scenicplus` | uv venv, 3.11 | SCENIC+ fallback interpreter | `venvs_scenicplus.packages.txt` |
| `~/miniforge3/envs/{cellcharter_env, legacy_pyg, modern_pyg, mender_env, nicheformer_env, r_spatial}` | conda | CellCharter, PyG tools, MENDER, Nicheformer, R spatial tools | `<env>.conda.txt`, `<env>.conda-explicit.txt` |
| `~/envs/spatialexplorer_r_qc_bioconda2` | conda prefix | R QC tools | `spatialexplorer_r_qc_bioconda2.conda.txt`, `.conda-explicit.txt` |
| `~/envs/spatialexplorer_r46_toolfix_{lib,minlib}` | R library folders | R 4.6 tools via `R_LIBS` | `spatialexplorer_r46_toolfix_*.R_packages.tsv` |
| `~/R/library` + `~/.Renviron` (`R_LIBS_USER`) | R user library for system R 4.6.0 | every R tool run through `Rscript` | `home_R_library.R_packages.tsv` (678 packages) |
| `r_spatial` R packages installed from inside R | R | | `r_spatial.R_packages.tsv` |
| `~/julia-1.10.5` + `~/.julia` | Julia 1.10.5 | Baysor (segmentation); no reported result uses it | `julia_v1.10.Project.toml`, `julia_v1.10.Manifest.toml` |

The uv venvs link to uv-managed interpreters in `~/.local/share/uv/python` (CPython 3.10.20 and 3.11.15), and the
archives include them. `*.conda-explicit.txt` lists every package by URL and MD5 (`conda create -n <env> --file <list>`). About 680 of the
URLs point to the mirror the baseline machine used (`https://mirrors.bfsu.edu.cn/anaconda/cloud/`). Outside China,
replace that prefix with `https://conda.anaconda.org/`: the packages are the same, and the MD5s verify them.
`venvs_r_qc_bioconda.conda*.txt` are empty: that prefix has no package records, and only the smoke-test script uses it.

## Rebuilding caveats
- `spatial-explorer.pip.txt` has three entries that cannot be installed on another machine as written:
  - `celloracle` and `scgco` are editable installs of source folders that no longer exist. Both are unused: CellOracle
    runs in `celloracle_env`, and scGCO is imported from `vendor/core5_tools/svg/...`. Skip both lines.
  - `somoclu` was installed from a local wheel. Install `somoclu==1.7.6` from PyPI instead.
  - The `spatial_explorer` line is the project itself: `pip install -e .` from the code archive.
- `scripro_uv310` needs `lisa/data/{hg38,mm10}_1000_2.0.h5`. These are the same files as
  `data/functions/grn/tools/runtime_resources/SCRIPro_references/{hg38,mm10}_scripro.h5` (hard-linked on the baseline
  machine). The environment archive leaves them out; `REPRODUCE.md` shows how to link them back.

## Python's user site
The conda environments are not venvs, so Python adds the user site `~/.local/lib/pythonX.Y` to their path. On the
baseline machine, other software had pip-installed 185 packages into `~/.local/lib/python3.10` since May 2026. The two
Python 3.10 environments loaded them first: modern_pyg (DeepST, SEDR, STAligner) took numpy from there, and
huggingface_hub 2.0.0 (installed 2026-09-30) broke `import nicheformer`. None of the 19 final runs used a tool from
those two environments. Since release `-p1`, `run_agent.py` sets `PYTHONNOUSERSITE=1` before any kernel or tool
starts (`env_paths.isolate_user_site`), so the environments run exactly as archived.

## Present on the baseline machine but not used
- Environments for other projects: deepaden, dgt, smrtnet, smrtnet_u, spacedeconv-env.
- `<repo>/.venvs/r_qc_bioconda`: no pipeline code names it; only `scripts/smoke_test_all_tools.py` does.
- `<repo>/.venvs/r_qc_bioc318`: an empty directory, which `core5/qc_adapters.py` uses as its default extra R library
  path (`SPATIAL_EXPLORER_R_QC_LIB`).
- `<repo>/.venv` and `<repo>/.venvs/{istbench_scib_py311, paperbest_graphst_py311, paperbest_py311}`: nothing referenced
  them, and they were deleted on 2026-10-02.
- `tools/`: pathology foundation-model weights. Only `scripts/smoke_test_all_tools.py` loads them, several are gated on
  HuggingFace, and they are not redistributed.
