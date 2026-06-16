"""Internet literature agent (Phase 9.4) — PubMed E-utilities.

A lightweight internet-connected knowledge agent the pipeline can call to pull
RELATED LITERATURE (titles + real PubMed URLs) for a finding — for context and
human verification. Uses NCBI E-utilities (reachable, free, no API key; PubMed
returned HTTP 200 from this network where many other endpoints are geo-blocked).
Stdlib-only, never raises.

Scientific honesty: returned papers are RELATED LITERATURE for the entities /
methods involved — they are NOT proof that this specific result is correct. The
report must label them as 'related literature (context), not validation'.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from typing import Any

_EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def search_pubmed(query: str, *, max_results: int = 3, timeout: int = 15) -> list[dict[str, Any]]:
    """Return up to max_results PubMed papers (title, year, source, url, pmid).

    Never raises — returns [] on any error (offline, geo-block, rate-limit).
    """
    try:
        q = urllib.parse.quote(query.strip())
        es_url = (
            f"{_EUTILS}/esearch.fcgi?db=pubmed&retmode=json"
            f"&retmax={int(max_results)}&term={q}"
        )
        with urllib.request.urlopen(es_url, timeout=timeout) as r:  # noqa: S310
            es = json.loads(r.read())
        ids = es.get("esearchresult", {}).get("idlist", [])
        if not ids:
            return []
        su_url = f"{_EUTILS}/esummary.fcgi?db=pubmed&retmode=json&id={','.join(ids)}"
        with urllib.request.urlopen(su_url, timeout=timeout) as r:  # noqa: S310
            su = json.loads(r.read())
        result = su.get("result", {})
        out: list[dict[str, Any]] = []
        for pmid in ids:
            rec = result.get(pmid, {})
            if not rec:
                continue
            out.append({
                "title": (rec.get("title") or "").strip()[:240],
                "year": (rec.get("pubdate") or "")[:4],
                "source": rec.get("source") or "",
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                "pmid": pmid,
            })
        return out
    except Exception:
        return []


# Per-function query templates — combine tissue context with the function's
# biological topic so the literature is on-topic.
_FUNCTION_TOPIC = {
    "spatial_domain_detection": "spatial domain identification",
    "spatial_variable_genes": "spatially variable genes",
    "cell_type_annotation": "cell type annotation spatial transcriptomics",
    "deconvolution": "spot deconvolution cell type composition",
    "cell_communication": "cell-cell communication ligand receptor",
    "pathway_enrichment": "pathway enrichment",
    "gene_regulatory_network": "gene regulatory network",
    "quality_control": "single cell quality control doublet",
}


def references_for_report(report: dict, *, per_function: int = 2,
                          max_functions: int = 6) -> dict[str, list[dict]]:
    """For each executed function, fetch related literature. Never raises.

    Query = tissue/dataset context + the function's biological topic. Returns
    ``{function: [paper, ...]}``. Best-effort; missing/blocked → empty list.
    """
    # Use only a RECOGNIZABLE tissue keyword (the raw dataset id like
    # 'zf10_embryo' and the platform id 'stereo_seq' are not PubMed-searchable
    # and yield zero hits). The function topic already carries the method.
    name = (report.get("dataset_name") or "").lower()
    tissue_kw = ""
    for kw in ("embryo", "brain", "cortex", "dlpfc", "hippocamp", "tumor", "tumour",
               "cancer", "heart", "kidney", "liver", "lung", "retina", "hypothalam",
               "intestine", "spleen", "pancrea", "zebrafish", "mouse", "human"):
        if kw in name:
            tissue_kw = kw
            break
    out: dict[str, list[dict]] = {}
    for f in (report.get("functions") or [])[:max_functions]:
        fn = f.get("function", "")
        topic = _FUNCTION_TOPIC.get(fn)
        if not topic:
            continue
        query = f"{topic} {tissue_kw}".strip() if tissue_kw else topic
        papers = search_pubmed(query, max_results=per_function)
        if papers:
            out[fn] = papers
        # NCBI E-utilities allows ~3 req/s without an API key; each function
        # issues 2 requests (esearch+esummary), so pace function queries to
        # avoid 429 rate-limit (which silently yields empty results).
        time.sleep(0.5)
    return out
