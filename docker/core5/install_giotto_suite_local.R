options(
  repos = c(CRAN = "https://cloud.r-project.org"),
  timeout = 1200
)

install_cran <- function(pkgs) {
  missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
  if (!length(missing)) {
    return(invisible(TRUE))
  }
  install.packages(missing, Ncpus = 4)
}

install_bioc <- function(pkgs) {
  if (!requireNamespace("BiocManager", quietly = TRUE)) {
    install.packages("BiocManager")
  }
  missing <- pkgs[!vapply(pkgs, requireNamespace, logical(1), quietly = TRUE)]
  if (!length(missing)) {
    return(invisible(TRUE))
  }
  BiocManager::install(missing, ask = FALSE, update = FALSE, Ncpus = 4)
}

install_local <- function(path) {
  if (!file.exists(path)) {
    stop("Missing local Giotto archive: ", path)
  }
  install.packages(path, repos = NULL, type = "source", dependencies = FALSE)
}

install_cran(c(
  "checkmate",
  "ClusterR",
  "colorRamp2",
  "cowplot",
  "data.table",
  "dbscan",
  "deldir",
  "farver",
  "fitdistrplus",
  "ggdendro",
  "ggplot2",
  "ggraph",
  "ggrepel",
  "gtools",
  "igraph",
  "irlba",
  "jsonlite",
  "lifecycle",
  "magick",
  "magrittr",
  "matrixStats",
  "plotly",
  "progressr",
  "RColorBrewer",
  "Rcpp",
  "reshape2",
  "reticulate",
  "Rfast",
  "Rtsne",
  "R.utils",
  "rlang",
  "scales",
  "scattermore",
  "terra",
  "uwot"
))

install_bioc(c(
  "ComplexHeatmap",
  "lfa",
  "limma",
  "qvalue"
))

archive_dir <- "/opt/giotto-suite"
install_local(file.path(archive_dir, "GiottoUtils-main.tar.gz"))
install_local(file.path(archive_dir, "GiottoClass-main.tar.gz"))
install_local(file.path(archive_dir, "GiottoVisuals-main.tar.gz"))
install_local(file.path(archive_dir, "Giotto-master.tar.gz"))

for (pkg in c("GiottoUtils", "GiottoClass", "GiottoVisuals", "Giotto")) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    stop("Package did not install: ", pkg)
  }
  cat(pkg, as.character(utils::packageVersion(pkg)), "ready\n")
}
