#!/usr/bin/env Rscript
# Install 16 missing R tools for SpatialExplorer baselines
# Run in r_spatial conda environment

cat("=== Installing R Tools ===\n")
cat("R version:", R.version.string, "\n")
cat("Library path:", .libPaths()[1], "\n\n")

# Ensure BiocManager and devtools are available
if (!requireNamespace("BiocManager", quietly = TRUE)) {
  install.packages("BiocManager", repos = "https://mirrors.tuna.tsinghua.edu.cn/CRAN/")
}
if (!requireNamespace("devtools", quietly = TRUE)) {
  install.packages("devtools", repos = "https://mirrors.tuna.tsinghua.edu.cn/CRAN/")
}

library(BiocManager)
library(devtools)

# Track results
results <- list()

# Function to safely install and record result
safe_install <- function(name, install_fn) {
  cat("\n=== Installing", name, "===\n")
  tryCatch({
    install_fn()
    if (requireNamespace(name, quietly = TRUE)) {
      cat("[SUCCESS]", name, "installed and loadable\n")
      results[[name]] <<- "SUCCESS"
    } else {
      cat("[PARTIAL]", name, "installed but not loadable\n")
      results[[name]] <<- "PARTIAL"
    }
  }, error = function(e) {
    cat("[FAILED]", name, ":", conditionMessage(e), "\n")
    results[[name]] <<- "FAILED"
  })
}

# Bioconductor packages (6)
cat("\n### Bioconductor Packages ###\n")
safe_install("clusterProfiler", function() BiocManager::install("clusterProfiler", update = FALSE, ask = FALSE))
safe_install("DropletUtils", function() BiocManager::install("DropletUtils", update = FALSE, ask = FALSE))
safe_install("mistyR", function() BiocManager::install("mistyR", update = FALSE, ask = FALSE))
safe_install("scDblFinder", function() BiocManager::install("scDblFinder", update = FALSE, ask = FALSE))
safe_install("singleCellTK", function() BiocManager::install("singleCellTK", update = FALSE, ask = FALSE))
safe_install("STdeconvolve", function() BiocManager::install("STdeconvolve", update = FALSE, ask = FALSE))

# CRAN package (1)
cat("\n### CRAN Packages ###\n")
safe_install("rliger", function() install.packages("rliger", repos = "https://mirrors.tuna.tsinghua.edu.cn/CRAN/"))

# GitHub packages (9)
cat("\n### GitHub Packages ###\n")
safe_install("CARD", function() devtools::install_github("YingMa0107/CARD", upgrade = "never"))
safe_install("CellChat", function() devtools::install_github("jinworks/CellChat", upgrade = "never"))
safe_install("Giotto", function() devtools::install_github("drieslab/Giotto", upgrade = "never"))
safe_install("monocle3", function() devtools::install_github("cole-trapnell-lab/monocle3", upgrade = "never"))
safe_install("nichenetr", function() devtools::install_github("saeyslab/nichenetr", upgrade = "never"))
safe_install("numbat", function() devtools::install_github("kharchenkolab/numbat", upgrade = "never"))
safe_install("spacexr", function() devtools::install_github("dmcable/spacexr", upgrade = "never"))  # RCTD
safe_install("SCEVAN", function() devtools::install_github("AntonioDeFalco/SCEVAN", upgrade = "never"))
safe_install("SPOTlight", function() devtools::install_github("MarcElosua/SPOTlight", upgrade = "never"))  # spacedeconv

# Summary
cat("\n\n=== Installation Summary ===\n")
success_count <- sum(sapply(results, function(x) x == "SUCCESS"))
partial_count <- sum(sapply(results, function(x) x == "PARTIAL"))
failed_count <- sum(sapply(results, function(x) x == "FAILED"))

cat("SUCCESS:", success_count, "/", length(results), "\n")
cat("PARTIAL:", partial_count, "/", length(results), "\n")
cat("FAILED:", failed_count, "/", length(results), "\n\n")

for (name in names(results)) {
  cat(sprintf("%-20s %s\n", name, results[[name]]))
}

# Exit with appropriate code
if (failed_count > 0) {
  quit(status = 1)
} else {
  quit(status = 0)
}
