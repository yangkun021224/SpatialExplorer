"""Pre-registered scoring function for bless candidate selection.

The score below is the **single source of truth** the bless workflow
uses to pick the best of K candidate runs. Weights are pinned by
``CONFIG.reproducibility.score_weight_*`` and are pre-registered on
2026-06-30 (OSF). Any post-registration weight change MUST be
disclosed in the paper's Methods section.

Formula
-------
::

    score = w_ari * ARI_norm
          + w_nmi * NMI_norm
          + w_real_tool * real_tool_ratio
          + w_fix       * (1 - clip(fix_count / FIX_CAP, 0, 1))
          + w_step      * step_completion

Defaults (sum = 1.0)::

    w_ari = 0.50    w_nmi = 0.20    w_real_tool = 0.15
    w_fix = 0.10    w_step = 0.05

Contract
--------
``score_run(path)`` never raises. On any unexpected input it returns
``{"score": 0.0, "breakdown": {..., "error": "<reason>"}}``.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterable

from spatial_explorer.agents.column_naming import AGENT_COLUMN_TOKENS

# Real spatial-domain tools whose canonical-column presence we credit
# in ``real_tool_ratio``. Matches the Stage-2 hard gate.
_REAL_DOMAIN_TOOLS: frozenset[str] = frozenset({
    "adept", "banksy", "bass", "bayesspace", "cellcharter", "deepst",
    "graphst", "novae", "precast", "sedr", "spacel", "spagcn", "spatialmgcn",
    "spatialpca", "stagate",
})

_CANONICAL_ALIASES: dict[str, tuple[str, ...]] = {
    "banksy": ("banksy_domains", "banksy_labels"),
    "spatialmgcn": ("spatialmgcn_domains", "spatial_mgcn_domains"),
    "spatialpca": ("spatialpca_domains", "spatial_pca_domains"),
}


def _canonical_names(tool: str) -> tuple[str, ...]:
    return _CANONICAL_ALIASES.get(tool, (f"{tool}_domains",))

# Saturating cap on injected fix-steps. 9 ≈ MAX_FIX_STEPS_PER_RUN (2) *
# planned headroom for future runs with more aggressive replanning.
# Even one fix-step costs ~5% of the fix-penalty term; 9 fixes drives
# the term to 0. Keep this in sync with the pre-registration document.
FIX_CAP: int = 9


def _clip01(x: float) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(v):
        return 0.0
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def _load_result(path: str | Path) -> dict[str, Any] | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _best_accuracy(accuracy: dict[str, Any]) -> tuple[float, float]:
    """Return (best_ari, best_nmi) for canonical real-tool columns only.

    The top-level ``accuracy.ari``/``accuracy.nmi`` already reflects
    the orchestrator's preferred column, but to make scoring honest
    we prefer ARI/NMI on a column whose name maps to a known
    real-tool canonical (``<tool>_domains``). Falls back to the
    top-level values when no canonical column is reported.
    """
    if not isinstance(accuracy, dict):
        return 0.0, 0.0

    results = accuracy.get("results") or []
    best_ari = 0.0
    best_nmi = 0.0
    for r in results:
        if not isinstance(r, dict):
            continue
        col = str(r.get("column") or "").lower()
        if not col:
            continue
        # Require the column to be a canonical real-tool name.
        is_real_canonical = False
        for tool in _REAL_DOMAIN_TOOLS:
            if col in _canonical_names(tool):
                is_real_canonical = True
                break
        if not is_real_canonical:
            continue
        try:
            ari = float(r.get("ari") or 0.0)
            nmi = float(r.get("nmi") or 0.0)
        except (TypeError, ValueError):
            continue
        if ari > best_ari:
            best_ari = ari
        if nmi > best_nmi:
            best_nmi = nmi

    if best_ari > 0.0 or best_nmi > 0.0:
        return best_ari, best_nmi

    # Fall back to top-level accuracy if no real-canonical row found.
    try:
        ari = float(accuracy.get("ari") or 0.0)
        nmi = float(accuracy.get("nmi") or 0.0)
    except (TypeError, ValueError):
        ari, nmi = 0.0, 0.0
    return ari, nmi


def _produced_canonical_columns(accuracy: dict[str, Any]) -> set[str]:
    """Set of canonical ``<tool>_domains`` column names present in accuracy.results."""
    out: set[str] = set()
    if not isinstance(accuracy, dict):
        return out
    for r in accuracy.get("results") or []:
        if not isinstance(r, dict):
            continue
        col = str(r.get("column") or "").lower()
        for tool in _REAL_DOMAIN_TOOLS:
            if col in _canonical_names(tool):
                out.add(col)
                break
    return out


def _real_tool_ratio(report: dict[str, Any], accuracy: dict[str, Any]) -> tuple[float, dict[str, Any]]:
    """Compute the real-tool fidelity ratio.

    Definition
    ----------
    Across all ``step_results`` with
    ``skill_category == "spatial_domain_detection"``, count distinct
    real tools that were SELECTED. Then count how many of those tools'
    canonical ``<tool>_domains`` columns appear in ``accuracy.results``.

    ``real_tool_ratio = produced / selected``

    Returns ``(ratio, debug)`` where ``debug`` records the selected
    and produced sets for inclusion in the breakdown. When no real
    tool was selected anywhere in the plan, returns ``(1.0, {...})``
    — the run is not penalized for skipping a domain step it never
    promised to run.
    """
    selected: set[str] = set()
    if isinstance(report, dict):
        for sr in report.get("step_results") or []:
            if not isinstance(sr, dict):
                continue
            if sr.get("skill_category") != "spatial_domain_detection":
                continue
            for raw in sr.get("selected_tools") or []:
                tl = str(raw).lower().strip()
                if tl in _REAL_DOMAIN_TOOLS:
                    selected.add(tl)

    if not selected:
        return 1.0, {
            "selected_real_tools": [],
            "produced_canonical_columns": [],
            "note": "no real spatial-domain tool selected",
        }

    produced_cols = _produced_canonical_columns(accuracy)
    produced_tools = {
        tool
        for tool in _REAL_DOMAIN_TOOLS
        if any(col in _canonical_names(tool) for col in produced_cols)
    }
    delivered = selected & produced_tools
    ratio = len(delivered) / len(selected)
    return ratio, {
        "selected_real_tools": sorted(selected),
        "delivered_real_tools": sorted(delivered),
        "produced_canonical_columns": sorted(produced_cols),
    }


def _fix_count(report: dict[str, Any]) -> int:
    if not isinstance(report, dict):
        return 0
    events = report.get("replan_events")
    if not isinstance(events, list):
        return 0
    return len(events)


def _step_completion(report: dict[str, Any]) -> float:
    if not isinstance(report, dict):
        return 1.0
    try:
        total = int(report.get("total_steps") or 0)
        done = int(report.get("completed_steps") or 0)
    except (TypeError, ValueError):
        return 1.0
    if total <= 0:
        return 1.0
    return _clip01(done / total)


def _load_weights() -> dict[str, float]:
    """Read scoring weights from CONFIG, falling back to plan-pinned defaults.

    Defensive: any failure to read CONFIG returns the pre-registered
    defaults so test fixtures (which don't set up CONFIG) still
    behave deterministically.
    """
    defaults = {
        "w_ari": 0.50,
        "w_nmi": 0.20,
        "w_real_tool": 0.15,
        "w_fix": 0.10,
        "w_step": 0.05,
    }
    try:
        from spatial_explorer.config import CONFIG
        rc = CONFIG.reproducibility
        return {
            "w_ari": float(rc.score_weight_ari),
            "w_nmi": float(rc.score_weight_nmi),
            "w_real_tool": float(rc.score_weight_real_tool),
            "w_fix": float(rc.score_weight_fix_count),
            "w_step": float(rc.score_weight_step_completion),
        }
    except Exception:
        return defaults


def score_run(
    result_path: str | Path,
    *,
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compute the bless score for a single run.

    Args:
        result_path: Path to ``result.json`` (the file run_agent writes
            at the end of every run).
        weights: Optional weight override. When ``None``, weights are
            read from ``CONFIG.reproducibility``.

    Returns:
        ``{"score": float in [0, 1], "breakdown": {...}}``. On any
        unrecoverable parse failure, ``score`` is ``0.0`` and
        ``breakdown`` contains an ``"error"`` key.
    """
    if weights is None:
        weights = _load_weights()
    breakdown: dict[str, Any] = {
        "result_path": str(result_path),
        "weights": dict(weights),
    }

    data = _load_result(result_path)
    if data is None:
        breakdown["error"] = "could not parse result.json"
        return {"score": 0.0, "breakdown": breakdown}

    accuracy = data.get("accuracy") if isinstance(data, dict) else None
    report = data.get("report") if isinstance(data, dict) else None
    if not isinstance(accuracy, dict):
        accuracy = {}
    if not isinstance(report, dict):
        report = {}

    ari_raw, nmi_raw = _best_accuracy(accuracy)
    ari_norm = _clip01(ari_raw)
    nmi_norm = _clip01(nmi_raw)
    real_ratio, rt_debug = _real_tool_ratio(report, accuracy)
    real_ratio = _clip01(real_ratio)
    fixes = _fix_count(report)
    fix_term = _clip01(1.0 - (fixes / FIX_CAP))
    step_done = _step_completion(report)

    score = (
        weights["w_ari"] * ari_norm
        + weights["w_nmi"] * nmi_norm
        + weights["w_real_tool"] * real_ratio
        + weights["w_fix"] * fix_term
        + weights["w_step"] * step_done
    )
    score = _clip01(score)

    breakdown.update({
        "ari_raw": ari_raw,
        "nmi_raw": nmi_raw,
        "ari_norm": ari_norm,
        "nmi_norm": nmi_norm,
        "real_tool_ratio": real_ratio,
        "real_tool_debug": rt_debug,
        "fix_count": fixes,
        "fix_term": fix_term,
        "fix_cap": FIX_CAP,
        "step_completion": step_done,
        "components": {
            "ari": weights["w_ari"] * ari_norm,
            "nmi": weights["w_nmi"] * nmi_norm,
            "real_tool": weights["w_real_tool"] * real_ratio,
            "fix": weights["w_fix"] * fix_term,
            "step": weights["w_step"] * step_done,
        },
    })
    return {"score": round(score, 6), "breakdown": breakdown}


def rank_candidates(
    result_paths: Iterable[str | Path],
    *,
    weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Score multiple candidate runs and rank them best-first.

    Returns a list of ``{"score": float, "breakdown": {...},
    "result_path": str}`` dicts sorted by descending score. Stable
    sort: ties preserve the input order (which is typically
    candidate index order, so candidate_1 wins ties).
    """
    if weights is None:
        weights = _load_weights()
    scored: list[dict[str, Any]] = []
    for p in result_paths:
        out = score_run(p, weights=weights)
        out["result_path"] = str(p)
        scored.append(out)
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored
