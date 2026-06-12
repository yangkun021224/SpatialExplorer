#!/usr/bin/env Rscript
# SpatialPCA baseline — reads MTX/TSV bundle (zellkonverter-free) + walktrap
# Args: <input_dir> <output_labels_tsv> <n_clusters> <seed>

# SpatialPCA 1.3.0 calls Seurat::SCTransform(... variable.features.n = NULL).
# In Seurat 5's v5 assay path that aborts inside VariableFeatures(), so force
# the older assay path before loading SpatialPCA/Seurat.
options(Seurat.object.assay.version = "v3")

suppressMessages({
  library(SpatialPCA)
  library(Matrix)
})

valid_spatialpca_expr <- function(object) {
  expr_dim <- dim(object@normalized_expr)
  !is.null(expr_dim) && length(expr_dim) == 2L && expr_dim[1] >= 2L && expr_dim[2] >= 2L
}

manual_spatialpca_object <- function(counts, coords, project, gene_number) {
  cat("[SpatialPCA] using manual log-normalized HVG fallback object\n")
  counts <- as(counts, "CsparseMatrix")
  lib_size <- Matrix::colSums(counts)
  lib_size[lib_size == 0] <- 1
  norm <- t(t(counts) / lib_size * 1e4)
  norm@x <- log1p(norm@x)

  norm_sq <- norm
  norm_sq@x <- norm_sq@x ^ 2
  means <- Matrix::rowMeans(norm)
  vars <- Matrix::rowMeans(norm_sq) - means ^ 2
  vars[is.na(vars)] <- 0
  variable_genes <- names(sort(vars, decreasing = TRUE))
  variable_genes <- variable_genes[vars[variable_genes] > 0]
  keep_n <- min(as.integer(gene_number), length(variable_genes))
  if (keep_n < 2L) {
    stop("SpatialPCA manual fallback needs at least 2 variable genes")
  }
  keep <- variable_genes[seq_len(keep_n)]
  expr <- as.matrix(norm[keep, , drop = FALSE])

  new(
    Class = "SpatialPCA",
    counts = as(counts, "dgCMatrix"),
    normalized_expr = expr,
    location = coords,
    project = project,
    params = list()
  )
}

create_bounded_spatialpca_object <- function(
  counts, coords, project, gene_number, min_locations, min_features
) {
  sppca_try <- tryCatch(
    CreateSpatialPCAObject(
      counts = counts,
      location = coords,
      project = project,
      gene.type = "spatial",
      sparkversion = "spark",
      numCores_spark = 1,
      gene.number = gene_number,
      customGenelist = NULL,
      min.loctions = min_locations,
      min.features = min_features
    ),
    error = function(e) {
      cat(sprintf("[SpatialPCA] CreateSpatialPCAObject failed: %s\n", conditionMessage(e)))
      NULL
    }
  )
  if (!is.null(sppca_try) && valid_spatialpca_expr(sppca_try)) {
    return(sppca_try)
  }
  if (!is.null(sppca_try)) {
    expr_dim <- paste(dim(sppca_try@normalized_expr), collapse = "x")
    cat(sprintf("[SpatialPCA] spatial-gene path produced insufficient normalized_expr dim=%s; falling back\n", expr_dim))
  }
  manual_spatialpca_object(counts, coords, project, gene_number)
}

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
gene_number <- min(3000L, nrow(counts))
min_locations <- min(20L, max(1L, floor(ncol(counts) / 4)))
min_features <- min(20L, max(1L, floor(nrow(counts) / 4)))
sppca <- create_bounded_spatialpca_object(
  counts = counts,
  coords = coords,
  project = "spatialPCA",
  gene_number = gene_number,
  min_locations = min_locations,
  min_features = min_features
)
sppca <- SpatialPCA_buildKernel(sppca, kerneltype = "gaussian",
                                bandwidthtype = "SJ", bandwidth.set.by.user = NULL)
spatial_pc_num <- min(20L, nrow(sppca@normalized_expr) - 1L,
                      ncol(sppca@normalized_expr) - 1L)
if (spatial_pc_num < 1L) {
  stop("SpatialPCA needs at least one spatial PC after bounded expression selection")
}
sppca <- SpatialPCA_EstimateLoading(sppca, fast = FALSE,
                                    SpatialPCnum = spatial_pc_num)
sppca <- SpatialPCA_SpatialPCs(sppca, fast = FALSE)

knearest <- min(70L, max(1L, ncol(sppca@SpatialPCs) - 1L))
clusterlabel <- walktrap_clustering(clusternum = n_clusters,
                                    latent_dat = sppca@SpatialPCs,
                                    knearest = knearest)
ids <- colnames(sppca@counts)
write.table(data.frame(obs = ids, label = as.integer(clusterlabel)),
            file = output_tsv, sep = "\t", row.names = FALSE, quote = FALSE)
cat(sprintf("[SpatialPCA] wrote %d labels to %s\n", length(clusterlabel), output_tsv))
