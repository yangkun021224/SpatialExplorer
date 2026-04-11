"""GeneAgent public API wrappers (vendored from GeneAgent/apis/)."""

from geneagent_apis.get_enrichment_for_gene_set import get_enrichment_for_gene_set
from geneagent_apis.get_pathway_for_gene_set import get_pathway_for_gene_set
from geneagent_apis.get_pubmed_articles import get_pubmed_articles

__all__ = [
    "get_enrichment_for_gene_set",
    "get_pathway_for_gene_set",
    "get_pubmed_articles",
]
