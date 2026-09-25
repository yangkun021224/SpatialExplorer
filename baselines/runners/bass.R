#!/usr/bin/env Rscript
# BASS spatial domain detection — invoked by bass_runner.py via conda run -n r_spatial.
# Args: <count_tsv> <coord_tsv> <C_celltypes> <R_domains> <seed> <out_tsv>
#   count_tsv : genes x cells raw counts (rownames=genes, colnames=cells), tab-sep
#   coord_tsv : cells x 2 (rownames=cells, cols x,y), tab-sep
#   out_tsv   : writes cell, domain (spatial domain label z)
suppressMessages({
  library(BASS)
})

args <- commandArgs(trailingOnly = TRUE)
count_tsv <- args[1]; coord_tsv <- args[2]
C <- as.integer(args[3]); R <- as.integer(args[4])
seed <- as.integer(args[5]); out_tsv <- args[6]

set.seed(seed)

env_int <- function(name, default, min_value = 1L) {
  raw <- Sys.getenv(name, unset = "")
  if (raw == "") {
    return(as.integer(default))
  }
  value <- suppressWarnings(as.integer(raw))
  if (is.na(value) || value < min_value) {
    stop(sprintf("%s must be an integer >= %d, got %s", name, min_value, raw))
  }
  value
}

# Defaults follow BenchmarkST's run_BASS/BASS_clustering.rst (aligned 2026-09-25): init mclust, scaleFeature FALSE,
# nsample 1000 (burnin 2000, nSE 3000, nPC 20, C 20). The package defaults used before are
# SE_BASS_INIT_METHOD=kmeans SE_BASS_SCALE_FEATURE=TRUE SE_BASS_NSAMPLE=5000.
burnin <- env_int("SE_BASS_BURNIN", 2000)
nsample <- env_int("SE_BASS_NSAMPLE", 1000)
n_pc <- env_int("SE_BASS_N_PCS", 20)
init_method <- Sys.getenv("SE_BASS_INIT_METHOD", unset = "mclust")
if (!(init_method %in% c("mclust", "kmeans"))) stop("SE_BASS_INIT_METHOD must be mclust or kmeans")
scale_feature <- toupper(Sys.getenv("SE_BASS_SCALE_FEATURE", unset = "FALSE")) %in% c("TRUE", "1", "YES")

cnts <- as.matrix(read.table(count_tsv, header = TRUE, row.names = 1,
                             sep = "\t", check.names = FALSE))
xy <- as.matrix(read.table(coord_tsv, header = TRUE, row.names = 1, sep = "\t"))
storage.mode(cnts) <- "double"
cat(sprintf(
  "[BASS.R] genes=%d cells=%d C=%d R=%d burnin=%d nsample=%d nPC=%d init=%s scaleFeature=%s\n",
  nrow(cnts), ncol(cnts), C, R, burnin, nsample, n_pc, init_method, scale_feature
))

# Single section → wrap in list
X <- list(cnts)
XY <- list(xy)

BASS <- createBASSObject(
  X, XY, C = C, R = R,
  init_method = init_method,
  beta_method = "SW",
  burnin = burnin, nsample = nsample
)
BASS <- BASS.preprocess(BASS, doLogNormalize = TRUE, geneSelect = "sparkx", nSE = 3000, doPCA = TRUE,
                        scaleFeature = scale_feature, doBatchCorrect = FALSE, nPC = n_pc)
BASS <- BASS.run(BASS)
BASS <- BASS.postprocess(BASS)

# Spatial domain labels (z); zlabels is L-list, take first section
z <- BASS@results$z[[1]]
df <- data.frame(cell = colnames(cnts), domain = as.integer(z))
write.table(df, out_tsv, sep = "\t", row.names = FALSE, quote = FALSE)
cat(sprintf("[BASS.R] wrote %d labels, %d unique domains\n",
            nrow(df), length(unique(z))))
