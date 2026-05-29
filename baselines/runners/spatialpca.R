#!/usr/bin/env Rscript
# SpatialPCA baseline — reads MTX/TSV bundle (zellkonverter-free) + walktrap
# Args: <input_dir> <output_labels_tsv> <n_clusters> <seed>

suppressMessages({
  library(SpatialPCA)
  library(Matrix)
})

args <- commandArgs(trailingOnly = TRUE)
input_dir   <- args[1]
output_tsv  <- args[2]
n_clusters  <- as.integer(args[3])
seed        <- as.integer(args[4])

set.seed(seed)
cat(sprintf("[SpatialPCA] reading bundle from %s\n", input_dir))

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
coords <- as.matrix(spatial[colnames(counts), c("x", "y")])
rownames(coords) <- colnames(counts)

cat(sprintf("[SpatialPCA] creating object n=%d\n", ncol(counts)))
sppca <- CreateSpatialPCAObject(counts = counts, location = coords,
                                project = "spatialPCA",
                                gene.type = "spatial", sparkversion = "spark",
                                numCores_spark = 1, gene.number = 3000,
                                customGenelist = NULL, min.loctions = 20,
                                min.features = 20)
sppca <- SpatialPCA_buildKernel(sppca, kerneltype = "gaussian",
                                bandwidthtype = "SJ", bandwidth.set.by.user = NULL)
sppca <- SpatialPCA_EstimateLoading(sppca, fast = FALSE,
                                    SpatialPCnum = 20)
sppca <- SpatialPCA_SpatialPCs(sppca, fast = FALSE)

clusterlabel <- walktrap_clustering(clusternum = n_clusters,
                                    latent_dat = sppca@SpatialPCs,
                                    knearest = 70)
ids <- colnames(sppca@counts)
write.table(data.frame(obs = ids, label = as.integer(clusterlabel)),
            file = output_tsv, sep = "\t", row.names = FALSE, quote = FALSE)
cat(sprintf("[SpatialPCA] wrote %d labels to %s\n", length(clusterlabel), output_tsv))
