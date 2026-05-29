#!/usr/bin/env Rscript
# Post-create installer for r_spatial conda env.
#
# Installs all R-side packages not on conda-forge / bioconda:
#
# CRAN head packages:
#   - DR.SC       (PRECAST dep)
#   - PRECAST
#   - SoupX
#   - rliger
#
# GitHub (CRAN-archived or only on GH):
#   - SPARK       (xzhoulab/SPARK)
#   - SpatialPCA  (shangll123/SpatialPCA)
#
# Bioconductor 3.18 add-ons (for tools registered in tools.json as R_bioconductor):
#   - clusterProfiler, DropletUtils, scDblFinder, singleCellTK,
#     SingleR, slingshot, STdeconvolve, mistyR
#
# Invoke after `mamba env create -f r_spatial.yml`:
#   conda activate r_spatial
#   R_ENVIRON_USER=/dev/null GITHUB_PAT="" \
#     Rscript baselines/envs/r_spatial_postinstall.R

# Defensive: even if caller forgot the env var, force a clean GITHUB_PAT
# (avoids HTTP 401 if some other token leaked in).
Sys.unsetenv("GITHUB_PAT")
Sys.unsetenv("GITHUB_TOKEN")

# Where conda's R lives: the lib path under the active conda env.
conda_lib <- file.path(Sys.getenv("CONDA_PREFIX"), "lib", "R", "library")
if (nzchar(conda_lib) && dir.exists(conda_lib)) {
  .libPaths(conda_lib)  # collapse to conda-only; ignore user lib
  cat(sprintf("[postinstall] libPaths set to: %s\n", conda_lib))
}

# Make sure compiler chain is on PATH (conda-installed gcc_linux-64).
Sys.setenv(PATH = paste(file.path(Sys.getenv("CONDA_PREFIX"), "bin"),
                        Sys.getenv("PATH"), sep = ":"))

# CN mirror for CRAN: cloud.r-project.org is 50 B/s–10 KB/s from CN, blowing
# the 15-min budget on every monocle3/nichenetr/spacedeconv dep tree.
# TUNA serves CRAN at MB/s and stays in sync with cloud.r-project.org.
# Bioconductor handled separately via BiocManager (which uses its own mirror).
repos <- c(CRAN = "https://mirrors.tuna.tsinghua.edu.cn/CRAN")
options(repos = repos, Ncpus = max(1, parallel::detectCores() - 1))
# Tell BiocManager to use a CN mirror too (default is bioconductor.org).
options(BioC_mirror = "https://mirrors.tuna.tsinghua.edu.cn/bioconductor")

# CN network: codeload.github.com is reachable but slow (20-200 KB/s).
# R's default download.file timeout is 60s — a 5 MB tarball at 50 KB/s blows
# that out. Bump to 15 min so install_github tarball downloads can finish.
# Also force wget as the download method: libcurl/wininet honor the timeout
# differently and bail mid-stream on slow connections, but wget will keep
# pulling until the connection actually dies.
options(timeout = 900, download.file.method = "wget", download.file.extra = "--tries=5 --timeout=30 --waitretry=10 -c")

# Pre-install BiocManager and merge its repository list into the active repos.
# Without this, remotes::install_local(dependencies = TRUE) can't resolve
# Bioconductor transitive deps (ComplexHeatmap for CellChat, fgsea for
# nichenetr, ggtree / Rsamtools for numbat, edgeR for SCEVAN, the
# DelayedArray / S4Vectors / BiocGenerics chain for monocle3, ...) and the
# GH installs all fail with "there is no package called 'X'".
if (!requireNamespace("BiocManager", quietly = TRUE)) {
  install.packages("BiocManager", repos = repos)
}
# BiocManager::repositories() reads BioC_mirror (set above to TUNA) and the
# current CRAN repo, returning the full Bioc-3.18 + CRAN URL list.
options(repos = BiocManager::repositories())

# Pre-staged GH tarballs (saves 10-30 min/pkg of slow codeload.github.com
# transfers from CN). Bind-mounted at /opt/gh_tarball_cache by Dockerfile.
# File naming: <pkgname>-HEAD.tar.gz. If a cached file exists for the package,
# use remotes::install_local on it instead of remotes::install_github.
gh_cache_dir <- "/opt/gh_tarball_cache"
cached_tarball <- function(pkg) {
  f <- file.path(gh_cache_dir, sprintf("%s-HEAD.tar.gz", pkg))
  if (file.exists(f)) f else NA_character_
}

install_if_missing <- function(pkg, source = c("cran", "github"), repo = NULL) {
  source <- match.arg(source)
  if (requireNamespace(pkg, quietly = TRUE)) {
    cat(sprintf("[postinstall] %s already installed — skipping\n", pkg))
    return(invisible(TRUE))
  }
  cat(sprintf("[postinstall] installing %s from %s\n", pkg, source))
  tryCatch({
    if (source == "cran") {
      install.packages(pkg, repos = repos)
    } else {
      if (!requireNamespace("remotes", quietly = TRUE))
        install.packages("remotes", repos = repos)
      tb <- cached_tarball(pkg)
      if (!is.na(tb)) {
        cat(sprintf("[postinstall] using cached GH tarball: %s\n", tb))
        remotes::install_local(tb, upgrade = "never", quiet = FALSE,
                               dependencies = TRUE)
      } else {
        cat(sprintf("[postinstall] no cached tarball for %s — downloading from GH\n", pkg))
        remotes::install_github(repo, upgrade = "never", quiet = FALSE)
      }
    }
  }, error = function(e) {
    cat(sprintf("[postinstall] FAIL %s: %s\n", pkg, conditionMessage(e)))
  })
  if (!requireNamespace(pkg, quietly = TRUE)) {
    cat(sprintf("[postinstall] WARN: %s not loadable — continuing\n", pkg))
    return(invisible(FALSE))
  }
  cat(sprintf("[postinstall] OK: %s\n", pkg))
  return(invisible(TRUE))
}

