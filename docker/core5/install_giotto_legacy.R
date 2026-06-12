options(repos = c(CRAN = "https://cloud.r-project.org"), timeout = 300)

install_if_missing <- function(pkg) {
  if (requireNamespace(pkg, quietly = TRUE)) {
    cat(pkg, as.character(utils::packageVersion(pkg)), "already installed\n")
    return(invisible(TRUE))
  }
  install.packages(pkg)
  if (!requireNamespace(pkg, quietly = TRUE)) {
    cat("warning: ", pkg, " did not load immediately after install; final Giotto install will verify dependencies\n", sep = "")
    return(invisible(FALSE))
  }
  cat(pkg, as.character(utils::packageVersion(pkg)), "installed\n")
}

for (pkg in c(
  "ClusterR",
  "cowplot",
  "dbscan",
  "fitdistrplus",
  "ggdendro",
  "ggraph",
  "ggrepel",
  "plotly",
  "reticulate",
  "Rfast",
  "Rtsne",
  "R.utils",
  "uwot"
)) {
  install_if_missing(pkg)
}

for (pkg in c("ComplexHeatmap", "lfa", "limma", "qvalue")) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    if (!requireNamespace("BiocManager", quietly = TRUE)) install.packages("BiocManager")
    BiocManager::install(pkg, ask = FALSE, update = FALSE)
  }
  if (!requireNamespace(pkg, quietly = TRUE)) stop("failed to install ", pkg)
  cat(pkg, as.character(utils::packageVersion(pkg)), "ready\n")
}

install.packages("/opt/giotto-legacy/Giotto-master", repos = NULL, type = "source")
stopifnot(requireNamespace("Giotto", quietly = TRUE))
cat("Giotto", as.character(utils::packageVersion("Giotto")), "ready\n")
