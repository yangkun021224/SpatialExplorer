#!/usr/bin/env Rscript
# BayesSpace baseline — reads MTX/TSV bundle (zellkonverter-free)
# Args: <input_dir> <output_labels_tsv> <n_clusters> <seed>
#
# input_dir contains:
#   counts.mtx   (cells × genes, raw counts; we transpose to genes × cells for SCE)
#   obs.tsv      (cell barcodes + metadata)
#   var.tsv      (gene IDs + metadata)
#   spatial.tsv  (obs, x, y)

suppressMessages({
  library(BayesSpace)
  library(SingleCellExperiment)
  library(Matrix)
})

args <- commandArgs(trailingOnly = TRUE)
input_dir   <- args[1]
output_tsv  <- args[2]
n_clusters  <- as.integer(args[3])
seed        <- as.integer(args[4])

set.seed(seed)
cat(sprintf("[BayesSpace] reading bundle from %s\n", input_dir))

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

sce <- SingleCellExperiment(
  assays = list(counts = counts),
  colData = obs,
  rowData = var
)
colData(sce)$row <- spatial[colnames(sce), "x"]
colData(sce)$col <- spatial[colnames(sce), "y"]
colData(sce)$imagerow <- colData(sce)$row
colData(sce)$imagecol <- colData(sce)$col

sce <- spatialPreprocess(sce, platform = "Visium",
                         n.PCs = 15, n.HVGs = 2000, log.normalize = TRUE)

cat(sprintf("[BayesSpace] running spatialCluster q=%d\n", n_clusters))
sce <- spatialCluster(sce, q = n_clusters, platform = "Visium",
                      d = 15, init.method = "mclust",
                      model = "t", gamma = 3, nrep = 50000,
                      burn.in = 1000, save.chain = FALSE)

labels <- colData(sce)$spatial.cluster
ids <- colnames(sce)
write.table(data.frame(obs = ids, label = labels),
            file = output_tsv, sep = "\t", row.names = FALSE, quote = FALSE)
cat(sprintf("[BayesSpace] wrote %d labels to %s\n", length(labels), output_tsv))
