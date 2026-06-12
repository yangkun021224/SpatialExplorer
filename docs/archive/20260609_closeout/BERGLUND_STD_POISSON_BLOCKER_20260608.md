# Berglund std-poisson Original Runner Blocker - 2026-06-08

## Status

`berglund` remains a deconvolution original-runner gap. The local source is present, but a fresh bounded original smoke cannot be built in the current system environment without additional Boost development packages.

## Local Source

- Source root: `data/derived/core5_tools/deconvolution/std-poisson-master/std-poisson-master`
- Build system: CMake/C++ via `build/gen_build.sh`
- Main executable: `std`
- Scientific mode: reference-free Poisson factor analysis over spatial count matrices, not supervised scRNA reference label transfer.
- Input orientation: tab-separated count matrix with genes in rows and spots in columns.
- Relevant output: `contributions_spot_type.tsv`, a spot-by-factor contribution matrix that can be normalized into `deconvolution_result.v1` only as unnamed factor composition.

## Verified Blocker

Fresh CMake probes were attempted under `outputs/core7_realdata_rerun_20260608_build/`.

Failure root cause:

- Runtime libraries exist for a small subset of Boost components.
- Development packages and CMake/link artifacts are missing for required components:
  - `libboost-iostreams-dev`
  - `libboost-program-options-dev`
  - `libboost-log-dev`
  - `libboost-regex-dev`
  - `libboost-system-dev`
  - `libboost-serialization-dev`
  - `libboost-date-time-dev`
  - `libboost-test-dev`

Observed CMake failure:

```text
Could NOT find Boost (missing: iostreams regex system log filesystem
unit_test_framework program_options serialization date_time thread)
```

## Next Action

After the Boost development packages are installed locally, retry:

```bash
cmake -S data/derived/core5_tools/deconvolution/std-poisson-master/std-poisson-master \
  -B outputs/core7_realdata_rerun_20260608_build/std_poisson_release \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=$PWD/outputs/core7_realdata_rerun_20260608_build/std_poisson_install \
  -DBoost_NO_BOOST_CMAKE=ON \
  -DWITH_TCMALLOC=OFF

cmake --build outputs/core7_realdata_rerun_20260608_build/std_poisson_release --target std -j 8
```

Do not mark `berglund` as `bounded_real_data_algorithm_execution` until a real `std` run produces a non-empty `contributions_spot_type.tsv` and the Agent adapter writes `deconvolution_result.v1.json`.
