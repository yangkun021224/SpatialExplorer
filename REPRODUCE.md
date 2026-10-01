# Reproducing SpatialExplorer (release `freeze-release-20260930-p1`)

Two levels are supported:

1. **Check every reported number from the saved results.** This needs no GPU and no API key and takes minutes.
2. **Rerun the 19-dataset baseline from the raw data.** This takes about a day on one GPU and needs an LLM API key.

## What you need

- Linux x86_64. The baseline machine ran Ubuntu 22.04 on WSL2; `docs/env/system.txt` has the full snapshot.
- For level 2:
  - an NVIDIA GPU with about 24 GB (the baseline used an RTX 4090);
  - at least 64 GB RAM (one Stereo-seq section peaks near 26 GB, so datasets run one at a time);
  - system R 4.6.0 with `Rscript` on `PATH`;
  - an LLM API key for the agent, written into `.env.local` (copy `.env.local.example`).
- About 700 GB of free disk to unpack everything, `tar` and `zstd`.

## The archives

All archives are in the release's Google Drive folder (link in `README.md`), together with `SHA256SUMS.txt`. Check
them first:

```bash
sha256sum -c SHA256SUMS.txt
```

| Archive | Unpack into | Contents |
|---|---|---|
| `SE_code_freeze-release-20260930-p1.tar.gz` | anywhere; creates `SpatialExplorer/` (called `$REPO` below) | the code at the release tag |
| `SE_code_history_freeze-release-20260930-p1.bundle` | optional | full git history (`git clone <bundle>`) |
| `SE_repo_toolsrc.tar.zst` | `$REPO` | third-party tool sources that are not in git (`vendor/`, `vendored/`, `baselines/tools_src/`, …) |
| `SE_repo_data_benchmarks.tar.zst`, `SE_repo_data_functions.tar.zst`, `SE_repo_data_misc.tar.zst` | `$REPO` | `data/`: every dataset a reported result uses (117 datasets, all present), the other registered datasets, references and paper targets |
| `SE_repo_results_final19.tar.zst` | `$REPO` | `outputs/final_19_benchmark_20260928`, the verified 19-dataset baseline |
| `SE_repo_results_evidence.tar.zst` | `$REPO` | the other `outputs/` directories the headline table and its checks read |
| `SE_repo_env_venvs.tar.zst` | `$REPO` | `.venvs/` environments: STAMapper, SCRIPro, GPcounts, SCENIC+ fallback |
| `SE_home_env_main.tar.zst` | `$HOME` | the main environment `~/envs/spatial-explorer` and the uv Python interpreters it uses |
| `SE_home_env_uvtools.tar.zst` | `$HOME` | `~/envs/{celloracle_env, deepcell_env, scenicplus_env}` |
| `SE_home_env_conda.tar.zst` | `$HOME` | `~/miniforge3` with the six project conda environments, and `~/envs/spatialexplorer_r_qc_bioconda2` |
| `SE_home_env_R.tar.zst` | `$HOME` | the R user library `~/R/library`, `~/.Renviron`, the R 4.6 library folders, `~/.cache/R` |
| `SE_home_env_julia.tar.zst` | `$HOME` | Julia 1.10.5 and `~/.julia` (Baysor only; no reported result uses it) |
| `SE_home_models.tar.zst` | `$HOME` | Novae checkpoints and CellTypist models |

Unpack:

```bash
tar -xzf SE_code_freeze-release-20260930-p1.tar.gz              # -> SpatialExplorer/
REPO=$PWD/SpatialExplorer
for a in SE_repo_*.tar.zst; do tar -C "$REPO" -I zstd -xf "$a"; done
for a in SE_home_*.tar.zst; do tar -C "$HOME" -I zstd -xf "$a"; done
# SCRIPro's two reference files ship once, in data/; link them back into its environment:
L=$REPO/.venvs/scripro_uv310/lib/python3.10/site-packages/lisa/data
R=$REPO/data/functions/grn/tools/runtime_resources/SCRIPro_references
ln -f "$R/hg38_scripro.h5" "$L/hg38_1000_2.0.h5" && ln -f "$R/mm10_scripro.h5" "$L/mm10_1000_2.0.h5"
```

**About environment paths.** The code finds every environment relative to `$HOME`, or through
`SPATIAL_EXPLORER_ENVS_ROOT`, `SPATIAL_EXPLORER_CONDA_ROOT`, `SPATIAL_EXPLORER_CONDA` and
`SPATIAL_EXPLORER_HOST_PYTHON` (`src/spatial_explorer/env_paths.py`). The environments themselves are not
relocatable: the uv venvs and conda prefixes record the absolute path they were built at, `/home/indulge/...`. Either
make that path point at your home (`sudo ln -s "$HOME" /home/indulge`), or rebuild the environments from the exact lists
in `docs/env/` (see `docs/env/README.md` for the few entries that need care).

