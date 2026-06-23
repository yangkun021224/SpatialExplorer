"""Biology weak-supervision signal for blind spatial-domain selection (Plan A, verdict B).

A real analyst judges a clustering partly by whether its domains line up with KNOWN marker
genes. This module turns that into a ground-truth-free selection signal:

  literature marker panel  ->  per-spot argmax-layer pseudo-labels  ->  ARI agreement with a
  candidate clustering.

Higher agreement = more consistent with known tissue biology. The marker panel is a literature
prior (never the GT labels), so this stays blind/leakage-free.

Verdict (`docs/tier2/biology_validation.md`) = B (gated): the signal helps when the panel FITS the
data (K=7 full cortex) but hurts when it does not (K=5 sample-2, which lacks L1/L2 so a 6-layer
cortical panel over-covers). `biology_gate_ok` encodes that fit check (both inputs are observable,
so the gate is blind-decidable); when it fails, callers fall back to the existing PAS behaviour.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass
class MarkerPanel:
    """A literature marker prior for one tissue.

    expected_k = number of spatial domains the panel is designed to resolve (e.g. DLPFC full
    cortex L1-L6 + WM = 7). k_tolerance = how far the candidate K may differ before the panel is
    considered a poor fit (the K=5 sample-2 trap is |5-7|=2 > 1).
    """
    name: str
    markers: dict[str, list[str]]
    expected_k: int
    k_tolerance: int = 1


# High-confidence DLPFC cortical-layer / WM markers (Maynard 2021 & cortical literature).
# Same panel validated in scripts/tier2_objective_biology.py. expected_k=7 (L1-L6 + WM); the
# L2/3 markers are merged into one entry, so the panel has 6 keys but resolves ~7 domains.
DLPFC_CORTEX_PANEL = MarkerPanel(
    name="dlpfc_cortex",
    markers={
        "L1": ["AQP4", "RELN", "GFAP"],
        "L2_3": ["CUX2", "CALB1", "CCK", "HPCAL1"],
        "L4": ["RORB"],
        "L5": ["PCP4", "FEZF2", "BCL11B"],
        "L6": ["TLE4", "FOXP2", "NR4A2", "SEMA3E"],
        "WM": ["MOBP", "MBP", "PLP1"],
    },
    expected_k=7,
    k_tolerance=1,
)

# Tissue-context keywords that map to the built-in cortical panel. The LLM agent can also supply a
# panel directly (the "Agent proposes markers" hook) via resolve_panel(..., llm_panel=...).
_CORTEX_KEYWORDS = ("dlpfc", "prefrontal", "neocortex", "cerebral cortex", "brain cortex")


def resolve_panel(tissue_context: Any, llm_panel: MarkerPanel | None = None) -> MarkerPanel | None:
    """Pick a marker panel for the tissue, or None if no confident prior is available.

    llm_panel (an agent-proposed MarkerPanel) takes precedence — this is where the Agent injects
    its own biology knowledge. Otherwise fall back to a built-in panel keyed by tissue keyword.
    """
    if llm_panel is not None:
        return llm_panel
    t = str(tissue_context or "").lower()
    if any(k in t for k in _CORTEX_KEYWORDS):
        return DLPFC_CORTEX_PANEL
    return None


def marker_pseudo_labels(expr: Any, var_names: Any, markers: dict[str, list[str]]):
    """Per-spot argmax-layer pseudo-labels from z-scored marker expression (GT-free).

    Returns (labels: np.ndarray[str], n_markers_found: int). Layers with no present markers
    contribute -inf so they are never argmax-selected.
    """
    X = expr.toarray() if hasattr(expr, "toarray") else np.asarray(expr)
    X = np.asarray(X, dtype=float)
    name_to_idx = {str(g): i for i, g in enumerate(list(var_names))}
    layers = list(markers)
    n = X.shape[0]
    score = np.full((n, len(layers)), -np.inf)
    found = 0
    for li, lay in enumerate(layers):
        idx = [name_to_idx[g] for g in markers[lay] if g in name_to_idx]
        if not idx:
            continue
        found += len(idx)
        sub = X[:, idx]
        z = (sub - sub.mean(0)) / (sub.std(0) + 1e-9)
        score[:, li] = z.mean(1)
    labels = np.asarray(layers)[np.argmax(score, axis=1)]
    return labels, found


def compute_marker_agreement(
    labels: Any, expr: Any, var_names: Any, markers: dict[str, list[str]]
) -> dict[str, Any]:
    """ARI agreement between a candidate clustering and the marker pseudo-labels.

    Returns {'marker_agreement': float|None, 'n_markers_found': int, 'n_layers': int}.
    marker_agreement is None when no panel genes are present (cannot form a prior).
    """
    pseudo, found = marker_pseudo_labels(expr, var_names, markers)
    if found == 0:
        return {"marker_agreement": None, "n_markers_found": 0, "n_layers": len(markers)}
    from sklearn.metrics import adjusted_rand_score

    lab = np.asarray([str(x) for x in np.asarray(labels).ravel()])
    ari = float(adjusted_rand_score(lab, pseudo))
    return {"marker_agreement": round(ari, 6), "n_markers_found": int(found), "n_layers": len(markers)}


def biology_gate_ok(
    panel: MarkerPanel | None, candidate_k: Any, n_markers_found: int, min_markers: int = 3
) -> bool:
    """Blind gate: is the marker panel a good enough fit to trust its agreement signal?

    Requires (a) a panel, (b) at least `min_markers` panel genes present in the data, and
    (c) the candidate K within k_tolerance of the panel's expected_k. All inputs are observable
    (no GT), so this decision is blind-decidable. The K check is what keeps the K=5 sample-2
    cortical-panel over-coverage (the verdict trap) gated OFF.
    """
    if panel is None or candidate_k is None:
        return False
    if int(n_markers_found) < int(min_markers):
        return False
    return abs(int(candidate_k) - int(panel.expected_k)) <= int(panel.k_tolerance)


def marker_agreement_for_columns(
    label_by_col: dict[str, Any], expr: Any, var_names: Any,
    panel: MarkerPanel | None, candidate_k: Any = None,
) -> dict[str, float] | None:
    """Per-column biology marker-agreement, GATED — the glue the orchestrator calls.

    Returns {col: agreement} ONLY when the marker prior should be trusted for this tissue and K
    (panel present, panel genes present in the data, candidate K consistent with the panel). In
    every other case returns None, so the caller keeps the existing PAS behaviour (verdict B).
    Blind/pure: `expr` is the (log-normalised) expression matrix; no ground truth is read.
    """
    if panel is None or not label_by_col:
        return None
    out: dict[str, float] = {}
    found = 0
    for col, labs in label_by_col.items():
        res = compute_marker_agreement(labs, expr, var_names, panel.markers)
        if res["marker_agreement"] is None:
            return None  # panel genes absent -> cannot trust the prior -> fall back to PAS
        out[col] = res["marker_agreement"]
        found = res["n_markers_found"]
    if not biology_gate_ok(panel, candidate_k, found):
        return None
    return out


def pas_biology_select(
    cols, col_pas, col_marker_agreement, tie_margin: float = 0.012,
    col_n_domains=None, min_domains: int = 2,
):
    """Choose a domain column: PAS picks the most spatially-coherent; biology marker-agreement
    only BREAKS TIES among PAS-indistinguishable candidates (within `tie_margin` of the best PAS),
    and NEVER overrides a clear PAS winner.

    Returns (chosen_col, basis) with basis in {'blind_pas', 'blind_biology'}, or (None, None) if no
    PAS is available. `tie_margin`=0.012 is set from the offline seed-PAS spread (≤0.0117 = noise)
    vs real tool gaps (≈0.018): biology refines genuine seed-level ties but defers to PAS when a
    tool is clearly more coherent (the live DLPFC-151673 graphst>stagate case).
    """
    scored = {
        c: float(col_pas[c]) for c in cols
        if col_pas and c in col_pas and isinstance(col_pas[c], (int, float))
    }
    if not scored:
        return None, None
    # OPT-17: a degenerate partition (n_domains <= 1) yields PAS=0 — the mathematical
    # minimum (no spatially-discordant neighbours) — which min() would always pick and
    # then headline as "high confidence". Drop trivial partitions from selection when at
    # least one non-degenerate candidate remains. Floor=2; lowest legitimate K in the
    # benchmark suite is 4, so this never excludes a real low-K result.
    if col_n_domains:
        non_degenerate = {
            c: p for c, p in scored.items()
            if isinstance(col_n_domains.get(c), (int, float)) and col_n_domains.get(c) >= min_domains
        }
        if non_degenerate:
            scored = non_degenerate
    best_pas = min(scored.values())
    pas_best = min(scored, key=scored.get)
    tie = [c for c, p in scored.items() if p <= best_pas + tie_margin]
    if len(tie) > 1 and col_marker_agreement:
        ma = {
            c: float(col_marker_agreement[c]) for c in tie
            if c in col_marker_agreement and isinstance(col_marker_agreement[c], (int, float))
        }
        if ma:
            return max(ma, key=ma.get), "blind_biology"
    return pas_best, "blind_pas"
