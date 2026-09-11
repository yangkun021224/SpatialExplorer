"""Self-controlled falsification tests (D-006), one module per function."""

from .spatial_variable_genes import (
    SVGFalsification,
    consensus_ranking,
    evaluate_spatial_variable_genes,
    supported_prefix,
    morans_i,
    ranking_agreement_excess,
    spatial_signal_excess,
    spatial_weights,
)
from .pathway_enrichment import (
    enrichment_excess,
    evaluate_pathway_enrichment,
    term_agreement_excess,
)
from .spatial_domains import (
    DomainFalsification,
    coherence_excess,
    domain_support,
    evaluate_spatial_domains,
    separability_excess,
)

__all__ = [
    "DomainFalsification",
    "SVGFalsification",
    "consensus_ranking",
    "enrichment_excess",
    "evaluate_pathway_enrichment",
    "term_agreement_excess",
    "evaluate_spatial_variable_genes",
    "supported_prefix",
    "morans_i",
    "ranking_agreement_excess",
    "spatial_signal_excess",
    "spatial_weights",
    "coherence_excess",
    "domain_support",
    "evaluate_spatial_domains",
    "separability_excess",
]