Python's user site (`~/.local/lib/pythonX.Y`) is switched off for everything the pipeline starts:
`run_agent.py` and `scripts/release/activate.sh` set `PYTHONNOUSERSITE=1`. The tools' conda environments are not
venvs, so otherwise they would load whatever other software has pip-installed into `~/.local`, which the archives do
not contain. Check every environment with `python scripts/release/quick_env_check.py` (about 2 min, no network).

Then activate:

```bash
source "$REPO/scripts/release/activate.sh"
```

## Level 1: check the reported numbers (minutes, no GPU, no API key)

```bash
python scripts/verify_run19.py outputs/final_19_benchmark_20260928
# -> VERIFIED: 19/19 complete, DLPFC 12 slices equal to the deployed-path replay (mean ARI 0.5544)

python scripts/headline_table.py --deconv-root outputs/full_20260923_deconv_spatialdwls_sb \
    --deconv-json outputs/full_20260923_o1_ensemble.json --deconv-rule l2 \
    --svg-json outputs/full_20260923_o2_svg_ensemble.json --sdd-json outputs/o3b_sdd_consensus.json \
    --sdd-v3-json outputs/o3b_sdd_consensus_v3.json --sdd-v4-json outputs/o3b_sdd_consensus_v4.json \
    --sdd-v4b-json outputs/o3b_sdd_consensus_v4b.json \
    --sdd-deployed-json outputs/sdd_deployed_path_20260927/results.json --out /tmp/headline.md
diff docs/tier2/headline_table.md /tmp/headline.md     # no output: identical
```

The ensembles behind the table can be recomputed from the saved per-tool predictions. Each command below was checked
on 2026-09-30: its output is byte-identical to the shipped file. Each one rewrites that file in `outputs/`; pass a
different `--tag` to the spatial-domain script to write elsewhere.

```bash
python scripts/optimization/o1_deconv_ensemble.py --final    # deconvolution L2: PCC 0.8479, JSD 0.2888
python scripts/optimization/o2_svg_ensemble.py --final       # SVG ensemble and plan
# Spatial domains, one run per headline row. Name the pool explicitly: without --pool the script takes every tool
# complete on all 12 slices, and tools finished after a row was computed would change it.
E=scripts/optimization/o3_sdd_consensus_eval.py
python $E --final --pool banksy,deepst,graphst,novae,sedr,spagcn,stagate                         # v2  (0.5361)
python $E --final --pool graphst,stagate,banksy,cellcharter,bass --tag v3                        # v3  (0.5345)
python $E --final --pool graphst,stagate,banksy,cellcharter,bass_bst --max-k 1 --tag v4          # v4  (0.5547)
python $E --final --pool graphst_bst,stagate,banksy,cellcharter,bass_bst --max-k 1 --tag v4b     # v4b (0.5491)
```

The deployed-path row (0.5544) comes from `scripts/optimization/sdd_deployed_path.py`, which replays the agent's
spatial-domain step on the 12 DLPFC slices. It needs a GPU, and it is what `verify_run19.py` compares against.

## Level 2: rerun the 19-dataset baseline (about a day on one GPU)

```bash
cp .env.local.example .env.local      # fill in your own LLM endpoint and key
RUN19_OUT=$REPO/outputs/rerun_19 RUN19_EXTRA_ARGS=--no-predict-visual PYTHONPATH=src \
    python scripts/run19_driver.py    # serial; <key>.DONE markers let an interrupted run resume
python scripts/verify_run19.py outputs/rerun_19
```

Expect small differences from the shipped baseline. GPU kernels are not bit-reproducible: STAGATE and CellCharter
vary between runs even with the same seed, and GraphST can too. STAMapper's accuracy moved by 0.005–0.008 between
the baseline's own runs. The agent's LLM calls can change its written explanations, and for functions without a
bundled ensemble plan also its tool choices. For this reason `verify_run19.py` compares DLPFC to the replay with a tolerance of
5e-5; on other hardware, compare the means with the headline table instead.

## Not included

- Data for 31 legacy registry entries (e.g. `dlpfc_151507`, `xenium_breast_idc`, `mosta_e14.5`). They point to the
  layout used before the 2026-09-21 data reorganisation (`data/datasets/...`), and no reported result uses them. The
  DLPFC slices the paper uses are the `dlpfc1515xx_visium` entries, which are included.

- The pathology foundation-model weights in `tools/`. No pipeline step uses them, and several are gated on
  HuggingFace, so they cannot be redistributed. Download them from their model cards if you need
  `scripts/smoke_test_all_tools.py`.
- API keys.
- Environments on the baseline machine that belong to other projects.

Scripts outside the ones named here are development tools and may still assume the baseline machine's directory
layout.
