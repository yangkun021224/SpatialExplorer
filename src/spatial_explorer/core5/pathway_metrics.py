"""Pathway enrichment recovery metrics."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd


PATHWAY_RECOVERY_SCHEMA_VERSION = "pathway_recovery_metrics.v1"


DEFAULT_EXPECTED_KEYWORDS: dict[str, tuple[str, ...]] = {
    "myelination": ("myelin", "oligodendro", "glial"),
    "synaptic_signaling": ("synap", "neurotrans", "neuron", "axon", "dendrit"),
    "oxidative_phosphorylation": ("oxidative phosphorylation", "respiratory chain", "electron transport"),
}


def _term_column(frame: pd.DataFrame) -> str:
    candidates = ["Term", "term", "pathway", "Pathway", "Name", "name"]
    for column in candidates:
        if column in frame.columns:
            return column
    object_columns = list(frame.select_dtypes(include=["object"]).columns)
    if object_columns:
        return object_columns[0]
    raise ValueError("pathway result CSV has no pathway/term text column")


def _normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def score_known_pathway_recovery(
    *,
    pathway_csv: Path,
    expected_keywords: dict[str, tuple[str, ...]] | None = None,
    top_k: int = 20,
) -> dict[str, Any]:
    """Score whether expected biological pathway themes appear in top-k terms."""
    expected_keywords = expected_keywords or DEFAULT_EXPECTED_KEYWORDS
    frame = pd.read_csv(pathway_csv)
    if frame.empty:
        raise ValueError("pathway result CSV is empty")
    term_col = _term_column(frame)
    top_terms = frame[term_col].astype(str).head(top_k).tolist()
    top_lower = [_normalize_text(term) for term in top_terms]

    hits: dict[str, dict[str, Any]] = {}
    for label, keywords in expected_keywords.items():
        matched = []
        for term, term_lower in zip(top_terms, top_lower):
            if any(_normalize_text(keyword) in term_lower for keyword in keywords):
                matched.append(term)
        hits[label] = {
            "recovered": bool(matched),
            "matched_terms": matched,
            "keywords": list(keywords),
        }
    recovered_count = sum(1 for hit in hits.values() if hit["recovered"])
    return {
        "schema_version": PATHWAY_RECOVERY_SCHEMA_VERSION,
        "evidence_level": "biological_recovery_validation",
        "benchmark_scope": "known_pathway_theme_recovery_not_direct_leaderboard",
        "not_full_paper_leaderboard": True,
        "canonical_target_table": "data/datasets/targets/pathway_enrichment/pathway_enrichment_target_to_beat.csv",
        "pathway_csv": pathway_csv.as_posix(),
        "top_k": int(top_k),
        "term_column": term_col,
        "expected_count": len(hits),
        "recovered_count": int(recovered_count),
        "recovery_fraction": float(recovered_count / len(hits)) if hits else 0.0,
        "hits": hits,
        "top_terms": top_terms,
    }


def write_known_pathway_recovery(
    *,
    pathway_csv: Path,
    out_json: Path,
    top_k: int = 20,
) -> Path:
    payload = score_known_pathway_recovery(pathway_csv=pathway_csv, top_k=top_k)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_json
