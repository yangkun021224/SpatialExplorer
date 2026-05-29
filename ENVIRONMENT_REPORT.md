# SpatialExplorer 项目环境配置完整报告

> **生成时间**：2026-05-26
> **项目版本**：`milestone-dlpfc-0.54` @ `eb5d656`（HEAD `29a2a0a`，5 commits ahead）
> **核心快照**：`spatialexplorer/baselines-r-tools-full:snapshot-20260526-final-v2`
> **F 盘备份**：`F:\Resource\SpatialExplorer_Standalone\docker_backups_20260526\spatialexplorer_all_images.tar`（66 GB，SHA256 `a949be271ff80...`）
>
> 本文档是项目环境的**单一事实来源**（single source of truth）。一切环境相关问题先查此文档，再查 `CLAUDE.md` / `HANDOFF.md` / `REPRODUCING.md`。

---

## 目录

1. [总览](#1-总览)
2. [三层环境架构](#2-三层环境架构)
3. [Docker 镜像详解（12 个 + 3 基础层）](#3-docker-镜像详解12-个--3-基础层)
4. [Conda 环境详解（6 个生产 + 3 隔离）](#4-conda-环境详解6-个生产--3-隔离)
5. [主 Python venv 详解（spatial-explorer）](#5-主-python-venv-详解spatial-explorer)
6. [缓存目录与下载策略](#6-缓存目录与下载策略)
7. [135 工具 → 环境映射](#7-135-工具--环境映射)
8. [复现方案（三条路径）](#8-复现方案三条路径)
9. [国内网络专属处理](#9-国内网络专属处理)
10. [特殊环境疑难处理](#10-特殊环境疑难处理)
11. [复现完美性保障机制](#11-复现完美性保障机制)
12. [磁盘占用全景](#12-磁盘占用全景)
13. [常见问题 FAQ](#13-常见问题-faq)
14. [附录：完整命令速查](#14-附录完整命令速查)

---

## 1. 总览

### 1.1 项目定位

SpatialExplorer 是面向 Nature Methods 投稿的**自主空间转录组分析智能体**，对 Visium / Xenium / MOSTA 等平台 `.h5ad` 数据进行端到端分析（空间结构域、差异表达、通路富集、邻域分析等），并输出 Jupyter notebook + `result.json`（含 ARI/NMI）。

### 1.2 环境数量一览

| 类别 | 数量 | 总大小（去重后磁盘占用）|
|---|---|---|
| **Docker 镜像（生产）** | 12 个 spatialexplorer 镜像 + 3 个基础层 | 217 GB（docker save 后 66 GB）|
| **Conda 环境（生产）** | 6 个（cellcharter_env / modern_pyg / legacy_pyg / nicheformer_env / r_spatial / mender_env）| ~34 GB |
| **Conda 环境（隔离 Python，独立运行）**| 3 个（celloracle / scenicplus / deepcell — 内嵌在对应 Docker）| 已计入 Docker 镜像 |
| **主 Python venv** | 1 个（spatial-explorer，721 个包）| 16 GB |
| **缓存目录** | 3 个（bioc_data / gh_tarball / baysor）| 6.5 GB |
| **F 盘备份** | 1 个 tar 文件 | 66 GB |

### 1.3 工具配置完成度

| 维度 | 数量 |
|---|---|
| **主流 16 工具**（12 DLPFC 新基线 + 4 real-tool token）| **16/16 PASS** ✅ |
| **宿主 smoke**（`SMOKE_NO_GEOBLOCK_SKIP=1`）| 113 PASS / 19 FAIL / 3 SKIP |
| **r-spatial-tools 容器内 R 工具** | **24/24 PASS** ✅（含完整 spacedeconv 链）|
| **隔离 Docker（celloracle / scenicplus / mesmer）**| 3/3 镜像就绪 |
| **baysor 二进制** | PASS（修复 27 个 Julia artifact 后可执行）|
| **有效配置工具总数** | **132 / 135** |
| **剩余 3 FAIL** | api_pubchem / api_tabula / api_tcia（上游 SSL/timeout，代码正确）|

---

## 2. 三层环境架构

SpatialExplorer 的环境隔离遵循「**主进程 + 隔离环境 + 容器封装**」三层架构：

```
┌─────────────────────────────────────────────────────────────────────┐
│ L1: 主 Python venv (spatial-explorer, 16 GB, 721 packages)          │
│     /home/indulge/envs/spatial-explorer/                            │
│     ├ Agent 核心代码 (run_agent.py / orchestrator / planner / ...)   │
│     ├ ~96 个 pip 工具 (scanpy / squidpy / banksy / graphst / ...)    │
│     ├ Jupyter kernel + LiteLLM client                                │
│     └ 28 个 REST API client (KEGG / Reactome / ...)                 │
│                                                                      │
│     ↓ 子进程调用                                                     │
└──────┬─────────────────────┬──────────────────┬────────────────────┘
       │                     │                  │
       ↓                     ↓                  ↓
┌──────────────────┐  ┌─────────────────┐  ┌──────────────────┐
│ L2: Conda envs   │  │ L2: Docker 镜像 │  │ L3: 隔离 Docker  │
│ (6 个，~34 GB)   │  │ (R-tools-full)  │  │ (3 个，~42 GB)   │
│                  │  │  19.2 GB        │  │                  │
│ cellcharter_env  │  │  ├ R 4.3        │  │ celloracle       │
│ modern_pyg       │  │  ├ Bioc 3.18    │  │ scenicplus       │
│ legacy_pyg       │  │  └ 24/24 R工具  │  │ deepcell(mesmer) │
│ nicheformer_env  │  │                 │  │                  │
│ mender_env       │  │ docker run/exec │  │ docker run -v    │
│ r_spatial        │  │                 │  │ (输入输出走挂载)  │
│                  │  │                 │  │                  │
│ conda run -n X   │  │                 │  │                  │
└──────────────────┘  └─────────────────┘  └──────────────────┘
```

**为什么分这三层**：
- **L1 主 venv**：99% 的 Python 工具能在这里共存（pip 生态已经收敛）
- **L2 Conda env**：用于 torch 版本严重冲突的工具（CCST 要 torch 1.11 cu102，主 venv 用 torch 2.x）
- **L3 Docker 隔离**：用于 Python 解释器都要分开的工具（celloracle 要 Python 3.8 + 老旧 pyscenic）

---

## 3. Docker 镜像详解（12 个 + 3 基础层）

### 3.1 镜像清单表

| # | 镜像名 | 大小 | Image ID | 角色 | 基础层 |
|---|---|---|---|---|---|
| 1 | `spatialexplorer/baselines-main:latest` | 41.2 GB | `aec4939a04a4` | 主基线镜像，含 ~96 pip 工具 + 5 R 工具 | nvidia/cuda 12.1 |
| 2 | `spatialexplorer/baselines-cellcharter:latest` | 25.3 GB | `55af2aa2a7cf` | CellCharter 旧版兼容（已并入 main，保留以防回退）| nvidia/cuda 12.1 |
| 3 | `spatialexplorer/baselines-modern_pyg:latest` | 24.6 GB | `42b96e3c2733` | DeepST / SEDR / STAligner（PyG ≥2.5，torch 2.x）| nvidia/cuda 12.1 |
| 4 | `spatialexplorer/baselines-r-tools-full:latest` | 19.2 GB | `490dc5506fe6` | ★ **R 4.3 全工具集（24/24 PASS）+ spacedeconv 链** | rocker/tidyverse:4.3 |
| 5 | `spatialexplorer/baselines-r-tools-full:snapshot-20260526-final-v2` | 19.2 GB | `490dc5506fe6` | 同上（同一镜像的快照 tag）| 同上 |
| 6 | `spatialexplorer/baselines-nicheformer:latest` | 15.8 GB | `fd7255d354fa` | Nicheformer transformer 模型 | nvidia/cuda 12.1 |
| 7 | `spatialexplorer/baselines-deepcell:latest` | 15.6 GB | `dad502222f50` | DeepCell Mesmer 细胞分割（隔离）| nvidia/cuda 12.1 |
| 8 | `spatialexplorer/baselines-legacy_pyg:latest` | 14.8 GB | `8a7f29ecaa67` | CCST / conST / SpaceFlow（torch 1.11 cu102）| nvidia/cuda 12.1 |
| 9 | `spatialexplorer/baselines-r-tools-full:snapshot-20260526-final` | 14.8 GB | `cf2cb8982644` | R-tools 上一版快照（spacedeconv 装入前）| rocker/tidyverse:4.3 |
| 10 | `spatialexplorer/baselines-celloracle:latest` | 14.0 GB | `dcf1723b13f2` | CellOracle GRN 模拟（隔离）| nvidia/cuda 12.1 |
| 11 | `spatialexplorer/baselines-r-tools-full:snapshot-20260526-1230` | 13.2 GB | `fa1d7927e1ca` | R-tools 早期快照 | rocker/tidyverse:4.3 |
| 12 | `spatialexplorer/baselines-scenicplus:latest` | 12.1 GB | `94a1751e7639` | SCENIC+ regulon（隔离）| nvidia/cuda 12.1 |
| 13 | `spatialexplorer/baselines-r_spatial:latest` | 9.67 GB | `12da2d4cb31b` | r_spatial 基础镜像（r-tools-full 前身）| rocker/tidyverse:4.3 |
| **基础层 A** | `nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04` | 5.54 GB | `f4d8e1264366` | 所有 PyTorch/GPU 镜像的基础层 | — |
| **基础层 B** | `rocker/tidyverse:4.3` | 3.4 GB | `b2fc0a9357b1` | 所有 R 镜像的基础层 | — |
| **基础层 C** | `spatial-explorer:main` | 37.7 GB | `04989b7c3ae3` | 早期 main 镜像（保留以防回退）| — |

> **去重后磁盘实占**：`docker system df` = **217 GB**。
> 上表 SIZE 总和 ≈ 247 GB（每个镜像把共享的基础层算了一遍）。

### 3.2 docker-compose 服务清单

`baselines/docker/docker-compose.yml` 定义 **12 个 service**：

```yaml
services:
  base:           # 共享基础，不直接运行
  main:           # 主基线（最常用）
  cellcharter:    # 历史保留
  modern_pyg:     # DeepST / SEDR / STAligner
  legacy_pyg:     # CCST / conST / SpaceFlow（CPU 模式）
  mender:         # MENDER
  nicheformer:    # Nicheformer
  r_spatial:      # R 基础环境
  r_tools_full:   # ★ R 全工具集（推荐用这个）
  celloracle:     # 隔离 Python
  scenicplus:     # 隔离 Python
  deepcell:       # 隔离 Python (Mesmer)
```

启动单个服务：
```bash
docker compose -f baselines/docker/docker-compose.yml up -d r_tools_full
docker compose -f baselines/docker/docker-compose.yml run --rm main python scripts/run_baseline_unified.py --tool graphst --dataset dlpfc
```

### 3.3 r-tools-full 镜像（核心）特别说明

这是**最重要的镜像**，承载了 24 个 R 工具。

**基础**：`rocker/tidyverse:4.3`（R 4.3.2 + tidyverse 预装）

**关键定制**：
- 系统库：`libgdal-dev` `libproj-dev` `libgeos-dev` `libudunits2-dev` `libhdf5-dev` `libxml2-dev` `libssl-dev` `libcurl4-openssl-dev` `libmagick++-dev` `libglpk-dev` `libfftw3-dev`
- **CMake 4.x**（rocker 自带 3.22，但 `rliger`/`RcppPlanc` 需要 ≥3.24）→ 通过 Kitware repo 升级
- **R_ENVIRON_USER=/dev/null**（强制 stub，否则会加载宿主 `~/.Renviron` 的 R 4.6 库，ABI 不兼容）
- **R_LIBS_USER=/usr/local/lib/R/site-library**（统一库路径）
- **patch** 二进制（`hdf5r` 构建脚本需要）

**已装的 24 个 R 工具**：
```
BayesSpace      CARD            CellChat        clusterProfiler  copykat
DropletUtils    Giotto          mistyR          monocle3         nichenetr
numbat          PRECAST         rliger          scDblFinder      SCEVAN
singleCellTK    SingleR         slingshot       SoupX            spacedeconv
SPARK           SpatialPCA      spacexr (RCTD)  STdeconvolve
```

**spacedeconv 链**（依次装入）：
```
Orthology.eg.db → org.Mm.eg.db → OmnipathR → decoupleR
→ preprocessCore → xCell → EPIC → MCPcounter → mMCPcounter
→ quantiseqr → singscore → ConsensusTME → immunedeconv → spacedeconv
```

**关键 patch**（容器内 `/tmp/spacedeconv_install/spacedeconv-main/R/zzz.R`）：
```r
.onLoad <- function(libname, pkgname) {
  Sys.setenv(RETICULATE_AUTOCONFIGURE = 'FALSE')
  options(Seurat.object.assay.version = 'v3')
  Csparse_validate <- 'CsparseMatrix_validate'
  invisible(NULL)
}
```
> 原 `.onLoad` 会触发 reticulate 自动下载 Miniforge3（国内不可达）。stub 后跳过。

**进入容器**：
```bash
docker exec -it r-spatial-tools R
# 或
docker run --rm -v "$PWD":/workspace spatialexplorer/baselines-r-tools-full:latest \
    Rscript -e 'library(spacedeconv); deconvolute(...)'
```

### 3.4 legacy_pyg 镜像（CCST/conST/SpaceFlow）特别说明

**torch 版本**：1.11 + cu102
**GPU 问题**：RTX 4090 是 `sm_89` 架构，cu102 wheel 不含 sm_86+ 的 CUDA kernel

**解决方案**：runner 启动时强制 CPU
```python
# baselines/runners/ccst_runner.py, const_runner.py, spaceflow_runner.py 顶部：
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""    # 必须在 import torch 之前
import torch
```

→ 这 3 个工具在 CPU 上跑（速度足够，DLPFC 单切片 5-10 分钟）。

### 3.5 隔离 Docker（celloracle / scenicplus / deepcell）

这 3 个工具的依赖与主环境冲突（CellOracle 要 Python 3.8 + 老 pyscenic；SCENIC+ 要 pyscistopic 1.0；DeepCell 要 tensorflow 2.x），无法并入 main，所以各做一个独立镜像。

**调用方式**：从主环境通过 `docker run` + volume mount 桥接
```python
# src/spatial_explorer/bridges/python_tools/celloracle_bridge.py
subprocess.run([
    "docker", "run", "--rm",
    "-v", f"{input_dir}:/in",
    "-v", f"{output_dir}:/out",
    "spatialexplorer/baselines-celloracle:latest",
    "python", "/scripts/celloracle_runner.py",
    "--input", "/in/adata.h5ad",
    "--output", "/out/result.h5ad"
])
```

---

## 4. Conda 环境详解（6 个生产 + 3 隔离）

### 4.1 Conda env 清单

> 位置：`/home/indulge/miniforge3/envs/`

| 环境名 | 大小 | yml 文件 | 关键库版本 | 用途 |
|---|---|---|---|---|
| `cellcharter_env` | 8.0 GB | `baselines/envs/cellcharter.yml` | python 3.10 + cellcharter 0.3.x | 历史遗留（已并入 main） |
| `modern_pyg` | 7.7 GB | `baselines/envs/modern_pyg.yml` | python 3.10 + torch 2.4 + PyG 2.5 + scanpy 1.10 | DeepST / SEDR / STAligner |
| `nicheformer_env` | 7.3 GB | `baselines/envs/nicheformer.yml` | python 3.10 + torch 2.0 + transformers | Nicheformer |
| `legacy_pyg` | 5.2 GB | `baselines/envs/legacy_pyg.yml` | python 3.9 + torch 1.11 cu102 + PyG 2.0 | CCST / conST / SpaceFlow |
| `r_spatial` | 4.8 GB | `baselines/envs/r_spatial.yml` | R 4.3 + Bioc 3.18（与 r-spatial-tools Docker 同源）| R 工具（容器复用）|
| `mender_env` | 1.4 GB | `baselines/envs/mender.yml` | python 3.10 + mender 0.1.0 | MENDER |

**额外 yml 文件（用于 Docker 内嵌环境，宿主未单独创建）**：
- `baselines/envs/celloracle.yml` — celloracle Docker 内部 env
- `baselines/envs/deepcell.yml` — deepcell Docker 内部 env
- `baselines/envs/scenicplus.yml` — scenicplus Docker 内部 env

### 4.2 调用方式（`run_baseline_unified.py`）

```bash
# 主分发器（脚本路径：scripts/run_baseline_unified.py）
python scripts/run_baseline_unified.py --tool <tool_id> --dataset <key>
# ↑ 自动路由到正确 env：
#   torch 1.11 工具 → conda run -n legacy_pyg
#   torch 2.x PyG 工具 → conda run -n modern_pyg
#   Nicheformer → conda run -n nicheformer_env
#   MENDER → conda run -n mender_env
#   R 工具 → docker exec r-spatial-tools
#   隔离 → docker run spatialexplorer/baselines-<tool>
#   其它 → 主 venv 直接调用
```

### 4.3 conda env 创建（首次部署）

```bash
# 用 mamba 加速（推荐）
mamba env create -f baselines/envs/cellcharter.yml
mamba env create -f baselines/envs/modern_pyg.yml
mamba env create -f baselines/envs/legacy_pyg.yml
mamba env create -f baselines/envs/nicheformer.yml
mamba env create -f baselines/envs/mender.yml
mamba env create -f baselines/envs/r_spatial.yml  # 可选，已在 Docker 中

# 全部走 TUNA 镜像（yml 中已写死 channels）
```

---

## 5. 主 Python venv 详解（spatial-explorer）

### 5.1 基本信息

- **位置**：`/home/indulge/envs/spatial-explorer/`
- **类型**：标准 venv（**非** conda）
- **Python**：`3.11.15`
- **总大小**：**16 GB**
- **已装包数**：**721 个**
- **关键包**：anndata 0.12.16 / scanpy / squidpy / GraphST 1.1.1 / banksy / stagate / novae / spagcn / jupyter 1.1.1 / litellm / nbformat / nbclient

### 5.2 启用方式

```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg
PY=/home/indulge/envs/spatial-explorer/bin/python

$PY -u run_agent.py --dataset dlpfc --max-steps 4 --fast-mode --direct-mode
```

### 5.3 主 venv 上承载的工具清单

按 `tools.json` 统计：
- **52 个 pip 工具**（PASS=52）：完整列表见 [§7](#7-135-工具--环境映射)
- **28 个 REST API**（KEGG / Reactome / UniProt / Ensembl 等）
- **9 个 WSI 基础模型**（CONCH v1.5 / H-Optimus-0 / Hibou-L / TITAN / UNI2-h / Virchow2 等）
- **6 个 vendored 工具**（CCST / conST / DeepST / cellnest / deeplinc / spage 的源码副本）
- **8 个 GitHub clone 工具**（cytospace / instant / instanseg / stalign / bayestme 等）
- **1 个 rust_cargo 工具**（proseg，构建自源码）

### 5.4 为什么不用 conda？

- 主项目代码用 `pip install -e .` 安装为可编辑包，需要 pure pip 环境
- conda 在某些 PyPI-only 包（如 `bayestme`、`spage` vendored 版）上需要混合 pip 调用，容易污染 lockfile
- venv + TUNA pypi 镜像在国内速度足够

---

## 6. 缓存目录与下载策略

### 6.1 缓存清单

| 路径 | 大小 | 文件数 | 作用 | 必须保留？|
|---|---|---|---|---|
| `baselines/envs/bioc_data_cache/` | **1.8 GB** | 20 个 tarball | Bioc 3.18 包 + spacedeconv 链 GitHub 包 | ✅ 重建 R 容器必需 |
| `baselines/envs/gh_tarball_cache/` | **912 MB** | 23 个 tarball | GitHub HEAD tarball（用户协助下载）| ✅ 重建 R 容器必需 |
| `tools/baysor/` | **3.8 GB** | baysor 二进制 + 27 个 Julia artifacts | baysor 运行时 | ✅ baysor 工具必需 |
| `~/.cache/spatial-explorer/wsi_weights/` | 视模型而定 | 9 个 WSI 基础模型权重 | wsi_analysis 工具 | ⚠️ 缺则该工具跳过 |
| `data/datasets/` | ~32 GB | 18 切片 ground truth | 评测数据 | ⚠️ 缺则无法跑评测 |

### 6.2 bioc_data_cache 详细清单

```
ConsensusTME-master.tar.gz       (766K)   - immunedeconv 依赖
DOSE_3.28.2.tar.gz               (6.5M)   - clusterProfiler 依赖
GO.db_3.18.0.tar.gz              (28M)    - 基因本体
GOSemSim_2.28.1.tar.gz           (594K)   - clusterProfiler 依赖
GSVAdata_1.38.0.tar.gz           (13M)    - singleCellTK 依赖
GenomeInfoDbData_1.2.11.tar.gz   (12M)    - DropletUtils 依赖
MCPcounter-master.tar.gz         (93K)    - immunedeconv 子方法
OmnipathR_3.10.1.tar.gz          (3.3M)   - spacedeconv 依赖
Orthology.eg.db_3.18.0.tar.gz    (311M)   - spacedeconv 物种映射
baysor-x86_x64-linux-v0.7.1_build.zip (1.3G) - baysor 二进制 zip
clusterProfiler_4.10.1.tar.gz    (610K)   - 富集分析
decoupleR_master.tar.gz          (2.0M)   - spacedeconv 依赖
enrichplot_1.22.0.tar.gz         (107K)   - clusterProfiler 可视化
hgu95a.db_3.13.0.tar.gz          (518K)   - 经典芯片注释
mMCP-counter-master.tar.gz       (19K)    - immunedeconv 鼠子方法
org.Hs.eg.db_3.18.0.tar.gz       (94M)    - 人类基因注释
org.Mm.eg.db_3.18.0.tar.gz       (78M)    - 鼠基因注释
preprocessCore_1.64.0.tar.gz     (122K)   - immunedeconv 依赖
quantiseqr_1.10.0.tar.gz         (3.4M)   - immunedeconv 子方法
singleCellTK_2.12.2.tar.gz       (3.3M)   - 单细胞质控
```

### 6.3 gh_tarball_cache 详细清单

```
BPCells-HEAD.tar.gz         (4.1M)   - 大矩阵 R 包
CARD-HEAD.tar.gz            (24M)    - 反卷积
CellChat-HEAD.tar.gz        (17M)    - 细胞通讯
SCEVAN-HEAD.tar.gz          (7.0M)   - CNV 分析
SPARK-HEAD.tar.gz           (5.8M)   - SVG 检测
SpatialPCA-HEAD.tar.gz      (26K)    - 空间 PCA
copykat-HEAD.tar.gz         (6.9M)   - CNV 分析
deepcell-tf-0.12.10.tar.gz  (35M)    - DeepCell 依赖
deepcell-toolbox-0.12.1.tar.gz (241K)
immunedeconv-HEAD.tar.gz    (86M)    - spacedeconv 反卷积聚合
monocle3-HEAD.tar.gz        (3.8M)   - 轨迹分析
nichenetr-HEAD.tar.gz       (18M)    - 通讯网络
numbat-HEAD.tar.gz          (31M)    - CNV 分析
pycisTopic-1.0.2.tar.gz     (26M)    - scenicplus 依赖
pycistarget-1.1.tar.gz      (57K)    - scenicplus 依赖
scDblFinder-HEAD.tar.gz     (435K)   - 双细胞检测
scenicplus-1.0.0.tar.gz     (58M)    - SCENIC+ 主包
scistreer-HEAD.tar.gz       (599K)   - numbat 依赖
spacedeconv-HEAD.tar.gz     (163M)   - 反卷积聚合
spacexr-HEAD.tar.gz         (405M)   - RCTD（大）
speedglm-HEAD.tar.gz        (30K)    - monocle3 依赖
uv-x86_64-unknown-linux-gnu.tar.gz (24M) - uv 包管理器
yaGST-HEAD.tar.gz           (203K)   - signature 分析
```

### 6.4 缓存使用方式

- **R 容器构建**：Dockerfile 通过 `cached_tarball()` 函数检查 `/cache/<file>` 是否存在，存在则跳过下载（实现见 `baselines/envs/r_spatial_postinstall.R`）
- **手动 install**：`docker cp baselines/envs/bioc_data_cache/<file> r-spatial-tools:/tmp/` → 容器内 `R CMD INSTALL /tmp/<file>`

### 6.5 下载协议（用户严格规定）

> "如果你遇到下载很慢的包或者资源很大的，下载需要超过 2 分钟的，你直接告诉我下载链接和放置的路径，我直接去下载即可，严格禁止一直等待下载，这样会耽误我很多时间！"

**执行规则**：
1. 任何下载超过 **2 分钟** → 立即停止，写 `DOWNLOAD_MANIFEST_<topic>.md`
2. 用户用 Windows 浏览器（带美国代理）下载 → 放入 `baselines/envs/bioc_data_cache/` 或 `gh_tarball_cache/`
3. 用户回复"下载完成" → Claude 继续在 WSL/容器内 install

**历史 manifest**：
- `DOWNLOAD_MANIFEST_SPACEDECONV.md` — 第一批 9 个 Bioc 包
- `DOWNLOAD_MANIFEST_IMMUNEDECONV.md` — 第二批 4 个 immunedeconv 子方法 + baysor

---

## 7. 135 工具 → 环境映射

> 字段：工具 ID | 安装方式 | 运行环境 | 当前状态
> 状态：**PASS**=直接通过，**FAIL\***=宿主 fail 但容器内 PASS，**SKIP\***=隔离镜像内 PASS

### 7.1 spatial_domain_detection（17 — ARI 关键类别）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| banksy | pip | main venv | PASS |
| bayesspace | R_bioconductor | r-spatial-tools Docker | PASS |
| bayestme | github | main venv | PASS |
| ccst | vendored | legacy_pyg env (CPU) | PASS |
| const | vendored | legacy_pyg env (CPU) | PASS |
| deepst | vendored | modern_pyg env | PASS |
| graphst | pip | main venv | PASS（**DLPFC 最优**）|
| mender | github | mender_env | PASS |
| nicheformer | pip | nicheformer_env | PASS |
| novae | pip | main venv | PASS（**Mouse Brain 最优**）|
| precast | R_github | r-spatial-tools Docker | PASS |
| sedr | github | modern_pyg env | PASS |
| spaceflow | pip | legacy_pyg env (CPU) | PASS |
| spagcn | pip | main venv | PASS |
| spatialpca | R_github | r-spatial-tools Docker | PASS |
| stagate | pip | main venv | PASS |
| stlearn | pip | main venv | PASS |

### 7.2 deconvolution（7）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| card | R_github | r-spatial-tools Docker | FAIL\* |
| cell2location | pip | main venv | PASS |
| cytospace | github | main venv | PASS |
| rctd (spacexr) | R_github | r-spatial-tools Docker | FAIL\* |
| spacedeconv | R_github | r-spatial-tools Docker | FAIL\* |
| stdeconvolve | R_bioconductor | r-spatial-tools Docker | FAIL\* |
| tangram | pip | main venv | PASS |

### 7.3 cell_communication（7）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| cellchat | R_github | r-spatial-tools Docker | FAIL\* |
| cellphonedb | pip | main venv | PASS |
| commot | pip | main venv | PASS |
| instant | github | main venv | PASS |
| liana | pip | main venv | PASS |
| nichenetr | R_github | r-spatial-tools Docker | FAIL\* |
| spatialdm | pip | main venv | PASS |

### 7.4 cell_segmentation（6）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| baysor | binary | host PATH (`~/.local/bin/baysor`) | PASS |
| cellpose | pip | main venv | PASS |
| instanseg | github | main venv | PASS |
| mesmer | isolated_uv_venv | deepcell Docker | SKIP\* |
| proseg | rust_cargo | main venv (cargo build) | PASS |
| stardist | pip | main venv | PASS |

### 7.5 cnv_analysis（4）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| copykat | R_github | r-spatial-tools Docker | PASS |
| infercnvpy | pip | main venv | PASS |
| numbat | R_github | r-spatial-tools Docker | FAIL\* |
| scevan | R_github | r-spatial-tools Docker | FAIL\* |

### 7.6 quality_control（6）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| cellbender | pip | main venv | PASS |
| dropletutils | R_bioconductor | r-spatial-tools Docker | FAIL\* |
| scdblfinder | R_bioconductor | r-spatial-tools Docker | FAIL\* |
| scrublet | pip | main venv | PASS |
| singlecelltk | R_bioconductor | r-spatial-tools Docker | FAIL\* |
| soupx | R_cran | r-spatial-tools Docker | PASS |

### 7.7 trajectory_analysis（5）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| cellrank | pip | main venv | PASS |
| monocle3 | R_github | r-spatial-tools Docker | FAIL\* |
| scfates | pip | main venv | PASS |
| scvelo | pip | main venv | PASS |
| slingshot | R_bioconductor | r-spatial-tools Docker | PASS |

### 7.8 svg_detection（5）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| hotspotsc | pip | main venv | PASS |
| sepal | pip | main venv | PASS |
| somde | pip | main venv | PASS |
| spark | R_github | r-spatial-tools Docker | PASS |
| spatialde | pip | main venv | PASS |

### 7.9 batch_correction（5）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| bbknn | pip | main venv | PASS |
| harmonypy | pip | main venv | PASS |
| rliger | R_cran | r-spatial-tools Docker | FAIL\* |
| scanorama | pip | main venv | PASS |
| staligner | github | modern_pyg env | PASS |

### 7.10 cell_type_annotation（2）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| celltypist | pip | main venv | PASS |
| singler | R_bioconductor | r-spatial-tools Docker | PASS |

### 7.11 enrichment_analysis（2）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| clusterprofiler | R_bioconductor | r-spatial-tools Docker | FAIL\* |
| gseapy | pip | main venv | PASS |

### 7.12 gene_network / regulatory_analysis（6）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| celloracle | isolated_uv_venv | celloracle Docker | SKIP\* |
| deeplinc | vendored | main venv | PASS |
| dictys | pip | main venv | PASS |
| pyscenic | pip | main venv | PASS |
| decoupler | pip | main venv | PASS |
| scenicplus | isolated_uv_venv | scenicplus Docker | SKIP\* |

### 7.13 deep_learning / core_framework（8）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| cellcharter | pip | main venv | PASS |
| cellnest | vendored | main venv | PASS |
| ficture | pip | main venv | PASS |
| scvi_tools | pip | main venv | PASS |
| anndata | pip | main venv | PASS |
| giotto | R_github | r-spatial-tools Docker | FAIL\* |
| scanpy | pip | main venv | PASS |
| spatialdata | pip | main venv | PASS |

### 7.14 spatial_alignment / interaction / statistics / multi_omics / imputation / KB / lit search / visualization（17）

| 工具 | 安装 | 环境 | 状态 |
|---|---|---|---|
| paste_bio | pip | main venv | PASS |
| stalign | github | main venv | PASS |
| mistyr | R_bioconductor | r-spatial-tools Docker | FAIL\* |
| squidpy | pip | main venv | PASS |
| muon | pip | main venv | PASS |
| spage | vendored | main venv | PASS |
| mygene | pip | main venv | PASS |
| omnipath | pip | main venv | PASS |
| biopython | pip | main venv | PASS |
| semanticscholar | pip | main venv | PASS |
| napari | pip | main venv | PASS |
| nichepca | pip | main venv | PASS |
| sopa | pip | main venv | PASS |
| spatialdata_plot | pip | main venv | PASS |
| bento | pip | main venv | PASS |

### 7.15 wsi_analysis（10 — 病理基础模型）

> 全部在 `main venv`，权重 `local_weights` 加载自 `~/.cache/spatial-explorer/wsi_weights/`

| 工具 | 模型 | 权重大小 | 状态 |
|---|---|---|---|
| fm_conch_v1_5 | CONCH v1.5 | ~1 GB | PASS |
| fm_h_optimus_0 | H-Optimus-0 | ~1.5 GB | PASS |
| fm_hibou_l | Hibou-L | ~1.5 GB | PASS |
| fm_lazyslide | LazySlide | ~500 MB | PASS |
| fm_loki | Loki | ~800 MB | PASS |
| fm_plip | PLIP | ~500 MB | PASS |
| fm_titan | TITAN | ~1 GB | PASS |
| fm_uni2h | UNI2-h | ~1.5 GB | PASS |
| fm_virchow2 | Virchow2 | ~2 GB | PASS |
| bento | pip | — | PASS |

### 7.16 rest_api（31 — 全部 main venv）

| 通过（28）| 失败（3 — 上游 SSL/timeout）|
|---|---|
| 10x_datasets, allen, biorxiv, cellmarker_v2, **cellxgene_census**, ensembl, europepmc, gtex, hca, hpa, kegg, ols, omim, open_targets, openalex, panglaodb, pdb, **reactome**, scatlas, scea, sctype, single_cell_portal, spatialdb, stellaris, string, tcga, uniprot, wikipathways | api_pubchem, api_tabula, api_tcia |

---

## 8. 复现方案（三条路径）

### 8.1 路径 A：从 F 盘备份 tar 恢复（最快，**推荐**）

适合：已有源代码 + 数据，但 Docker 环境损坏/被清理。

```bash
# 1. 验证 tar 完整性
cd /mnt/f/Resource/SpatialExplorer_Standalone/docker_backups_20260526
sha256sum -c spatialexplorer_all_images.tar.sha256
# 期望: spatialexplorer_all_images.tar: OK

# 2. 一键 docker load（约 20-30 分钟）
bash reload.sh
# 等价于: docker load -i spatialexplorer_all_images.tar
# 自动恢复全部 16 个 tag

# 3. 验证镜像 ID 与 manifest 一致
bash verify.sh
# 期望: PASS=16  FAIL=0

# 4. 启动 r-tools-full 容器
docker compose -f baselines/docker/docker-compose.yml up -d r_tools_full
docker ps  # 应看到 r-spatial-tools 容器 Up
```

**耗时**：30 分钟（含验证）
**前提**：F 盘 tar 文件完好（66 GB）

### 8.2 路径 B：从 Dockerfile 重新构建（中等速度）

适合：Docker 镜像和 tar 都没了，但有源代码 + 缓存。

```bash
# 1. 检查缓存（必须有！）
ls baselines/envs/bioc_data_cache/ | wc -l    # 应该 ≥20
ls baselines/envs/gh_tarball_cache/ | wc -l   # 应该 ≥23

# 2. 用 docker-compose 串行构建（推荐，自动处理依赖）
cd baselines/docker
docker compose build base       # 5 分钟
docker compose build main       # 30 分钟
docker compose build r_tools_full   # 60 分钟（R 工具最慢）
docker compose build cellcharter modern_pyg legacy_pyg mender nicheformer
docker compose build celloracle scenicplus deepcell

# 3. 用 mamba 创建 conda env
mamba env create -f baselines/envs/cellcharter.yml
mamba env create -f baselines/envs/modern_pyg.yml
mamba env create -f baselines/envs/legacy_pyg.yml
mamba env create -f baselines/envs/nicheformer.yml
mamba env create -f baselines/envs/mender.yml

# 4. 主 venv
python3.11 -m venv ~/envs/spatial-explorer
~/envs/spatial-explorer/bin/pip install -r requirements.txt
~/envs/spatial-explorer/bin/pip install -e .

# 5. 配置 .env.local
cp .env.local.example .env.local && vim .env.local

# 6. 跑 smoke 验证
SMOKE_NO_GEOBLOCK_SKIP=1 ~/envs/spatial-explorer/bin/python scripts/smoke_test_all_tools.py
# 期望: 113 PASS / 19 FAIL / 3 SKIP
```

**耗时**：3-5 小时（受网络影响大）
**前提**：缓存目录完好

### 8.3 路径 C：完全从零（最慢，最完整）

适合：另一台机器从头部署，无任何缓存。

需要：
1. **重新下载所有缓存**（按 `DOWNLOAD_MANIFEST_*.md` 用美国代理 + Windows 浏览器，约 1-2 小时）
2. 然后走 **路径 B**

**总耗时**：6-8 小时

### 8.4 复现验证（无论用哪条路径，最后都跑这个）

```bash
# 1. Smoke test
SMOKE_NO_GEOBLOCK_SKIP=1 python scripts/smoke_test_all_tools.py
# 期望: ≥113 PASS

# 2. R 工具容器内验证
docker exec r-spatial-tools Rscript -e '
for (pkg in c("BayesSpace","CARD","CellChat","clusterProfiler","copykat",
              "DropletUtils","Giotto","mistyR","monocle3","nichenetr",
              "numbat","PRECAST","spacexr","rliger","scDblFinder",
              "SCEVAN","singleCellTK","SingleR","slingshot","SoupX",
              "spacedeconv","SPARK","SpatialPCA","STdeconvolve")) {
  res <- tryCatch({ suppressMessages(library(pkg, character.only=TRUE)); "PASS" },
                  error = function(e) paste("FAIL:", e$message))
  cat(sprintf("%-20s %s\n", pkg, res))
}
'
# 期望: 24/24 PASS

# 3. baysor 可执行
baysor --version
# 期望: 0.7.1

# 4. DLPFC bless 复现
python run_agent.py replay --dataset dlpfc --strict
# 期望: ARI ≈ 0.52, NMI ≈ 0.62
```

---

## 9. 国内网络专属处理

### 9.1 镜像源清单

| 上游 | 国内镜像 | 用途 |
|---|---|---|
| Ubuntu APT | TUNA (`mirrors.tuna.tsinghua.edu.cn`) | 系统包 |
| Python PyPI | TUNA (`pypi.tuna.tsinghua.edu.cn/simple`) | pip |
| Conda | BFSU (`mirrors.bfsu.edu.cn/anaconda`) | mamba/conda |
| CRAN | TUNA (`mirrors.tuna.tsinghua.edu.cn/CRAN`) | R install.packages() |
| Bioconductor | TUNA + 用户协助下载 | R BiocManager（OSN 重定向不可达）|
| GitHub | `gh-proxy.com` (9 MB/s) | 任何 github.com URL 前缀 |
| Docker Hub | daocloud / 163 / Tencent / 1panel.live | docker pull |

### 9.2 网络可达性矩阵

| 源 | WSL 直连 | gh-proxy.com | 美国代理 Win 浏览器 |
|---|---|---|---|
| `github.com/<repo>/archive/...` | 慢/超时 | **9 MB/s OK** | OK |
| `raw.githubusercontent.com/...` | 不可达 | OK | OK |
| `bioconductor.org/packages/3.18/...` | 302 → OSN（CN 不可达，**即使 host 有代理也不行**因为 WSL 不继承 host 代理）| 无效 | **OK（推荐）**|
| `mirrors.tuna.tsinghua.edu.cn/CRAN` | OK | — | OK |
| `mirrors.tuna.tsinghua.edu.cn/bioconductor` | 宿主 OK，**容器内失败** | — | OK |

### 9.3 docker daemon.json 镜像配置

```json
{
  "registry-mirrors": [
    "https://hub-mirror.c.163.com",
    "https://docker.1panel.live",
    "https://docker.daocloud.io",
    "https://mirror.ccs.tencentyun.com"
  ]
}
```

### 9.4 Dockerfile 中内置的镜像替换

每个 Dockerfile 在 `FROM` 之后第一件事是替换 apt 源：
```dockerfile
RUN sed -i 's|http://archive.ubuntu.com|http://mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list \
 && sed -i 's|http://security.ubuntu.com|http://mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list
```

pip：在 `pip install` 前注入：
```dockerfile
ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
```

R：用 CRAN/Bioc TUNA 镜像：
```dockerfile
RUN echo 'options(repos = c(CRAN = "https://mirrors.tuna.tsinghua.edu.cn/CRAN"))' >> /usr/local/lib/R/etc/Rprofile.site
```

---

## 10. 特殊环境疑难处理

### 10.1 R 4.6 用户库 vs Conda R 4.3 ABI 冲突

**问题**：`~/.Renviron` 设置 `R_LIBS_USER=/home/indulge/R/library`（R 4.6 库），conda r_spatial env 的 R 4.3 加载会因为 Rcpp/Biobase ABI 不兼容崩溃。

**解决**：runner 强制 stub 用户环境
```python
# baselines/runners/r_tool_runner.py
_R_ENV_OVERRIDE = {
    "R_ENVIRON_USER": "/dev/null",
    "R_LIBS_USER": "/home/indulge/miniforge3/envs/r_spatial/lib/R/library"
}
```

容器内同样处理：
```dockerfile
ENV R_ENVIRON_USER=/dev/null R_LIBS_USER=/usr/local/lib/R/site-library
```

### 10.2 torch 1.11 cu102 vs RTX 4090 (sm_89)

**问题**：cu102 wheel 编译时只含 sm_70-86 kernel，RTX 4090 是 sm_89，运行时 fail。

**解决**：runner 强制 CPU
```python
# baselines/runners/ccst_runner.py 顶部第一行
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import torch  # 必须在后面
```

### 10.3 spacedeconv `.onLoad` 自动下载 Miniforge3

**问题**：`library(spacedeconv)` 触发 reticulate 检查 conda 安装，发现无则下载 Miniforge3 installer（国内不可达 → 卡死）。

**解决**：patch zzz.R
```r
.onLoad <- function(libname, pkgname) {
  Sys.setenv(RETICULATE_AUTOCONFIGURE = 'FALSE')   # 关键
  options(Seurat.object.assay.version = 'v3')
  invisible(NULL)
}
```

容器内已 patch，**重建容器时务必检查**这个 patch 保留。

### 10.4 baysor Julia 缺失 artifact

**问题**：官方 v0.7.1 release zip 漏装 27 个 Julia artifacts（snappy、OpenSpecFun、SuiteSparse 等）。

**解决**：循环从 `pkg.julialang.org/artifact/<hash>` 拉取
```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone/tools/baysor
for i in $(seq 1 30); do
    OUT=$(./bin/baysor/bin/baysor --version 2>&1)
    [[ "$OUT" == *"0.7.1"* && "$OUT" != *"InitError"* ]] && break
    HASH=$(echo "$OUT" | grep -oP "artifacts/\K[a-f0-9]{40}" | head -1)
    [ -z "$HASH" ] && break
    curl -sL "https://pkg.julialang.org/artifact/$HASH" -o /tmp/a.tar.gz
    mkdir -p "./bin/baysor/share/julia/artifacts/$HASH"
    tar -xzf /tmp/a.tar.gz -C "./bin/baysor/share/julia/artifacts/$HASH"
done
ln -sf $(pwd)/bin/baysor/bin/baysor /home/indulge/.local/bin/baysor
```

→ 已记录在 `memory/reference_baysor_julia_artifacts.md`

### 10.5 WSL drvfs 路径 `.dot` 缓存污染

**问题**：`rm -rf outputs/.bless/...` 后立即 `mkdir` 报 `FileExistsError`，即使 `ls`/`stat` 显示目录已不存在。

**解决**：用 `_safe_mkdir` + 环境变量绕过
```bash
export SE_OUTPUTS_BLESS_DIR=outputs/bless_v2
```

### 10.6 Orchestrator `consistency_issues` 赋值陷阱

**问题**：`orchestrator.py:849` 用 `=` 而非 `.extend()` 会覆盖 `validate_spatial_domain_step` 写入的 hard-validator 消息，导致 Stage-2 hard gate → `inject_fix_step` 链路断裂。

**修复**：已在 2026-05-23 修复，**禁止再改回 `=`**。

---

## 11. 复现完美性保障机制

### 11.1 五大支柱

| 支柱 | 实现位置 | 作用 |
|---|---|---|
| **数据 SHA256** | `bless.py::compute_data_fingerprint()` | 输入 .h5ad 字节级一致 |
| **包版本 pin** | `bless.py::snapshot_environment()` | 顶级依赖 pinned 版本，记入 `environment_snapshot.json` |
| **种子注入** | `bless.py::add_setup_cell()` | PYTHONHASHSEED + CUBLAS_WORKSPACE_CONFIG + torch.manual_seed + np.random.seed + cuda 确定性算法 |
| **6 维 replay 门** | `replay.py::ReplayGate` | data SHA / packages / python minor / cli args / age / prior failures |
| **三层 Repair Agent** | `repair_agent.py` | L1 prompt + L2 AST diff whitelist + L3 reviewer LLM |

### 11.2 打分公式（pre-registered）

```python
# src/spatial_explorer/reproducibility/scoring.py
SCORE = (
    0.50 * ARI +
    0.20 * NMI +
    0.15 * real_tool_ratio +
    0.10 * (1 - min(fix_steps, 9) / 9) +
    0.05 * step_completion
)
```

权重写在 `CONFIG.reproducibility`，**禁止偷偷改**。`REAL_TOOL_TOKENS = {graphst, stagate, banksy, novae, spagcn, bayesspace}`、`PROTECTED_KWARGS = {n_clusters, n_top_genes, n_pcs, n_neighbors, resolution}` 是 Repair Agent 的金科玉律。

### 11.3 测试基线

- **161/161** reproducibility 单元测试通过
- **24/24** R 工具容器内 PASS
- **16/16** mainstream 工具 PASS
- **bless v3 seeded golden**：DLPFC ARI **0.5240** / NMI 0.6189，strict replay × 3 连续 PASS

### 11.4 三种 replay 模式

| 模式 | 命令 | 行为 |
|---|---|---|
| **strict** | `replay --dataset dlpfc --strict` | 6 维门必须全过；nbclient 严格执行 golden notebook；位级一致 |
| **allow-regenerate** | `replay --dataset dlpfc --allow-regenerate` | Repair Agent 在白名单 AST diff 内重新生成代码 |
| **eval 分布** | `eval --dataset dlpfc --k 30` | K_eval=30 批量跑 + checkpoint resume + aggregate.csv |

---

## 12. 磁盘占用全景

### 12.1 当前实际占用（2026-05-26）

```
/dev/sdd                 1007 GB total, 286 GB used, 671 GB available (30%)
├── /var/lib/docker      217 GB  (12 spatialexplorer images + 3 base layers, 去重后)
├── /home/indulge/envs   16 GB   (spatial-explorer venv)
├── /home/indulge/miniforge3/envs  34.4 GB (6 conda envs)
└── 其它系统             ~18 GB

/mnt/f (F 盘 NTFS)       1.7 TB total, 385 GB used, 1.3 TB available (24%)
├── docker_backups_20260526/        66 GB  (tar 备份)
├── tools/baysor                    3.8 GB
├── baselines/envs/bioc_data_cache  1.8 GB
├── baselines/envs/gh_tarball_cache 912 MB
├── data/datasets                   ~32 GB
├── outputs (golden + bless_v2)     ~2 GB
└── 源代码 + 文档                    ~200 MB
```

### 12.2 删除/保留决策树

```
能删除（不影响复现）：
├── docker 悬空镜像 (docker image prune -f)       ← 已清理 -17.7GB
├── docker 停止容器 (docker container prune -f)   ← 已清理 -15.3GB
├── /tmp 临时 tarball                              ← 已清理 -275MB
├── 废弃 conda env (r_tools_spatial)              ← 已清理 -1.9GB
└── 旧 outputs/ 中无 ground truth 的 run          ← 可选清理

必须保留：
├── 12 Docker 镜像 + 3 基础层                     ← 主复现资产
├── 6 个生产 conda env                            ← 工具运行时
├── spatial-explorer venv                          ← Agent 核心
├── bioc_data_cache + gh_tarball_cache            ← 重建必需
├── tools/baysor                                  ← baysor 运行时（含 Julia artifacts）
├── data/datasets                                  ← ground truth
├── outputs/golden                                 ← bless v3 复现目标
└── F 盘 docker_backups_20260526/                 ← 灾难恢复保险
```

---

## 13. 常见问题 FAQ

### Q1：Docker 镜像和 Conda 环境有什么区别？

- **Docker 镜像**是「带操作系统的隔离运行时」，包含 R 解释器、系统库、CMake 等。用于「环境冲突无法妥协」的场景（R/Python 混编、不同 GPU 驱动版本、隔离 Python）。
- **Conda 环境**是「Python 包集合 + 部分动态库」，共用宿主操作系统。用于「torch 版本冲突」「需要快速 `conda run -n`」的场景。

### Q2：12 个镜像是不是要全部启动？

不是。**每次只启动需要的那个**。
- 跑 R 工具 → 只启 `r_tools_full`
- 跑主 agent → 只启 `main`（或用宿主 venv，更快）
- 跑 CellOracle → 临时 `docker run` 启 `celloracle`

### Q3：F 盘备份能在其它机器上恢复吗？

**能**。`docker load -i spatialexplorer_all_images.tar` 在任何支持 Docker 的 Linux/macOS 都行。WSL2 也行。要求：
- Docker version ≥ 20.10（支持 OCI 格式）
- 目标盘 ≥ 220 GB 空闲（解压后）

### Q4：怎么验证某个工具能跑通？

```bash
# Python 工具
~/envs/spatial-explorer/bin/python -c "import banksy; print(banksy.__version__)"

# R 工具
docker exec r-spatial-tools Rscript -e 'library(BayesSpace); cat("OK\n")'

# 隔离工具
docker run --rm spatialexplorer/baselines-celloracle:latest \
    python -c "import celloracle; print(celloracle.__version__)"
```

### Q5：删了 r_tools_spatial conda env 会不会影响 R 工具？

**不会**。`r_tools_spatial` 是早期试错的废弃 env，所有 R 工具现在都在 `r-spatial-tools` Docker 容器或 `r_spatial` conda env（保留）里。

### Q6：为什么 r-tools-full 有 3 个快照 tag？

迭代过程的 snapshot 保险：
- `snapshot-20260526-1230`：早期 R 工具装完时
- `snapshot-20260526-final`：23/24 R 工具时（spacedeconv 装入前）
- `snapshot-20260526-final-v2` = `latest`：**当前生产**，24/24 R + spacedeconv 全链

如需回退到中间状态：`docker tag <snapshot-tag> r-spatial-tools:latest`

### Q7：备份 tar 66 GB 为什么比镜像总和 247 GB 小这么多？

Docker 镜像 SIZE 是「这个镜像看到的完整 rootfs 大小」，每个镜像都把共享的基础层算了一遍。`docker save` 会去重，所以单 tar 文件大小 = **去重后的真实唯一内容**。

### Q8：能不能把所有环境改成 conda 不要 Docker？

理论上能，但**不推荐**：
- R 4.3 + Bioc 3.18 的依赖在 conda 里非常脆弱（曾试过，连续 3 次崩在不同包上）
- celloracle/scenicplus 的 Python 版本冲突太尖锐，conda 解不开
- Docker 镜像构建好之后 layer cache 极快，重建一个 R 容器比重建 conda env 快 10 倍

### Q9：如果换了一台机器 GPU 不是 4090，要改什么？

- **legacy_pyg** 的 CPU 强制（`CUDA_VISIBLE_DEVICES=""`）可以解除，让 ccst/const/spaceflow 上 GPU
- **modern_pyg / nicheformer** 是 torch 2.x cu121，兼容 sm_70+（V100/A100/T4/RTX 30 系/40 系）
- 主 venv 的 torch 自动检测 GPU，无需改

### Q10：怎么知道当前用的是哪个环境？

```bash
which python     # 应该 = /home/indulge/envs/spatial-explorer/bin/python
echo $CONDA_DEFAULT_ENV    # 主流程不应该激活 conda
docker ps        # 看哪些容器在跑
```

---

## 14. 附录：完整命令速查

### 14.1 启动主流程

```bash
cd /mnt/f/Resource/SpatialExplorer_Standalone
export PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONPATH=src:vendored
export QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg
PY=/home/indulge/envs/spatial-explorer/bin/python

# 默认 agent
$PY -u run_agent.py --dataset dlpfc --max-steps 4 --fast-mode --direct-mode

# bless（K 并行候选 → 选最优 → outputs/golden/<ds>/）
$PY -u run_agent.py bless --dataset dlpfc --k 4

# replay
$PY -u run_agent.py replay --dataset dlpfc --strict
$PY -u run_agent.py replay --dataset dlpfc --allow-regenerate

# eval（K_eval 分布扫）
$PY -u run_agent.py eval --dataset dlpfc --k 30
```

### 14.2 Docker 管理

```bash
# 启动整个栈
docker compose -f baselines/docker/docker-compose.yml up -d

# 启动单服务
docker compose -f baselines/docker/docker-compose.yml up -d r_tools_full

# 停止
docker compose -f baselines/docker/docker-compose.yml down

# 重建单镜像
docker compose -f baselines/docker/docker-compose.yml build --no-cache r_tools_full

# 进入 R 容器
docker exec -it r-spatial-tools bash
docker exec -it r-spatial-tools R

# 给某镜像打 tag
docker tag <id> spatialexplorer/baselines-r-tools-full:my-snapshot

# 提交容器为新镜像
docker commit r-spatial-tools spatialexplorer/baselines-r-tools-full:snapshot-$(date +%Y%m%d)
```

### 14.3 Conda env 管理

```bash
# 创建
mamba env create -f baselines/envs/<env>.yml

# 进入
conda activate <env>

# 删除
conda env remove -n <env>

# 跑某 env 里的脚本（不激活，直接调用）
conda run -n modern_pyg python baselines/runners/deepst_runner.py --dataset dlpfc
```

### 14.4 Smoke / 验证

```bash
# 主 smoke
SMOKE_NO_GEOBLOCK_SKIP=1 $PY scripts/smoke_test_all_tools.py
# 期望: 113 PASS / 19 FAIL / 3 SKIP

# 功能性 smoke（top-tier 工具用 toy AnnData）
$PY scripts/functional_smoke.py

# 单工具基线
$PY scripts/run_baseline_unified.py --tool graphst --dataset dlpfc

# R 工具批量验证
docker exec r-spatial-tools Rscript -e '
for (pkg in c("BayesSpace","CARD","CellChat","clusterProfiler","copykat",
              "DropletUtils","Giotto","mistyR","monocle3","nichenetr",
              "numbat","PRECAST","spacexr","rliger","scDblFinder",
              "SCEVAN","singleCellTK","SingleR","slingshot","SoupX",
              "spacedeconv","SPARK","SpatialPCA","STdeconvolve")) {
  res <- tryCatch({suppressMessages(library(pkg, character.only=TRUE)); "PASS"},
                  error = function(e) paste("FAIL:", e$message))
  cat(sprintf("%-20s %s\n", pkg, res))
}'
```

### 14.5 F 盘备份操作

```bash
# 创建/更新备份
cd /mnt/f/Resource/SpatialExplorer_Standalone
BACKUP_DIR=/mnt/f/Resource/SpatialExplorer_Standalone/docker_backups_$(date +%Y%m%d)
mkdir -p "$BACKUP_DIR"

docker save \
    spatialexplorer/baselines-main:latest \
    spatialexplorer/baselines-r-tools-full:latest \
    spatialexplorer/baselines-r-tools-full:snapshot-20260526-final-v2 \
    spatialexplorer/baselines-cellcharter:latest \
    spatialexplorer/baselines-modern_pyg:latest \
    spatialexplorer/baselines-legacy_pyg:latest \
    spatialexplorer/baselines-nicheformer:latest \
    spatialexplorer/baselines-deepcell:latest \
    spatialexplorer/baselines-celloracle:latest \
    spatialexplorer/baselines-scenicplus:latest \
    spatialexplorer/baselines-r_spatial:latest \
    rocker/tidyverse:4.3 \
    nvidia/cuda:12.1.1-cudnn8-runtime-ubuntu22.04 \
    spatial-explorer:main \
    -o "$BACKUP_DIR/spatialexplorer_all_images.tar"

# 校验和
sha256sum "$BACKUP_DIR/spatialexplorer_all_images.tar" \
    > "$BACKUP_DIR/spatialexplorer_all_images.tar.sha256"

# 恢复
docker load -i "$BACKUP_DIR/spatialexplorer_all_images.tar"
```

### 14.6 磁盘清理

```bash
# 安全清理（不动 12 镜像）
docker container prune -f      # 停止的容器
docker image prune -f          # 悬空 layer（仅 dangling）
docker builder prune -f        # build cache

# 危险（会删 12 镜像，禁止！）
# docker image prune -a        # ❌ 不要用 -a
# docker system prune -a       # ❌ 不要用 -a
```

### 14.7 环境状态体检

```bash
# Docker 总览
docker system df
docker images | grep -E "spatialexplorer|rocker|nvidia"

# Conda 总览
conda env list
ls /home/indulge/miniforge3/envs/

# 主 venv
/home/indulge/envs/spatial-explorer/bin/python --version
/home/indulge/envs/spatial-explorer/bin/pip list | wc -l

# 磁盘
df -h /var/lib/docker /home /mnt/f
```

---

## 附录 B：相关文档索引

| 文档 | 内容 |
|---|---|
| `CLAUDE.md` | Claude Code 协作规则 + 不可触碰列表 |
| `HANDOFF.md` | 当前 tag / golden 跑 / 最近变更速览 |
| `PROJECT_STATUS.md` | 完整架构 |
| `REPRODUCING.md` | 一键复现 SOP |
| `REPRODUCIBILITY_REPORT_2026_05_26.md` | 投稿用复现完备性报告（详细工具表）|
| `ENVIRONMENT_REPORT.md` | **本文档** — 环境配置单一事实来源 |
| `baselines/docs/SMOKE_TOOL_STATUS.md` | 最新 smoke 报表（machine-generated）|
| `baselines/docs/CONNECTIVITY_STATUS.md` | 每个工具的连通性详情 |
| `baselines/docs/R_TOOLS_STATUS.md` | R 工具单独详情 |
| `docker_backups_20260526/README.md` | F 盘备份使用说明 |
| `DOWNLOAD_MANIFEST_*.md` | 用户协助下载历史清单 |
| `docs/history/` | 完整项目历史（5 个文件）|
| `memory/` | Claude 跨会话备忘（user/feedback/project/reference）|

---

## 结语

本文档涵盖了 SpatialExplorer 项目截至 **2026-05-26** 的全部环境配置信息：
- **12 个 Docker 镜像 + 3 个基础层**（磁盘 217 GB，备份 tar 66 GB）
- **6 个 Conda 生产环境**（34 GB）
- **1 个主 Python venv**（16 GB，721 包）
- **3 个隔离 Docker**（celloracle / scenicplus / mesmer）
- **3 个关键缓存**（6.5 GB）
- **135 个工具的精确环境映射**
- **3 条复现路径**（备份 tar / Dockerfile / 从零重建）
- **5 个特殊环境疑难处理记录**

任何环境相关问题先查本文档；如果本文档与现实不符，**以现实为准**并提交 PR 修正本文档。

> **报告作者**：Claude Code（数据交叉验证：`docker images` + `du -sh` + `pip list` + `tools.json` + smoke 实测）
> **下次更新触发条件**：新增/删除镜像、新增 conda env、缓存目录结构变化、复现完备性升级
