# Core5 Environment Status

Generated: 2026-06-05 18:16:25

This document records probe status only. It does not mean every tool has passed a real smoke test.

## Summary

| kind | status | count |
|---|---|---:|
| python | ready | 15 |
| r | ready | 15 |
| source | ready | 1 |
| source | source-ready | 1 |
| system | ready | 4 |

## Details

| kind | function | name | status | detail |
|---|---|---|---|---|
| python | Cell_Communication | `cellphonedb` | ready | version=unknown |
| python | Cell_Communication | `commot` | ready | version=unknown |
| python | Cell_Communication | `spatialdm` | ready | version=0.3.1 |
| python | Deconvolution | `scvi` | ready | version=1.4.2 |
| python | Deconvolution | `tangram` | ready | version=1.0.4 |
| python | Pathway | `decoupler` | ready | version=2.1.6 |
| python | Pathway | `gseapy` | ready | version=1.1.13 |
| python | QC | `scanpy` | ready | version=1.11.5 |
| python | QC | `scrublet` | ready | version=unknown |
| python | QC/SVG | `squidpy` | ready | version=1.8.1 |
| python | SVG | `Spanve` | ready | version=0.1.4 |
| python | SVG | `SpatialDE` | ready | version=unknown |
| python | SVG | `scGCO` | ready | version=unknown; import=scGCO_source |
| python | SVG | `somde` | ready | version=unknown |
| python | common | `anndata` | ready | version=0.12.16 |
| r | Cell_Communication | `CellChat` | ready | version=1.6.1 |
| r | Cell_Communication | `SpaCCI` | ready | version=1.0.5 |
| r | Deconvolution | `CARD` | ready | version=1.1 |
| r | Deconvolution | `SPOTlight` | ready | version=1.13.2 |
| r | Deconvolution | `spacexr` | ready | version=2.2.1 |
| r | Pathway | `AUCell` | ready | version=1.34.0 |
| r | Pathway | `GSVA` | ready | version=2.6.2 |
| r | Pathway | `clusterProfiler` | ready | version=4.20.0 |
| r | Pathway | `fgsea` | ready | version=1.38.0 |
| r | Pathway | `msigdbr` | ready | version=26.1.0 |
| r | QC | `Seurat` | ready | version=5.5.0 |
| r | QC/Deconvolution | `Giotto` | ready | version=4.2.3 |
| r | QC/SVG | `SpatialExperiment` | ready | version=1.22.0 |
| r | SVG | `SPARK` | ready | version=1.1.1 |
| r | SVG | `nnSVG` | ready | version=1.16.0 |
| source | Cell_Communication | `CellNEST` | ready | data/derived/core5_tools/cell_communication/CellNEST-main/CellNEST-main/cellnest |
| source | Cell_Communication | `CellNEST_repository` | source-ready | data/derived/core5_tools/cell_communication/CellNEST-main/CellNEST-main/README.md |
| system | environment | `Rscript` | ready | Rscript (R) version 4.6.0 (2026-04-24) |
| system | environment | `docker` | ready | Docker version 29.1.3, build 29.1.3-0ubuntu3~22.04.2 |
| system | environment | `nvidia-smi` | ready | NVIDIA GeForce RTX 4090, 24564 MiB |
| system | environment | `python` | ready | Python 3.11.15 |

## Interpretation

- `ready`: import/load or command probe succeeded.
- `install-needed`: not present in the current environment.
- `blocked-by-system-dependency`: a system executable such as R is missing.
- `docker-preferred`: reserved for tools that are better isolated after install attempts.
- A tool still needs a real smoke artifact before it is considered configured for SpatialExplorer.
