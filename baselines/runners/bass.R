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

cnts <- as.matrix(read.table(count_tsv, header = TRUE, row.names = 1,
                             sep = "\t", check.names = FALSE))
xy <- as.matrix(read.table(coord_tsv, header = TRUE, row.names = 1, sep = "\t"))
storage.mode(cnts) <- "double"
cat(sprintf("[BASS.R] genes=%d cells=%d C=%d R=%d\n", nrow(cnts), ncol(cnts), C, R))

# Single section → wrap in list
X <- list(cnts)
XY <- list(xy)

BASS <- createBASSObject(
  X, XY, C = C, R = R,
  init_method = "kmeans",
  beta_method = "SW",
  burnin = 2000, nsample = 5000
)
BASS <- BASS.preprocess(BASS, geneSelect = "sparkx", doBatchCorrect = FALSE, nPC = 20)
BASS <- BASS.run(BASS)
BASS <- BASS.postprocess(BASS)

# Spatial domain labels (z); zlabels is L-list, take first section
z <- BASS@results$z[[1]]
df <- data.frame(cell = colnames(cnts), domain = as.integer(z))
write.table(df, out_tsv, sep = "\t", row.names = FALSE, quote = FALSE)
cat(sprintf("[BASS.R] wrote %d labels, %d unique domains\n",
            nrow(df), length(unique(z))))
