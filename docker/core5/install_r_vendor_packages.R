options(repos = c(CRAN = "https://cloud.r-project.org"), timeout = 120)

vendor_dir <- "/opt/core5-r-packages"

install_if_missing <- function(pkg, source_path = NULL) {
  if (requireNamespace(pkg, quietly = TRUE)) {
    cat(pkg, as.character(utils::packageVersion(pkg)), "already installed\n")
    return(invisible(TRUE))
  }
  if (!is.null(source_path) && file.exists(source_path)) {
    install.packages(source_path, repos = NULL, type = "source")
  } else {
    install.packages(pkg)
  }
  if (!requireNamespace(pkg, quietly = TRUE)) {
    stop("failed to install ", pkg)
  }
  cat(pkg, as.character(utils::packageVersion(pkg)), "installed\n")
}

pkg_file <- function(filename) file.path(vendor_dir, filename)

for (pkg in c("BiocManager", "msigdbr", "wrMisc", "concaveman", "scatterpie", "ggcorrplot")) {
  install_if_missing(pkg)
}

local_packages <- c(
  "tidyselect_1.2.1.tar.gz",
  "dbplyr_2.5.2.tar.gz",
  "filelock_1.0.3.tar.gz",
  "rdist_0.0.5.tar.gz",
  "pbapply_1.7-4.tar.gz",
  "rjson_0.2.23.tar.gz",
  "magick_2.9.1.tar.gz",
  "BiocFileCache_2.10.2.tar.gz",
  "BRISC_1.0.6.tar.gz",
  "BiocVersion_3.18.1.tar.gz",
  "SpatialExperiment_1.12.0.tar.gz",
  "nnSVG_1.6.4.tar.gz",
  "CARD_1.1.tar.gz"
)

missing_files <- local_packages[!file.exists(pkg_file(local_packages))]
if (length(missing_files)) {
  stop("missing local package archives: ", paste(missing_files, collapse = ", "))
}

install.packages(pkg_file(local_packages), repos = NULL, type = "source")

for (pkg in c("SpatialExperiment", "nnSVG", "CARD")) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    stop("failed to load local package ", pkg)
  }
  cat(pkg, as.character(utils::packageVersion(pkg)), "ready\n")
}
