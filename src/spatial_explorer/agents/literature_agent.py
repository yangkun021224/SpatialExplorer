"""Internet literature agent (Phase 9.4 / Phase 10) — multi-source, configurable.

Pulls RELATED LITERATURE (titles + real URLs) for a finding — for context and
human verification, NOT proof that a specific result is correct. The report must
label them as 'related literature (context), not validation'.

Multi-source with graceful fallback so it keeps working when one provider is
blocked / rate-limited / TLS-broken from the current network (e.g. NCBI E-utils
TLS handshakes fail on some US egress paths even though the network is fine):

  1. EuropePMC (ebi.ac.uk)  — primary; mirrors PubMed/MEDLINE + preprints, no key
  2. Crossref               — DOI/metadata, no key (set a contact email to be polite)
  3. NCBI E-utilities       — PubMed fallback (uses api_key + email if configured)
  4. Semantic Scholar       — only if an API key is configured (else 429-limited)

Optional credentials / email are read from ``config/literature_sources.json``
(gitignored) or environment variables — see ``config/literature_sources.example.json``.
Stdlib-only, never raises.
"""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

_EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_EUROPEPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
_CROSSREF = "https://api.crossref.org/works"
_SEMANTIC = "https://api.semanticscholar.org/graph/v1/paper/search"

# Last-run diagnostics (per-source counts / errors), so a 0-result run is
# explainable instead of silently empty. Inspect literature_agent.LAST_DIAG.
LAST_DIAG: dict[str, Any] = {}


# ── configuration ────────────────────────────────────────────────────

def _load_config() -> dict:
    """Optional API keys / email from config file or env. Never raises."""
    cfg: dict[str, Any] = {
        "contact_email": "", "ncbi_api_key": "", "semantic_scholar_api_key": "",
        "unpaywall_email": "", "preferred_sources": ["europepmc", "crossref", "pubmed", "semanticscholar"],
    }
    # config file (gitignored) — search a few likely locations
    for base in (Path(__file__).resolve().parents[3], Path.cwd()):
        p = base / "config" / "literature_sources.json"
        try:
            if p.exists():
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    cfg.update({k: v for k, v in data.items() if v not in (None, "")})
                break
        except Exception:
            pass
    # env overrides (can live in .env.local, already loaded by run_agent)
    for key, env in (("contact_email", "LITERATURE_CONTACT_EMAIL"),
                     ("ncbi_api_key", "NCBI_API_KEY"),
                     ("semantic_scholar_api_key", "SEMANTIC_SCHOLAR_API_KEY"),
                     ("unpaywall_email", "UNPAYWALL_EMAIL")):
        v = os.getenv(env, "").strip()
        if v:
            cfg[key] = v
    return cfg


