"""SpatialFindingVerifier: validate spatial discoveries via GeneAgent APIs.

Directly calls GeneAgent/apis/ functions (g:Profiler, Enrichr, PubMed)
without using the AgentPhD class (which requires Azure OpenAI).

All three APIs are public and require no authentication.
"""
from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any

# Ensure vendored geneagent_apis is importable
_project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_vendored_root = os.path.join(_project_root, "vendored")
if os.path.isdir(_vendored_root) and _vendored_root not in sys.path:
    sys.path.insert(0, _vendored_root)


@dataclass
class VerificationReport:
    """Verification report for a set of spatially variable genes."""

    genes: list[str]
    enrichment: list[dict[str, Any]] | None = None
    pathways: list[dict[str, Any]] | None = None
    pubmed_summary: str | None = None
    errors: list[str] = field(default_factory=list)

    def summary(self) -> str:
        """Human-readable verification summary for prompt injection."""
        lines = [
            f"Verification Report for {len(self.genes)} genes: "
            f"{', '.join(self.genes[:10])}"
            + (f" ... and {len(self.genes) - 10} more" if len(self.genes) > 10 else "")
        ]

        if self.enrichment:
            top_names = [t.get("name", "?") for t in self.enrichment[:5]]
            lines.append(f"  GO/KEGG enrichment (top 5): {top_names}")
        else:
            lines.append("  GO/KEGG enrichment: unavailable")

        if self.pathways:
            top_terms = [t.get("term", "?") for t in self.pathways[:5]]
            lines.append(f"  Enrichr pathways (top 5): {top_terms}")
        else:
            lines.append("  Enrichr pathways: unavailable")

        if self.pubmed_summary:
            # Show first 300 chars of PubMed summary
            snippet = self.pubmed_summary[:300]
            if len(self.pubmed_summary) > 300:
                snippet += "..."
            lines.append(f"  PubMed: {snippet}")
        else:
            lines.append("  PubMed: unavailable")

        if self.errors:
            lines.append(f"  Failed APIs: {self.errors}")

        return "\n".join(lines)


class SpatialFindingVerifier:
    """Validate spatial transcriptomics findings using public bioinformatics APIs.

    Uses GeneAgent's API wrappers for:
    - g:Profiler (GO/KEGG enrichment)
    - Enrichr (pathway analysis)
    - PubMed (literature search)
    """

    def __init__(self, max_retries: int = 2, retry_delay: float = 2.0):
        self.max_retries = max_retries
        self.retry_delay = retry_delay

    def verify(self, genes: list[str]) -> VerificationReport:
        """Verify functional annotations for a set of genes.

        Args:
            genes: Gene symbols (e.g. ["MOBP", "PCP4", "RORB"]).

        Returns:
            VerificationReport with enrichment, pathways, and PubMed results.
        """
        report = VerificationReport(genes=genes)
        gene_str = ",".join(genes)  # GeneAgent APIs expect comma-separated, no spaces

        # 1. g:Profiler enrichment
        raw = self._safe_call(self._run_enrichment, gene_str, api_name="g:Profiler")
        if raw is not None:
            report.enrichment = self._parse_json_str(raw)
        else:
            report.errors.append("g:Profiler")

        # 2. Enrichr pathways
        raw = self._safe_call(self._run_pathway, gene_str, api_name="Enrichr")
        if raw is not None:
            report.pathways = self._parse_json_str(raw)
        else:
            report.errors.append("Enrichr")

        # 3. PubMed literature
        raw = self._safe_call(
            self._run_pubmed, genes, api_name="PubMed"
        )
        if raw is not None:
            report.pubmed_summary = raw
        else:
            report.errors.append("PubMed")

        return report

    def _safe_call(self, func, arg, api_name: str = ""):
        """Call with retry and error handling."""
        for attempt in range(self.max_retries):
            try:
                result = func(arg)
                if result and not str(result).startswith("Error"):
                    return result
                print(f"[Verifier] {api_name} returned error-like response: {str(result)[:100]}")
            except Exception as e:
                print(f"[Verifier] {api_name} attempt {attempt + 1} failed: {e}")
            if attempt < self.max_retries - 1:
                time.sleep(self.retry_delay)
        return None

    def _run_enrichment(self, gene_str: str) -> str:
        from apis.get_enrichment_for_gene_set import get_enrichment_for_gene_set
        return get_enrichment_for_gene_set(gene_set=gene_str)

    def _run_pathway(self, gene_str: str) -> str:
        from apis.get_pathway_for_gene_set import get_pathway_for_gene_set
        return get_pathway_for_gene_set(gene_set=gene_str)

    def _run_pubmed(self, genes: list[str]) -> str:
        from apis.get_pubmed_articles import get_pubmed_articles
        query = " ".join(genes[:5]) + " spatial transcriptomics"
        return get_pubmed_articles(term=query)

    @staticmethod
    def _parse_json_str(raw: str) -> list[dict[str, Any]] | None:
        """Parse GeneAgent API return value (JSON-serialized string)."""
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return parsed
            return [parsed] if isinstance(parsed, dict) else None
        except (json.JSONDecodeError, TypeError):
            return None