install_if_missing("DR.SC",      source = "cran")
install_if_missing("PRECAST",    source = "cran")
install_if_missing("SoupX",      source = "cran")
install_if_missing("rliger",     source = "cran")
install_if_missing("SPARK",      source = "github", repo = "xzhoulab/SPARK")
install_if_missing("SpatialPCA", source = "github", repo = "shangll123/SpatialPCA")

# Pre-install GH-only / CRAN-archived sub-dependencies BEFORE the main GH
# packages that depend on them. remotes::install_local(dependencies = TRUE)
# can't resolve these via CRAN/Bioc (they were archived or never on CRAN),
# but install_if_missing() will pick up our cached tarball for each one.
# Order matters: each sub-dep must be installed before its parent.
gh_subdeps <- list(
  c("speedglm",     "cole-trapnell-lab/speedglm"),   # monocle3 dep
  c("BPCells",      "bnprks/BPCells"),               # monocle3 dep
  c("yaGST",        "miccec/yaGST"),                 # SCEVAN dep
  c("scistreer",    "YuLab-SMU/scistreer"),          # numbat dep
  c("immunedeconv", "omnideconv/immunedeconv")       # spacedeconv dep
)
for (sd in gh_subdeps) {
  install_if_missing(sd[1], source = "github", repo = sd[2])
}

# Additional GitHub-only R packages used by tools in tools.json.
# Each pulls its own large dep tree, so we install eagerly in the Docker
# layer to keep first-run latency low.
install_if_missing("CARD",        source = "github", repo = "YingMa0107/CARD")
install_if_missing("CellChat",    source = "github", repo = "sqjin/CellChat")
install_if_missing("copykat",     source = "github", repo = "navinlabcode/copykat")
# Giotto disabled: its current HEAD requires R >= 4.5 (GiottoUtils dep),
# but the conda env pins R 4.3 for Bioconductor 3.18 compatibility. Skip.
# install_if_missing("Giotto",      source = "github", repo = "drieslab/Giotto")
install_if_missing("monocle3",    source = "github", repo = "cole-trapnell-lab/monocle3")
install_if_missing("nichenetr",   source = "github", repo = "saeyslab/nichenetr")
install_if_missing("numbat",      source = "github", repo = "kharchenkolab/numbat")
install_if_missing("spacexr",     source = "github", repo = "dmcable/spacexr")   # RCTD
install_if_missing("SCEVAN",      source = "github", repo = "AntonioDeFalco/SCEVAN")
install_if_missing("spacedeconv", source = "github", repo = "omnideconv/spacedeconv")

# Bioconductor 3.18 add-ons. BiocManager picks up the active R version
# (R 4.3 inside the conda env) → maps to Bioc 3.18.
if (!requireNamespace("BiocManager", quietly = TRUE)) {
  install.packages("BiocManager", repos = repos)
}
bioc_pkgs <- c("clusterProfiler", "DropletUtils", "scDblFinder",
               "singleCellTK", "SingleR", "slingshot",
               "STdeconvolve", "mistyR")
for (p in bioc_pkgs) {
  if (requireNamespace(p, quietly = TRUE)) {
    cat(sprintf("[postinstall] Bioc: %s already installed — skipping\n", p))
    next
  }
  cat(sprintf("[postinstall] Bioc: installing %s\n", p))
  tryCatch({
    BiocManager::install(p, version = "3.18", ask = FALSE, update = FALSE)
    if (!requireNamespace(p, quietly = TRUE))
      cat(sprintf("[postinstall] WARN: %s not loadable after install\n", p))
  }, error = function(e) {
    cat(sprintf("[postinstall] FAIL %s: %s\n", p, conditionMessage(e)))
  })
}

cat("[postinstall] DONE — verifying loads:\n")
verify_pkgs <- c(
  # CRAN / GH
  "BayesSpace", "PRECAST", "SpatialPCA", "SPARK", "DR.SC",
  "SoupX", "rliger",
  # Additional GitHub R tools (Giotto excluded: requires R >= 4.5)
  "CARD", "CellChat", "copykat", "monocle3", "nichenetr",
  "numbat", "spacexr", "SCEVAN", "spacedeconv",
  # Bioconductor 3.18
  "clusterProfiler", "DropletUtils", "scDblFinder", "singleCellTK",
  "SingleR", "slingshot", "STdeconvolve", "mistyR",
  # baseline conda deps
  "Seurat", "harmony", "RhpcBLASctl", "CompQuadForm"
)
for (pkg in verify_pkgs) {
  ok <- requireNamespace(pkg, quietly = TRUE)
  cat(sprintf("  %s %s\n", if (ok) "OK " else "FAIL", pkg))
}