def _get_json(url: str, *, timeout: int = 15, headers: dict | None = None):
    """GET → parsed JSON, or None on any failure. Records the error in LAST_DIAG."""
    try:
        req = urllib.request.Request(url, headers=headers or {"User-Agent": "SpatialExplorer-LiteratureAgent/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
            return json.loads(r.read())
    except Exception as e:  # noqa: BLE001
        LAST_DIAG.setdefault("errors", []).append(f"{url.split('?')[0]}: {type(e).__name__}: {e}")
        return None


# ── per-source search (each returns a list of normalized paper dicts) ─

def _paper(title, year, source, url, doi="", pid=""):
    return {"title": (title or "").strip()[:240], "year": str(year or "")[:4],
            "source": source or "", "url": url or "", "doi": doi or "", "id": pid or ""}


def search_europepmc(query: str, *, max_results: int = 3, timeout: int = 15) -> list[dict[str, Any]]:
    q = urllib.parse.quote(query.strip())
    url = f"{_EUROPEPMC}?query={q}&format=json&resultType=core&pageSize={int(max_results)}"
    data = _get_json(url, timeout=timeout)
    if not data:
        return []
    out = []
    for r in (data.get("resultList", {}) or {}).get("result", [])[:max_results]:
        doi = r.get("doi") or ""
        pmid = r.get("pmid") or ""
        src = r.get("source") or "MED"
        pid = r.get("id") or ""
        if pmid:
            link = f"https://europepmc.org/article/MED/{pmid}"
        elif pid:
            link = f"https://europepmc.org/article/{src}/{pid}"
        elif doi:
            link = f"https://doi.org/{doi}"
        else:
            continue
        out.append(_paper(r.get("title"), r.get("pubYear"),
                          r.get("journalTitle") or r.get("source") or "EuropePMC", link, doi, pmid or pid))
    return out


def search_crossref(query: str, *, max_results: int = 3, timeout: int = 15, email: str = "") -> list[dict[str, Any]]:
    q = urllib.parse.quote(query.strip())
    mailto = f"&mailto={urllib.parse.quote(email)}" if email else ""
    url = f"{_CROSSREF}?query={q}&rows={int(max_results)}&select=title,issued,DOI,container-title{mailto}"
    data = _get_json(url, timeout=timeout)
    if not data:
        return []
    out = []
    for it in (data.get("message", {}) or {}).get("items", [])[:max_results]:
        doi = it.get("DOI") or ""
        title = (it.get("title") or [""])[0]
        year = ""
        try:
            year = it.get("issued", {}).get("date-parts", [[None]])[0][0] or ""
        except Exception:
            pass
        venue = (it.get("container-title") or [""])[0]
        if not doi:
            continue
        out.append(_paper(title, year, venue or "Crossref", f"https://doi.org/{doi}", doi, doi))
    return out


def search_semantic_scholar(query: str, *, max_results: int = 3, timeout: int = 15, api_key: str = "") -> list[dict[str, Any]]:
    if not api_key:
        return []  # without a key the API 429-rate-limits almost immediately
    q = urllib.parse.quote(query.strip())
    url = f"{_SEMANTIC}?query={q}&limit={int(max_results)}&fields=title,year,venue,externalIds,url"
    data = _get_json(url, timeout=timeout, headers={"x-api-key": api_key, "User-Agent": "SpatialExplorer/1.0"})
    if not data:
        return []
    out = []
    for r in (data.get("data") or [])[:max_results]:
        doi = (r.get("externalIds") or {}).get("DOI") or ""
        link = f"https://doi.org/{doi}" if doi else (r.get("url") or "")
        if not link:
            continue
        out.append(_paper(r.get("title"), r.get("year"), r.get("venue") or "Semantic Scholar", link, doi))
    return out


def search_pubmed(query: str, *, max_results: int = 3, timeout: int = 15,
                  api_key: str = "", email: str = "") -> list[dict[str, Any]]:
    """NCBI E-utilities PubMed search (kept for back-compat + as a fallback)."""
    try:
        q = urllib.parse.quote(query.strip())
        auth = (f"&api_key={api_key}" if api_key else "") + (f"&email={urllib.parse.quote(email)}" if email else "")
        es_url = f"{_EUTILS}/esearch.fcgi?db=pubmed&retmode=json&retmax={int(max_results)}&term={q}{auth}"
        es = _get_json(es_url, timeout=timeout)
        ids = (es or {}).get("esearchresult", {}).get("idlist", []) if es else []
        if not ids:
            return []
        su = _get_json(f"{_EUTILS}/esummary.fcgi?db=pubmed&retmode=json&id={','.join(ids)}{auth}", timeout=timeout)
        result = (su or {}).get("result", {})
        out = []
        for pmid in ids:
            rec = result.get(pmid, {})
            if rec:
                out.append(_paper(rec.get("title"), (rec.get("pubdate") or "")[:4],
                                  rec.get("source") or "PubMed", f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "", pmid))
        return out
    except Exception:
        return []


_SEARCHERS = {
    "europepmc": lambda q, n, cfg: search_europepmc(q, max_results=n),
    "crossref": lambda q, n, cfg: search_crossref(q, max_results=n, email=cfg.get("contact_email", "")),
    "pubmed": lambda q, n, cfg: search_pubmed(q, max_results=n, api_key=cfg.get("ncbi_api_key", ""), email=cfg.get("contact_email", "")),
    "semanticscholar": lambda q, n, cfg: search_semantic_scholar(q, max_results=n, api_key=cfg.get("semantic_scholar_api_key", "")),
}


def search_literature(query: str, *, max_results: int = 3, cfg: dict | None = None) -> list[dict[str, Any]]:
    """Try configured sources in order; return the first non-empty result set."""
    cfg = cfg or _load_config()
    for src in cfg.get("preferred_sources") or ["europepmc", "crossref", "pubmed"]:
        fn = _SEARCHERS.get(src)
        if not fn:
            continue
        papers = fn(query, max_results, cfg)
        LAST_DIAG.setdefault("source_hits", {})[src] = len(papers)
        if papers:
            for p in papers:
                p["retrieved_from"] = src
            return papers
    return []


# ── per-function query templates ─────────────────────────────────────

# Method-anchored so the literature stays on-topic; all carry "spatial
# transcriptomics" so a tissue keyword can't drag the query off into an
# unrelated clinical paper.
_FUNCTION_TOPIC = {
    "spatial_domain_detection": "spatial domain identification spatial transcriptomics",
    "spatial_variable_genes": "spatially variable genes spatial transcriptomics",
    "cell_type_annotation": "cell type annotation spatial transcriptomics",
    "deconvolution": "spot deconvolution cell type composition spatial transcriptomics",
    "cell_communication": "cell-cell communication ligand receptor spatial transcriptomics",
    "pathway_enrichment": "pathway enrichment spatial transcriptomics",
    "gene_regulatory_network": "gene regulatory network spatial transcriptomics",
    "quality_control": "spatial transcriptomics quality control doublet detection",
}


def references_for_report(report: dict, *, per_function: int = 2,
                          max_functions: int = 6) -> dict[str, list[dict]]:
    """For each executed function, fetch related literature. Never raises.

    Query = tissue/dataset context + the function's biological topic. Returns
    ``{function: [paper, ...]}``. Best-effort; missing/blocked → empty list.
    Per-source counts + errors are recorded in ``literature_agent.LAST_DIAG``.
    """
    global LAST_DIAG
    LAST_DIAG = {"errors": [], "source_hits": {}}
    cfg = _load_config()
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
        papers = search_literature(query, max_results=per_function, cfg=cfg)
        if papers:
            out[fn] = papers
        time.sleep(0.34)  # be polite to the providers
    return out
