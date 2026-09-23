#!/usr/bin/env bash
# Build the Berglund et al. std-poisson deconvolution binary from the vendored
# source and install it, self-contained, next to that source:
#
#   vendor/core5_tools/deconvolution/std-poisson-master/install/{bin/std,lib/*.so*}
#
# The deconvolution adapter resolves that path by default
# (SPATIAL_EXPLORER_BERGLUND_STD_BINARY overrides it).
#
# Needs: cmake, g++, Armadillo (system libarmadillo-dev is fine) and a Boost
# with compiled iostreams/regex/system/log/filesystem/unit_test_framework/
# program_options/serialization/date_time/thread. The system Boost on this
# machine is headers-only, so by default this uses the conda-forge boost-cpp
# package already extracted in the local package cache (no download). Every
# non-system library the binary loads is copied into install/lib, so the
# result keeps working if that cache is cleaned.
#
# Usage: scripts/build_berglund_std.sh [BOOST_ROOT] [ICU_ROOT]
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS_ROOT="${SPATIAL_EXPLORER_TOOLS_ROOT:-$REPO_ROOT/vendor/core5_tools}"
SRC="$TOOLS_ROOT/deconvolution/std-poisson-master/std-poisson-master"
PREFIX="$TOOLS_ROOT/deconvolution/std-poisson-master/install"
BOOST_ROOT="${1:-$HOME/miniforge3/pkgs/boost-cpp-1.78.0-h2c5509c_4}"
ICU_ROOT="${2:-$HOME/miniforge3/pkgs/icu-73.2-h59595ed_0}"

[ -f "$SRC/CMakeLists.txt" ] || { echo "std-poisson source not found: $SRC" >&2; exit 1; }
[ -d "$BOOST_ROOT/lib" ] || { echo "Boost not found: $BOOST_ROOT" >&2; exit 1; }

BUILD_DIR="$(mktemp -d)"
trap 'rm -rf "$BUILD_DIR"' EXIT

cmake -S "$SRC" -B "$BUILD_DIR" -DCMAKE_BUILD_TYPE=Release \
  -DBOOST_ROOT="$BOOST_ROOT" -DBoost_NO_SYSTEM_PATHS=ON \
  -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_RPATH='$ORIGIN/../lib'
cmake --build "$BUILD_DIR" --target std -j "$(nproc)"
cmake --install "$BUILD_DIR"

# Bundle every library that resolves from outside the system paths.
LD_LIBRARY_PATH="$BOOST_ROOT/lib:$ICU_ROOT/lib:$PREFIX/lib" ldd "$PREFIX/bin/std" \
  | awk '/=>/ {print $3}' \
  | while read -r lib; do
      case "$lib" in
        "$BOOST_ROOT"/*|"$ICU_ROOT"/*) cp -L "$lib" "$PREFIX/lib/" ;;
      esac
    done

if ldd "$PREFIX/bin/std" | grep -q "not found"; then
  ldd "$PREFIX/bin/std" | grep "not found" >&2
  exit 1
fi
"$PREFIX/bin/std" --version | head -1
echo "installed: $PREFIX/bin/std"
