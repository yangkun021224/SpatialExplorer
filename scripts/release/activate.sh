# Activate the SpatialExplorer environment from wherever the repository was unpacked.
# Usage: source scripts/release/activate.sh
# The same settings as the baseline machine's .wsl_activate.sh, without its absolute project path.

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export SPATIAL_EXPLORER_ROOT="$REPO"
export PYTHONUTF8=1
export PYTHONUNBUFFERED=1
export PYTHONPATH="$REPO/src:$REPO/vendored"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export QT_QPA_PLATFORM=offscreen
export DASK_DATAFRAME__QUERY_PLANNING=True
# The tools' conda environments must not load packages from ~/.local (see isolate_user_site in env_paths.py).
export PYTHONNOUSERSITE=1
# Julia is only needed for Baysor (segmentation); no reported result uses it.
[ -d "$HOME/julia-1.10.5/bin" ] && export PATH="$HOME/julia-1.10.5/bin:$PATH"
# The main interpreter; SPATIAL_EXPLORER_ENVS_ROOT moves every uv environment at once (see src/spatial_explorer/env_paths.py).
source "${SPATIAL_EXPLORER_ENVS_ROOT:-$HOME/envs}/spatial-explorer/bin/activate"
cd "$REPO"
echo "[SpatialExplorer] root=$REPO python=$(command -v python)"
