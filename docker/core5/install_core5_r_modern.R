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

install_cran(c("remotes", "msigdbr"))
install_bioc(c("SpatialExperiment", "nnSVG", "GSVA"))

for (pkg in c("SpatialExperiment", "nnSVG", "GSVA", "msigdbr")) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    stop("Package did not install: ", pkg)
  }
  message(pkg, " ", as.character(utils::packageVersion(pkg)))
}
