#!/usr/bin/env Rscript
# mclust subprocess for STAGATE/GraphST embeddings
# Args: <embedding_tsv> <output_labels_tsv> <n_clusters> <seed> [model]
#
# embedding_tsv: header row "obs\tdim1\tdim2..." with obs barcodes as first col,
#                latent dims as remaining cols.
# output_labels_tsv: written as "obs\tlabel" (label in 1..n_clusters).
# model: mclust model name (default "EEE", matches STAGATE paper).

suppressMessages({
  library(mclust)
})

args <- commandArgs(trailingOnly = TRUE)
emb_tsv     <- args[1]
out_tsv     <- args[2]
n_clusters  <- as.integer(args[3])
seed        <- as.integer(args[4])
model_name  <- if (length(args) >= 5) args[5] else "EEE"

set.seed(seed)
cat(sprintf("[mclust] reading embedding from %s\n", emb_tsv))

emb <- read.table(emb_tsv, sep = "\t", header = TRUE,
                  row.names = 1, check.names = FALSE,
                  stringsAsFactors = FALSE)
emb <- as.matrix(emb)
cat(sprintf("[mclust] n_obs=%d, n_dim=%d, n_clusters=%d, model=%s, seed=%d\n",
            nrow(emb), ncol(emb), n_clusters, model_name, seed))

fit <- Mclust(emb, G = n_clusters, modelNames = model_name, verbose = FALSE)
labels <- fit$classification

write.table(data.frame(obs = rownames(emb), label = labels),
            file = out_tsv, sep = "\t", row.names = FALSE, quote = FALSE)
cat(sprintf("[mclust] wrote %d labels to %s\n", length(labels), out_tsv))
