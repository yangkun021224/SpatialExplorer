"""Domain-count estimation for layer 2 (D-009)."""

from .domain_count import (
    estimate_domain_count_from_h5ad,
    independent_expression_space,
    DomainCountEstimate,
    ESTIMATOR_SCHEMA,
    build_granularity_ladder,
    estimate_domain_count,
)

__all__ = [
    "DomainCountEstimate",
    "ESTIMATOR_SCHEMA",
    "build_granularity_ladder",
    "estimate_domain_count",
    "estimate_domain_count_from_h5ad",
    "independent_expression_space",
]
