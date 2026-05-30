"""Silent tool-failure detection + retry-hint formatting.

Problem this module solves
--------------------------
When the LLM wraps a tool call in ``try / except`` inside the generated
notebook code, any exception raised by the tool (wrong API, missing
prerequisite, etc.) is swallowed. The notebook finishes cleanly, a
leiden-based fallback column is produced, and the orchestrator's
built-in ``[Direct] Fix attempt N/3`` mechanism never fires because no
uncaught exception bubbled up.

This module detects that silent-failure pattern **after** a step
completes and returns structured info the orchestrator uses to trigger
a sonnet-assisted retry of the specific failing tool call.

Stage-2 (reproducibility) addition
----------------------------------
``validate_spatial_domain_step`` is a **hard** post-execution gate for
``spatial_domain_detection`` steps. It asks the positive question
"did the real tool's canonical ``<tool>_domains`` column actually
appear in ``adata.obs``?". The existing ``detect_silent_failures``
asks the negative question "is a ``*_leiden_fallback`` column
present?". They complement each other: the negative check is
generic and per-tool; the positive check is specific to spatial
domain detection and is intended to escalate to a fix-step (via
``orchestrator.inject_fix_step``) when the real tool produced no
canonical output at all — regardless of whether the soft retry
loop decided to accept a fallback.

Contract
--------
Never raises. All callable returns are safely-defaulted dicts / lists
/ ``ValidationResult`` instances.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agents.column_naming import AGENT_COLUMN_TOKENS

_FALLBACK_SUFFIX = "_leiden_fallback"
_FALLBACK_PATTERNS = (
    "{tool}_leiden_fallback",
    "spatial_leiden_{tool}_fallback",
    "_{tool}_fb_tmp",
)

# Real spatial-domain tools whose presence triggers the hard gate.
# Subset of AGENT_COLUMN_TOKENS — only tools that have a "real"
# (i.e. non-leiden, non-KMeans) implementation we care to enforce.
_REAL_DOMAIN_TOOLS: frozenset[str] = frozenset({
    "adept", "banksy", "bass", "bayesspace", "cellcharter", "deepst",
    "graphst", "novae", "precast", "sedr", "spacel", "spagcn", "spatialmgcn",
    "spatialpca", "stagate",
})

# Tool ids whose "real" column name doesn't follow ``<tool>_domains``
# convention (e.g. scout's canonical column in legacy code).
_CANONICAL_ALIASES: dict[str, tuple[str, ...]] = {
    "banksy": ("banksy_domains", "banksy_labels"),
    "stagate": ("stagate_domains", "stagate_clusters"),
    "graphst": ("graphst_domains",),
    "novae": ("novae_domains",),
    "spagcn": ("spagcn_domains",),
    "bayesspace": ("bayesspace_domains",),
    "adept": ("adept_domains",),
    "bass": ("bass_domains",),
    "cellcharter": ("cellcharter_domains",),
    "deepst": ("deepst_domains",),
    "precast": ("precast_domains",),
    "sedr": ("sedr_domains",),
    "spacel": ("spacel_domains",),
    "spatialmgcn": ("spatialmgcn_domains", "spatial_mgcn_domains"),
    "spatialpca": ("spatialpca_domains", "spatial_pca_domains"),
}


def _canonical_names(tool_id: str) -> tuple[str, ...]:
    """Return likely canonical column names for a tool."""
    tl = tool_id.lower()
    aliases = _CANONICAL_ALIASES.get(tl)
    if aliases:
        return aliases
    return (f"{tl}_domains",)


def _fallback_names(tool_id: str) -> tuple[str, ...]:
    """Return all honest fallback column names accepted for a tool."""
    tl = tool_id.lower()
    return tuple(pat.format(tool=tl) for pat in _FALLBACK_PATTERNS)


def _is_fallback_column(column: str, tool_id: str | None = None) -> bool:
    """True for old and current honest fallback column naming patterns."""
    low = (column or "").lower()
    if tool_id:
        return low in _fallback_names(tool_id)
    if low.endswith(_FALLBACK_SUFFIX):
        return True
    if low.startswith("spatial_leiden_") and low.endswith("_fallback"):
        return True
    return low.startswith("_") and low.endswith("_fb_tmp")


def detect_silent_failures(
    h5ad_path: str | Path,
    selected_tools: list[str],
    stdout_findings: str = "",
    *,
    detect_shadow_copies: bool = True,
    suppress_partial_success: bool = False,
) -> list[dict[str, Any]]:
    """Scan an h5ad for silent tool-fallback patterns.

    Args:
        h5ad_path: path to the adata the step wrote to.
        selected_tools: tools the step claimed to use.
        stdout_findings: step's captured stdout/stderr; used to extract
            per-tool error messages for the retry prompt.
        detect_shadow_copies: when True, also flag the pattern where a
            canonical ``<tool>_domains`` column is byte-identical to a
            ``*_leiden_fallback`` column (LLM copied fallback into the
            canonical name).
        suppress_partial_success: when True, explicit fallback columns
            do not trigger retry if at least one selected real tool
            produced a non-shadow canonical output. Shadow-copy failures
            are still reported.

    Returns:
        A list of dicts, one per detected silent failure::

            {
                "tool_id":         "novae",
                "fallback_column": "novae_leiden_fallback",
                "shadowed_column": "novae_domains",     # only for shadow copies
                "error_hint":      "Column `adata.obs['novae_sid']`...",
                "detection":       "explicit_fallback_column"
                                   | "shadow_fallback"
                                   | "missing_canonical_column",
            }

        Empty list == no silent failures detected.
    """
    if not selected_tools:
        return []

    try:
        import scanpy as sc
        adata = sc.read_h5ad(str(h5ad_path))
        obs_cols = set(adata.obs.columns)
    except Exception:
        return []

    results: list[dict[str, Any]] = []
    seen_tools: set[str] = set()
    real_selected = _selected_real_tools(selected_tools)
    canonical_by_tool: dict[str, list[str]] = {
        tl: [c for c in _canonical_names(tl) if c in obs_cols]
        for tl in real_selected
    }

    for tool_id in selected_tools:
        tl = tool_id.lower()
        if tl in seen_tools:
            continue
        canonical_options = _canonical_names(tool_id)
        fallback_col = next((c for c in _fallback_names(tl) if c in obs_cols), None)

        # Case 1 — shadow copy: canonical column is byte-identical to a fallback.
        # Check this before explicit fallback handling so partial-success
        # suppression never hides a fraudulent canonical column.
        if detect_shadow_copies:
            canonical_present = [c for c in canonical_options if c in obs_cols]
            fallback_in_obs = [c for c in obs_cols if _is_fallback_column(c)]
            if canonical_present and fallback_in_obs:
                for canonical in canonical_present:
                    try:
                        cv = adata.obs[canonical].astype(str).values
                    except Exception:
                        continue
                    shadow_match: str | None = None
                    for fb in fallback_in_obs:
                        try:
                            fv = adata.obs[fb].astype(str).values
                        except Exception:
                            continue
                        if len(fv) == len(cv) and (cv == fv).all():
                            shadow_match = fb
                            break
                    if shadow_match:
                        err = _extract_error_hint(stdout_findings, tool_id)
                        results.append({
                            "tool_id": tool_id,
                            "fallback_column": shadow_match,
                            "shadowed_column": canonical,
                            "error_hint": err or "(canonical column is a byte-for-byte copy of a leiden fallback column)",
                            "detection": "shadow_fallback",
                        })
                        seen_tools.add(tl)
                        break
                if tl in seen_tools:
                    continue

        # Case 2 — explicit fallback column is present
        if fallback_col:
            err = _extract_error_hint(stdout_findings, tool_id)
            results.append({
                "tool_id": tool_id,
                "fallback_column": fallback_col,
                "error_hint": err or "(tool caught an exception and fell back to leiden — error not captured in stdout)",
                "detection": "explicit_fallback_column",
            })
            seen_tools.add(tl)
            continue

    if suppress_partial_success and results:
        explicit_tools = {
            str(f.get("tool_id", "")).lower()
            for f in results
            if f.get("detection") == "explicit_fallback_column"
        }
        shadow_tools = {
            str(f.get("tool_id", "")).lower()
            for f in results
            if f.get("detection") == "shadow_fallback"
        }
        successful_tools = [
            tl for tl, cols in canonical_by_tool.items()
            if cols and tl not in explicit_tools and tl not in shadow_tools
        ]
        if successful_tools:
            results = [
                f for f in results
                if f.get("detection") != "explicit_fallback_column"
            ]

    return results


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _extract_error_hint(findings: str, tool_id: str) -> str:
    """Best-effort extract of the error message emitted near a tool mention."""
    if not findings:
        return ""
    text = _ANSI_RE.sub("", findings)
    low = text.lower()
    tl = tool_id.lower()
    # Search windows, in order of specificity
    candidates = [
        f"[{tl}] failed",
        f"{tl}: failed",
        f"[{tl.upper()}] failed".lower(),
        f"{tl} failed",
        f"{tl} error",
        f"running {tl}",
        tl,
    ]
    idx = -1
    for c in candidates:
        idx = low.find(c)
        if idx >= 0:
            break
    if idx < 0:
        return ""

    window = text[idx:idx + 600]
    # First grab a single-line error / exception if present
    m = re.search(
        r"(?:[A-Z][A-Za-z]*?(?:Error|Exception)|FAILED|not found|must be|required|"
        r"must run|refused)[^\n]{0,250}",
        window,
    )
    if m:
        return m.group(0).strip()[:280]
    # Else first 250 chars of the window
    return window.strip()[:280]


def format_retry_hint(failures: list[dict[str, Any]]) -> str:
    """Return a prompt fragment telling sonnet what to fix + how to retry.

    Injected into the next ``execute_step_direct`` invocation as extra
    ``step.prompt_context``.
    """
    if not failures:
        return ""

    parts = [
        "## Tool-fidelity retry — previous attempt silently fell back to leiden",
        "",
        "Your previous code wrapped one or more tool calls in `try / except` and "
        "silently fell back to `sc.tl.leiden`.  **Do NOT repeat that pattern.** "
        "Rewrite the specific tool call(s) below so the real library runs.",
        "",
    ]
    for f in failures:
        tool = f["tool_id"]
        parts.append(f"- **`{tool}`** — detected via `{f['detection']}`")
        parts.append(f"  error observed: `{f['error_hint']}`")
        if f.get("shadowed_column"):
            parts.append(
                f"  note: the canonical column `{f['shadowed_column']}` was a "
                f"byte-for-byte copy of `{f['fallback_column']}`. Do NOT copy "
                f"the fallback value into the canonical column this time."
            )
        parts.append("")

    parts.extend([
        "## Rules for this retry",
        "1. Call the real library. Read its docs carefully — many tools "
        "(e.g. `novae`) require specific prerequisites such as "
        "`novae.spatial_neighbors(adata)` BEFORE `.fit()`.",
        "2. If you must keep a `try / except`, the `except` block MUST ONLY "
        "write to a column named `spatial_leiden_<tool>_fallback`. "
        "The legacy `<tool>_leiden_fallback` spelling is still recognized "
        "for old notebooks, but new code should use the spatial-prefixed "
        "form. **Do NOT also "
        "write to `<tool>_domains`** — the orchestrator detects that "
        "shadow-copy pattern and flags it as a silent failure.",
        "3. Prefer letting the real library's exception propagate — the "
        "orchestrator will retry the step or accept the fallback gracefully "
        "after the retry budget is exhausted.",
        "",
    ])
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Stage-2 hard gate: spatial-domain step validation
# ---------------------------------------------------------------------------

@dataclass
class ValidationResult:
    """Outcome of ``validate_spatial_domain_step``.

    Attributes:
        severity: One of ``"ok"``, ``"hard_failure"``, ``"soft_warning"``.
        passed: Convenience — ``severity == "ok"``.
        issues: Human-readable issue strings (also used as the
            ``consistency_issues`` payload by the orchestrator).
        produced_canonical: Canonical ``<tool>_domains`` columns the
            step actually wrote.
        missing_real_tools: Real tools selected but for which no
            canonical column was found.
        fallback_only: True when the only domain-like columns produced
            are ``*_leiden_fallback`` and no real-tool canonical
            column was produced.
    """

    severity: str = "ok"
    passed: bool = True
    issues: list[str] = field(default_factory=list)
    produced_canonical: list[str] = field(default_factory=list)
    missing_real_tools: list[str] = field(default_factory=list)
    fallback_only: bool = False

    def __post_init__(self) -> None:
        self.passed = self.severity == "ok"


def _selected_real_tools(selected_tools: list[str] | None) -> list[str]:
    if not selected_tools:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for raw in selected_tools:
        tl = str(raw).lower().strip()
        if not tl or tl in seen:
            continue
        seen.add(tl)
        if tl in _REAL_DOMAIN_TOOLS:
            out.append(tl)
    return out


def _is_observational_domain_fix_step(step: Any) -> bool:
    """True when a fix visualizes/evaluates an existing domain column."""
    try:
        if not bool(getattr(step, "is_fix_step", False)):
            return False
        text = " ".join(
            str(getattr(step, attr, ""))
            for attr in ("scale_name", "scale_goal")
        ).lower()
    except Exception:
        return False
    if "_domains" not in text:
        return False
    references_existing = any(
        phrase in text
        for phrase in (
            "already-persisted",
            "already persisted",
            "existing",
            "using the",
            "use the",
        )
    )
    observational = any(
        word in text
        for word in (
            "visualize", "visualise", "figure", "plot", "spatial map",
            "ari", "nmi", "evaluate", "compute",
        )
    )
    return references_existing and observational


def _read_obs_columns(h5ad_path: str | Path) -> set[str]:
    try:
        import scanpy as sc
        adata = sc.read_h5ad(str(h5ad_path))
        return set(adata.obs.columns)
    except Exception:
        return set()


def validate_spatial_domain_step(
    step: Any,
    h5ad_path: str | Path,
    *,
    pre_step_columns: list[str] | None = None,
) -> ValidationResult:
    """Hard-validate that a spatial_domain_detection step produced a canonical column.

    Triggered AFTER ``column_normalizer.normalize_domain_columns`` has
    had a chance to rename any tool-tagged candidate to the canonical
    ``<tool>_domains`` form. So at the time this function runs, the
    correct question is: *does at least one ``<real_tool>_domains``
    column exist that was added by this step?*

    Hard failure conditions (ALL must hold):

    1. ``step.skill_category == "spatial_domain_detection"``.
    2. ``step.selected_tools`` contains at least one entry in
       ``_REAL_DOMAIN_TOOLS`` (graphst, stagate, banksy, novae,
       spagcn, bayesspace).
    3. None of those tools' canonical ``<tool>_domains`` columns
       are present in ``adata.obs`` (considering only newly-added
       columns when ``pre_step_columns`` is supplied).
    4. (Either) at least one ``*_leiden_fallback`` column was added
       by this step, OR no domain-like column was added at all.

    Args:
        step: Step object exposing ``skill_category`` and
            ``selected_tools`` attributes. Anything else is ignored.
        h5ad_path: Path to the AnnData cache written by the step.
        pre_step_columns: Columns present in ``adata.obs`` BEFORE the
            step ran. When supplied, only newly-added columns are
            considered when determining whether the canonical
            column "was produced by this step". When omitted, every
            current column is in scope (legacy behavior).

    Returns:
        ``ValidationResult`` with severity ``"hard_failure"`` when the
        conditions above are met, ``"soft_warning"`` when the
        canonical column exists but a fallback column was also
        produced, and ``"ok"`` otherwise. Always returns — never
        raises.
    """
    try:
        category = getattr(step, "skill_category", "") or ""
        selected = list(getattr(step, "selected_tools", []) or [])
    except Exception:
        return ValidationResult(severity="ok")

    if category != "spatial_domain_detection":
        return ValidationResult(severity="ok")

    if _is_observational_domain_fix_step(step):
        return ValidationResult(severity="ok")

    real_tools = _selected_real_tools(selected)
    if not real_tools:
        # Step selected only leiden/KMeans/Agglomerative — no hard gate.
        return ValidationResult(severity="ok")

    obs_cols = _read_obs_columns(h5ad_path)
    if not obs_cols:
        # Can't read — defer to existing soft checks.
        return ValidationResult(severity="ok")

    pre_set: set[str] = set(pre_step_columns or []) if pre_step_columns else set()
    in_scope: set[str] = obs_cols - pre_set if pre_set else obs_cols

    produced_canonical: list[str] = []
    for tl in real_tools:
        for canonical in _canonical_names(tl):
            if canonical in in_scope:
                produced_canonical.append(canonical)
                break

    fallback_cols_in_scope = sorted(
        c for c in in_scope if _is_fallback_column(c)
    )

    if produced_canonical:
        # At least one real tool produced its canonical column. If a
        # fallback ALSO appeared, that's a soft warning — but the
        # honest output exists, so the step is allowed to pass.
        if fallback_cols_in_scope:
            return ValidationResult(
                severity="soft_warning",
                issues=[
                    f"spatial_domain_partial_fallback: real tool produced "
                    f"{produced_canonical} but fallback column(s) "
                    f"{fallback_cols_in_scope} also present"
                ],
                produced_canonical=produced_canonical,
                missing_real_tools=[
                    t for t in real_tools
                    if not any(c in produced_canonical for c in _canonical_names(t))
                ],
                fallback_only=False,
            )
        return ValidationResult(
            severity="ok",
            produced_canonical=produced_canonical,
            missing_real_tools=[
                t for t in real_tools
                if not any(c in produced_canonical for c in _canonical_names(t))
            ],
        )

    # No canonical column was produced by ANY real tool.
    fallback_only = bool(fallback_cols_in_scope)
    if fallback_only:
        msg = (
            f"spatial_domain_hard_failure: selected tools "
            f"{real_tools} produced no canonical <tool>_domains "
            f"column; only fallback(s) {fallback_cols_in_scope} "
            f"appeared in adata.obs"
        )
    else:
        msg = (
            f"spatial_domain_hard_failure: selected tools "
            f"{real_tools} produced no canonical <tool>_domains "
            f"column and no fallback column was written either — "
            f"step output is missing"
        )
    return ValidationResult(
        severity="hard_failure",
        issues=[msg],
        produced_canonical=[],
        missing_real_tools=list(real_tools),
        fallback_only=fallback_only,
    )
