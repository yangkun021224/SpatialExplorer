#!/usr/bin/env Rscript

options(repos = c(CRAN = "https://cloud.r-project.org"))

ensure_package <- function(pkg, installer) {
  cat("\n==", pkg, "==\n")
  if (requireNamespace(pkg, quietly = TRUE)) {
    cat("already installed:", as.character(utils::packageVersion(pkg)), "\n")
    return(TRUE)
  }
  ok <- tryCatch({
    installer(pkg)
    requireNamespace(pkg, quietly = TRUE)
  }, error = function(e) {
    cat("install error:", conditionMessage(e), "\n")
    FALSE
  })
  if (ok) {
    cat("installed:", as.character(utils::packageVersion(pkg)), "\n")
  } else {
    cat("not installed\n")
  }
  ok
}

if (!requireNamespace("BiocManager", quietly = TRUE)) {
  install.packages("BiocManager")
}
if (!requireNamespace("remotes", quietly = TRUE)) {
  install.packages("remotes")
}

install_cran <- function(pkg) install.packages(pkg)
install_bioc <- function(pkg) BiocManager::install(pkg, ask = FALSE, update = FALSE)

cran_packages <- c("msigdbr", "Seurat", "Giotto", "SpaCCI")
bioc_packages <- c("SpatialExperiment", "nnSVG", "fgsea", "GSVA", "clusterProfiler", "AUCell")

results <- list()
for (pkg in cran_packages) {
  results[[pkg]] <- ensure_package(pkg, install_cran)
}
for (pkg in bioc_packages) {
  results[[pkg]] <- ensure_package(pkg, install_bioc)
}

cat("\n== summary ==\n")
for (pkg in names(results)) {
  cat(pkg, if (isTRUE(results[[pkg]])) "ready" else "failed", "\n")
}
