#!/usr/bin/env bash
# Check release archives after they are written: every archive decompresses completely (zstd verifies its content
# checksum), no file that could hold a credential is inside, the SCRIPro references are not duplicated into the
# environment archive, and each archive holds the top-level paths it should.
# Usage: scripts/release/verify_release_archives.sh <out_dir> [<tag>]
set -uo pipefail
OUT="$1"
TAG="${2:-freeze-release-20260930-p1}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
ZSTD="${ZSTD:-zstd}"
LISTS="${LISTS:-$REPO/outputs/release_lists}"   # member listings, kept out of the upload folder
mkdir -p "$LISTS"
# Files that hold private credentials. Not *.pem or credentials.py: every environment ships public CA bundles
# and client-library sources with those names.
FORBIDDEN='(^|/)(\.env\.local(\.bak[^/]*)?|\.netrc|\.git-credentials|\.pypirc|id_rsa|id_ed25519|id_ecdsa)$|huggingface/(token|stored_tokens)$'
fail=0
bad() { echo "PROBLEM: $*"; fail=1; }

expect_top() {   # expect_top <list file> <paths...>: each path must start at least one member
    local list="$1"; shift
    for p in "$@"; do grep -q -m1 -E "^(\./)?${p}(/|$)" "$list" || bad "$(basename "$list" .txt): no member under $p"; done
}

for a in "$OUT"/SE_*.tar.zst; do
    name="$(basename "$a" .tar.zst)"
    list="$LISTS/$name.txt"
    if ! "$ZSTD" -dcq "$a" | tar -tf - > "$list"; then bad "$name: decompress or tar listing failed"; continue; fi
    n=$(wc -l < "$list")
    [ "$n" -gt 0 ] || bad "$name: empty"
    hits=$(grep -c -E "$FORBIDDEN" "$list")
    [ "$hits" -eq 0 ] || bad "$name: $hits member(s) look like credentials: $(grep -E "$FORBIDDEN" "$list" | head -3 | tr '\n' ' ')"
    echo "ok $name: $n members"
done

L="$LISTS"
expect_top "$L/SE_repo_toolsrc.txt" vendor vendored baselines/tools_src
expect_top "$L/SE_repo_data_benchmarks.txt" data/benchmarks
expect_top "$L/SE_repo_data_functions.txt" data/functions
expect_top "$L/SE_repo_data_misc.txt" data/derived data/references data/targets
expect_top "$L/SE_repo_results_final19.txt" outputs/final_19_benchmark_20260928
expect_top "$L/SE_repo_results_evidence.txt" outputs/full_20260923 outputs/tool_matrix_20260923 outputs/sdd_deployed_path_20260927
expect_top "$L/SE_repo_env_venvs.txt" .venvs/stamapper .venvs/scripro_uv310 .venvs/paperbest_tf_py310 .venvs/scenicplus
expect_top "$L/SE_home_env_main.txt" envs/spatial-explorer .local/share/uv/python/cpython-3.11.15-linux-x86_64-gnu
expect_top "$L/SE_home_env_uvtools.txt" envs/celloracle_env envs/deepcell_env envs/scenicplus_env
expect_top "$L/SE_home_env_conda.txt" miniforge3/envs/cellcharter_env miniforge3/envs/r_spatial envs/spatialexplorer_r_qc_bioconda2
expect_top "$L/SE_home_env_R.txt" R/library .Renviron envs/spatialexplorer_r46_toolfix_minlib
expect_top "$L/SE_home_env_julia.txt" julia-1.10.5 .julia
expect_top "$L/SE_home_models.txt" .cache/huggingface/hub/models--MICS-Lab--novae-human-0 .celltypist

# The SCRIPro references ship once, in the data archive.
grep -q "lisa/data/hg38_1000_2.0.h5" "$L/SE_repo_env_venvs.txt" && bad "SCRIPro hg38 reference duplicated into SE_repo_env_venvs"
grep -q "SCRIPro_references/hg38_scripro.h5" "$L/SE_repo_data_functions.txt" || bad "SCRIPro hg38 reference missing from the data archive"
# Environments of other projects and the conda package cache stay out.
grep -q -E "^miniforge3/(pkgs|envs/(deepaden|dgt|smrtnet|smrtnet_u|spacedeconv-env))/" "$L/SE_home_env_conda.txt" \
    && bad "SE_home_env_conda holds the package cache or another project's env"

# Code archive and history bundle.
gzip -t "$OUT/SE_code_$TAG.tar.gz" || bad "code archive is not a valid gzip"
tar -tzf "$OUT/SE_code_$TAG.tar.gz" > "$L/SE_code.txt" || bad "code archive listing failed"
grep -q -E "$FORBIDDEN" "$L/SE_code.txt" && bad "code archive holds a credential-like file"
echo "ok SE_code_$TAG: $(wc -l < "$L/SE_code.txt") members"
git -C "$REPO" bundle verify "$OUT/SE_code_history_$TAG.bundle" > /dev/null 2>&1 || bad "history bundle does not verify"
echo "ok SE_code_history_$TAG bundle"

# Checksums cover every archive.
for a in "$OUT"/SE_*; do grep -q " $(basename "$a")\$" "$OUT/SHA256SUMS.txt" || bad "$(basename "$a") is not in SHA256SUMS.txt"; done

[ "$fail" -eq 0 ] && echo "ALL ARCHIVES VERIFIED" || echo "VERIFICATION FOUND PROBLEMS"
exit "$fail"
