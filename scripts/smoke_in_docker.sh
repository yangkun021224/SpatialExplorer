#!/usr/bin/env bash
# Run the connectivity smoke harness inside each Docker image.
#
# For each image, mounts the repo as /workspace, runs the smoke harness with
# the install_methods that the image actually owns, and writes a per-image
# JSON report to baselines/docs/SMOKE_<image>.json.
#
# Usage:
#   ./scripts/smoke_in_docker.sh                # all 10 images
#   ./scripts/smoke_in_docker.sh main r_spatial # just these
#
# Assumes images have been built (baselines/docker/docker-compose.yml, docker/core5/docker-compose.yml).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

OUT_DIR="baselines/docs"
mkdir -p "$OUT_DIR"

# Image → (env_name, install_methods_to_test)
declare -A IMAGE_METHODS=(
    [core5_python]="core5"
    [core5_r]="core5"
    [main]="pip,github,vendored,local_weights,binary,rust_cargo"
    [cellcharter]="pip"
    [modern_pyg]="pip,github,vendored"
    [legacy_pyg]="pip,github,vendored"
    [mender]="github"
    [nicheformer]="pip"
    [r_spatial]="R_github,R_bioconductor,R_cran"
    [celloracle]="isolated_uv_venv"
    [scenicplus]="isolated_uv_venv"
    [scripro]="isolated_uv_venv"
    [dictys]="pip"
    [deepcell]="isolated_uv_venv"
)

# Image → tool ID filter substring (so cellcharter only tests cellcharter, not the
# whole pip tail). For main, no filter — test everything.
declare -A IMAGE_FILTER=(
    [cellcharter]="cellcharter"
    [modern_pyg]="deepst|sedr|staligner"
    [legacy_pyg]="ccst|const|spaceflow"
    [mender]="mender"
    [nicheformer]="nicheformer"
    [celloracle]="celloracle"
    [scenicplus]="scenicplus"
    [scripro]="scripro"
    [dictys]="dictys"
    [deepcell]="mesmer"
)

# Image → docker image tag
declare -A IMAGE_TAG=(
    [core5_python]="spatialexplorer/core5-python:latest"
    [core5_r]="spatialexplorer/core5-r:latest"
    [main]="spatialexplorer/baselines-main:latest"
    [cellcharter]="spatialexplorer/baselines-cellcharter:latest"
    [modern_pyg]="spatialexplorer/baselines-modern_pyg:latest"
    [legacy_pyg]="spatialexplorer/baselines-legacy_pyg:latest"
    [mender]="spatialexplorer/baselines-mender:latest"
    [nicheformer]="spatialexplorer/baselines-nicheformer:latest"
    [r_spatial]="spatialexplorer/baselines-r_spatial:latest"
    [celloracle]="spatialexplorer/baselines-celloracle:latest"
    [scenicplus]="spatialexplorer/baselines-scenicplus:latest"
    [scripro]="spatialexplorer/baselines-scripro:latest"
    [dictys]="spatialexplorer/baselines-dictys:latest"
    [deepcell]="spatialexplorer/baselines-deepcell:latest"
)

if [[ $# -gt 0 ]]; then
    IMAGES=("$@")
else
    IMAGES=(main cellcharter modern_pyg legacy_pyg mender nicheformer r_spatial celloracle scenicplus scripro dictys deepcell)
fi

# Pick the right interpreter inside the image: main uses /opt/spatial-explorer/bin/python,
# the rest use conda run via their env.
get_py() {
    local img="$1"
    case "$img" in
        main) echo "/opt/spatial-explorer/bin/python" ;;
        core5_python) echo "python" ;;
        core5_r) echo "python" ;;
        r_spatial) echo "conda run -n r_spatial --no-capture-output python" ;;
        cellcharter) echo "conda run -n cellcharter_env --no-capture-output python" ;;
        modern_pyg) echo "conda run -n modern_pyg --no-capture-output python" ;;
        legacy_pyg) echo "conda run -n legacy_pyg --no-capture-output python" ;;
        mender) echo "conda run -n mender_env --no-capture-output python" ;;
        nicheformer) echo "conda run -n nicheformer_env --no-capture-output python" ;;
        celloracle) echo "conda run -n celloracle_env --no-capture-output python" ;;
        scenicplus) echo "conda run -n scenicplus_env --no-capture-output python" ;;
        scripro) echo "conda run -n scripro_env --no-capture-output python" ;;
        dictys) echo "conda run -n dictys_env --no-capture-output python" ;;
        deepcell) echo "conda run -n deepcell_env --no-capture-output python" ;;
        *) echo "python" ;;
    esac
}

for img in "${IMAGES[@]}"; do
    tag="${IMAGE_TAG[$img]:-}"
    if [[ -z "$tag" ]]; then
        echo "[smoke_in_docker] unknown image: $img — skipping"
        continue
    fi
    if ! docker image inspect "$tag" >/dev/null 2>&1; then
        echo "[smoke_in_docker] image not built: $tag — skipping"
        continue
    fi
    methods="${IMAGE_METHODS[$img]}"
    filter="${IMAGE_FILTER[$img]:-}"
    py="$(get_py "$img")"
    out_file="$OUT_DIR/SMOKE_${img}.json"
    md_file="$OUT_DIR/SMOKE_${img}.md"

    if [[ "$img" == "core5_python" ]]; then
        echo ""
        echo "================================================================"
        echo "[smoke_in_docker] image=$img tag=$tag core5 smoke"
        echo "================================================================"
        docker run --rm \
            --entrypoint "" \
            -e MPLBACKEND=Agg \
            -e QT_QPA_PLATFORM=offscreen \
            -v "$REPO_ROOT:/workspace:rw" \
            -v "$REPO_ROOT/data/datasets:/workspace/data/datasets:ro" \
            -v "$REPO_ROOT/data/derived:/workspace/data/derived:rw" \
            -v "$REPO_ROOT/outputs:/workspace/outputs:rw" \
            -w /workspace \
            "$tag" \
            python scripts/run_core5_smoke.py --out-root outputs/core5_smoke_docker_python
        continue
    fi

    if [[ "$img" == "core5_r" ]]; then
        echo ""
        echo "================================================================"
        echo "[smoke_in_docker] image=$img tag=$tag R probe"
        echo "================================================================"
        docker run --rm \
            --entrypoint "" \
            -v "$REPO_ROOT:/workspace:rw" \
            -v "$REPO_ROOT/data/datasets:/workspace/data/datasets:ro" \
            -v "$REPO_ROOT/data/derived:/workspace/data/derived:rw" \
            -v "$REPO_ROOT/outputs:/workspace/outputs:rw" \
            -w /workspace \
            "$tag" \
            R --version
        continue
    fi

    args=(--methods "$methods" --out "/workspace/$out_file" --md "/workspace/$md_file")
    if [[ -n "$filter" ]]; then
        args+=(--filter "$filter")
    fi

    echo ""
    echo "================================================================"
    echo "[smoke_in_docker] image=$img tag=$tag methods=$methods filter=${filter:-<none>}"
    echo "================================================================"
    docker run --rm \
        --entrypoint "" \
        -v "$REPO_ROOT:/workspace:rw" \
        -w /workspace \
        "$tag" \
        $py scripts/smoke_test_all_tools.py "${args[@]}"
done

echo ""
echo "[smoke_in_docker] All requested images tested."
echo "Per-image reports written to $OUT_DIR/SMOKE_<image>.json"
