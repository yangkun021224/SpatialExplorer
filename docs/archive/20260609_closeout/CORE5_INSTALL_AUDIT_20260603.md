# Core5 Install Audit

Updated: 2026-06-03 12:40 CST

## Current Outcome

The Core5 tool environments are mostly configured through isolated Docker images.

Ready:

```text
spatialexplorer/core5-python:latest
spatialexplorer/core5-python-legacy-svg:latest
spatialexplorer/core5-r-apt:latest
spatialexplorer/core5-r-giotto-legacy:latest
spatialexplorer/core5-r-giotto:latest
```

Legacy Giotto is ready from the locally archived source. The local Giotto suite image is also ready from manually downloaded archives.
Version caveat: the available `Giotto-master.tar.gz` is `Giotto 1.1.2`; `GiottoUtils`, `GiottoClass`, and `GiottoVisuals` are modern split-suite helper packages.

## Changes Made

- Kept the main Python Core5 image on CPU torch to avoid unnecessary CUDA image bloat.
- Isolated legacy SVG tools into a separate Python 3.8 image.
- Added `CARD_1.1.tar.gz` to `docker/core5/vendor/r-packages/`.
- Updated `docker/core5/install_r_vendor_packages.R` so CARD installs during the R apt image build.
- Updated `docker/core5/Dockerfile.r-apt` so CARD is included in the final build-time package self-check.
- Updated `docker/core5/Dockerfile.r-giotto` to use `r-base:latest` after `rocker/r-ver:4.5.0` pulls stalled.
- Added `libuv1-dev` to `docker/core5/Dockerfile.r-giotto` after `fs` failed to compile without system libuv headers/libs.
- Added `docker/core5/install_giotto_suite_local.R`.
- Vendored local Giotto suite archives into `docker/core5/vendor/giotto-suite/`.
- Added `docker/core5/Dockerfile.r-giotto-legacy`.
- Added `docker/core5/install_giotto_legacy.R`.
- Added the `core5-r-giotto-legacy` Docker Compose service.
- Vendored the local legacy Giotto source into `docker/core5/vendor/giotto/Giotto-master`.

## Verification Results

### Python Modern

Command:

```bash
docker run -i --rm spatialexplorer/core5-python:latest python - <<'PY'
import importlib, numpy as np
print("numpy", np.__version__)
for p in ["anndata","scanpy","squidpy","scrublet","gseapy","decoupler","tangram","cellphonedb","commot","spatialdm","Spanve"]:
    importlib.import_module(p)
    print("READY", p)
PY
```

Result: passed.

Known `pip check` warnings remain because this image intentionally keeps NumPy 1.26.4 for `commot`.

### Python Legacy SVG

Command:

```bash
docker run -i --rm spatialexplorer/core5-python-legacy-svg:latest python - <<'PY'
import importlib
for p in ["SpatialDE","somde","scGCO","pygco"]:
    importlib.import_module(p)
    print("READY", p)
PY
```

Result: passed.

`pip check` result:

```text
No broken requirements found.
```

### R Apt

Command:

```bash
docker run --rm spatialexplorer/core5-r-apt:latest Rscript -e "pkgs <- c('GSVA','SpatialExperiment','nnSVG','CARD'); for (p in pkgs) { stopifnot(requireNamespace(p, quietly=TRUE)); cat(p, as.character(utils::packageVersion(p)), '\n') }"
```

Result: passed.

Verified:

```text
GSVA 1.50.0
SpatialExperiment 1.12.0
nnSVG 1.6.4
CARD 1.1
```

### Giotto Legacy

Command:

```bash
docker run --rm spatialexplorer/core5-r-giotto-legacy:latest Rscript -e "stopifnot(requireNamespace('Giotto', quietly=TRUE)); cat('Giotto', as.character(utils::packageVersion('Giotto')), '\n')"
```

Result: passed.

Verified:

```text
Giotto 1.1.2
```

### Giotto Local Suite

Command:

```bash
docker run --rm spatialexplorer/core5-r-giotto:latest Rscript -e "for (p in c('GiottoUtils','GiottoClass','GiottoVisuals','Giotto')) { stopifnot(requireNamespace(p, quietly=TRUE)); cat(p, as.character(utils::packageVersion(p)), '\n') }"
```

Result: passed.

Verified:

```text
GiottoUtils 0.2.5
GiottoClass 0.5.1
GiottoVisuals 0.2.15
Giotto 1.1.2
```

Image size:

```text
spatialexplorer/core5-r-giotto:latest 4.03GB
```

## Known Warnings

- `CARD` warns that `RcppML::nmf` is replaced by `NMF::nmf` during load. This is a package namespace warning, not an import failure.
- `core5-python` has NumPy version warnings from transitive packages that prefer NumPy 2.x. This is currently accepted to preserve `commot`.
- `core5-r-giotto-legacy` is ready and should be used when a workflow can run against Giotto 1.1.2.
- `core5-r-giotto` is built from local archives, not from live GitHub. This makes the image reproducible under unstable GitHub/API access.
- The helper packages are current local split-suite packages, but the main `Giotto` tarball available in the manual archive is `Giotto 1.1.2`.

## Next Actions

1. Register these Docker images in the tool execution contract so the selector can route:
   - modern Python tools to `core5-python`
   - legacy SVG tools to `core5-python-legacy-svg`
   - R/Bioconductor/CARD tools to `core5-r-apt`
   - legacy Giotto workflows to `core5-r-giotto-legacy`
   - Giotto local suite workflows to `core5-r-giotto`
2. Start Core5 smoke workflows on representative datasets after the execution contract maps tools to images.
3. If a newer main Giotto release is required, replace `docker/core5/vendor/giotto-suite/Giotto-master.tar.gz` with a verified newer source archive and rebuild `core5-r-giotto`.
