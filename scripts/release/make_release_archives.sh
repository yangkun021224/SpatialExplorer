#!/usr/bin/env bash
# Build the release archives that reproduce this version (see REPRODUCE.md).
# Usage: scripts/release/make_release_archives.sh <tag> <out_dir>
# Archives whose name starts with SE_repo_ unpack into the repository; SE_home_ archives unpack into $HOME.
# Each archive is written to <name>.tar.zst.part and renamed only once complete, and an existing archive is skipped, so
# the script can be rerun after an interruption.
set -euo pipefail
TAG="$1"
OUT="$2"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
H="$HOME"
ZSTD="${ZSTD:-zstd}"
ZOPT="${ZOPT:--T12 -6}"
mkdir -p "$OUT"

# Never shipped: API keys, tokens, Git metadata of third-party sources, package caches, REPL logs.
EXCLUDES=(--exclude='.env.local' --exclude='.env.local.*' --exclude='*/huggingface/token' --exclude='*/huggingface/stored_tokens'
          --exclude='.netrc' --exclude='*/.git' --exclude='.julia/logs' --exclude='*/__pycache__')

pack() {   # pack <name> <anchor dir> <paths...>
    local name="$1" anchor="$2"; shift 2
    local dest="$OUT/$name.tar.zst"
    if [ -f "$dest" ]; then echo "$(date +%T) skip $name (exists)"; return; fi
    echo "$(date +%T) pack $name"
    tar -C "$anchor" "${EXCLUDES[@]}" "${EXTRA_EXCLUDES[@]}" -cf - "$@" | "$ZSTD" $ZOPT -q -o "$dest.part"
    mv "$dest.part" "$dest"
    echo "$(date +%T) done $name $(du -h "$dest" | cut -f1)"
}
EXTRA_EXCLUDES=()

# 1. Code: the tagged tree, plus the full history as a git bundle (the GitHub repository is private).
if [ ! -f "$OUT/SE_code_$TAG.tar.gz" ]; then
    git -C "$REPO" archive --format=tar.gz --prefix=SpatialExplorer/ -o "$OUT/SE_code_$TAG.tar.gz" "$TAG"
    git -C "$REPO" bundle create "$OUT/SE_code_history_$TAG.bundle" master --tags
fi

# 2. Tool sources that are not in git.
pack SE_repo_toolsrc "$REPO" vendor vendored baselines/tools_src baselines/envs/locks docker/core5/vendor

# 3. Data (129 GB), in three parts.
pack SE_repo_data_benchmarks "$REPO" data/benchmarks
pack SE_repo_data_functions  "$REPO" data/functions
pack SE_repo_data_misc       "$REPO" data/README.md data/_records data/derived data/references data/targets data/tools

# 4. Results: the verified baseline, and the evidence behind the headline table.
pack SE_repo_results_final19 "$REPO" outputs/final_19_benchmark_20260928
mapfile -t EVIDENCE < <(cd "$REPO" && ls -d outputs/* | grep -v -E '^outputs/(final_19_benchmark_20260928|lane_scheduler)$')
pack SE_repo_results_evidence "$REPO" "${EVIDENCE[@]}"

# 5. Environments inside the repository. SCRIPro's two reference files are the same bytes as
#    data/functions/grn/tools/runtime_resources/SCRIPro_references/*.h5 (hard links); REPRODUCE.md links them back.
EXTRA_EXCLUDES=(--exclude='.venvs/scripro_uv310/lib/python3.10/site-packages/lisa/data/hg38_1000_2.0.h5'
                --exclude='.venvs/scripro_uv310/lib/python3.10/site-packages/lisa/data/mm10_1000_2.0.h5')
pack SE_repo_env_venvs "$REPO" .venvs/stamapper .venvs/scripro_uv310 .venvs/paperbest_tf_py310 .venvs/scenicplus
EXTRA_EXCLUDES=()

# 6. Environments under $HOME.
pack SE_home_env_main   "$H" envs/spatial-explorer .local/share/uv/python/cpython-3.10.20-linux-x86_64-gnu \
                             .local/share/uv/python/cpython-3.10-linux-x86_64-gnu \
                             .local/share/uv/python/cpython-3.11.15-linux-x86_64-gnu \
                             .local/share/uv/python/cpython-3.11-linux-x86_64-gnu
pack SE_home_env_uvtools "$H" envs/celloracle_env envs/deepcell_env envs/scenicplus_env
EXTRA_EXCLUDES=(--exclude='miniforge3/pkgs' --exclude='miniforge3/envs/deepaden' --exclude='miniforge3/envs/dgt'
                --exclude='miniforge3/envs/smrtnet' --exclude='miniforge3/envs/smrtnet_u'
                --exclude='miniforge3/envs/spacedeconv-env')
pack SE_home_env_conda  "$H" miniforge3 envs/spatialexplorer_r_qc_bioconda2
EXTRA_EXCLUDES=()
pack SE_home_env_R      "$H" R/library .Renviron envs/spatialexplorer_r46_toolfix_lib envs/spatialexplorer_r46_toolfix_minlib .cache/R
pack SE_home_env_julia  "$H" julia-1.10.5 .julia
pack SE_home_models     "$H" .cache/huggingface/hub/models--MICS-Lab--novae-human-0 \
                             .cache/huggingface/hub/models--MICS-Lab--novae-mouse-0 .celltypist

# 7. Checksums.
(cd "$OUT" && sha256sum SE_* > SHA256SUMS.txt)
echo "$(date +%T) all archives written to $OUT"
