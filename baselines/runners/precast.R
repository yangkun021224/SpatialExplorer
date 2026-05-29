#!/usr/bin/env Rscript
# PRECAST baseline — single-section, reads MTX/TSV bundle (zellkonverter-free)
# Args: <input_dir> <output_labels_tsv> <n_clusters> <seed>

suppressMessages({
  library(PRECAST)
  library(Seurat)
  library(Matrix)
})

args <- commandArgs(trailingOnly = TRUE)
input_dir   <- args[1]
output_tsv  <- args[2]
n_clusters  <- as.integer(args[3])
seed        <- as.integer(args[4])

set.seed(seed)
cat(sprintf("[PRECAST] reading bundle from %s\n", input_dir))

counts <- readMM(file.path(input_dir, "counts.mtx"))  # cells x genes
counts <- t(counts)                                    # genes x cells
counts <- as(counts, "CsparseMatrix")

obs <- read.table(file.path(input_dir, "obs.tsv"), sep = "\t",
                  header = TRUE, row.names = 1, check.names = FALSE,
                  stringsAsFactors = FALSE, quote = "")
var <- read.table(file.path(input_dir, "var.tsv"), sep = "\t",
                  header = TRUE, row.names = 1, check.names = FALSE,
                  stringsAsFactors = FALSE, quote = "")
spatial <- read.table(file.path(input_dir, "spatial.tsv"), sep = "\t",
                      header = TRUE, row.names = 1, check.names = FALSE,
                      stringsAsFactors = FALSE)

rownames(counts) <- rownames(var)
colnames(counts) <- rownames(obs)

seu <- CreateSeuratObject(counts = counts)
seu$row <- spatial[colnames(seu), "x"]
seu$col <- spatial[colnames(seu), "y"]
seuList <- list(seu)

preobj <- CreatePRECASTObject(seuList = seuList, selectGenesMethod = "SPARK-X",
                              gene.number = 2000, premin.spots = 20,
                              premin.features = 20, postmin.spots = 1,
                              postmin.features = 10)
preobj <- AddAdjList(preobj, platform = "Visium")
preobj <- AddParSetting(preobj, Sigma_equal = FALSE, verbose = TRUE,
                       maxIter = 30, seed = seed)
preobj <- PRECAST(preobj, K = n_clusters)
preobj <- SelectModel(preobj)

# After SelectModel, cluster is a list-of-vectors (one per sample) at top level
# of resList. For single-section use, take the first.
cl <- preobj@resList$cluster
if (is.list(cl)) cl <- cl[[1]]
labels <- as.integer(cl)
# Use barcodes from PRECAST's filtered seuList (may filter low-count spots)
ids <- colnames(preobj@seulist[[1]])
if (length(ids) != length(labels)) {
  # Fallback to original obs names if length mismatch
  ids <- colnames(seu)[seq_along(labels)]
}
write.table(data.frame(obs = ids, label = labels),
            file = output_tsv, sep = "\t", row.names = FALSE, quote = FALSE)
cat(sprintf("[PRECAST] wrote %d labels to %s\n", length(labels), output_tsv))
