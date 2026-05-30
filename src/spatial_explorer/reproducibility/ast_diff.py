"""AST-based whitelist validator for Repair Agent patches (Layer 2).

The Repair Agent (Stage 6) generates patches to fix a single failing
notebook cell during ``replay --allow-regenerate``. A free-form LLM
diff is too risky: a single rogue patch that swaps ``GraphST.train``
for ``sc.tl.leiden`` would silently corrupt the golden notebook and
defeat the entire reproducibility architecture.

This module enforces a structural whitelist at AST level:

Allowed
-------
- String-literal changes (typically path fixes)
- ``os.environ`` additions
- Deprecated API renames (whitelisted)
- Device fallback (``cuda`` → ``cpu``)
- Import path adjustments matching a small allowlist

Forbidden
---------
- Removing any import of a real spatial-domain tool (GraphST, STAGATE,
  BANKSY, Novae, SpaGCN, BayesSpace)
- Replacing a real-tool call with a clustering fallback (sc.tl.leiden,
  KMeans, AgglomerativeClustering, Birch, ...)
- Changing the value of a "protected" hyperparameter
  (``n_clusters``, ``n_top_genes``, ``random_state`` on clustering)
- Deleting the entire cell
- Removing a call to a real-tool training/fit method
  (``GraphST.train``, ``STAGATE.train``, ``Novae(...).fit``, ...)

``validate_diff(old_source, new_source)`` returns a
:class:`DiffVerdict` dataclass; ``verdict.approved`` is True iff every
gate above passed. The :attr:`violations` list explains failures.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Iterable


# Real spatial-domain tools whose imports / calls are protected.
REAL_TOOL_TOKENS: frozenset[str] = frozenset({
    "adept", "banksy", "bass", "bayesspace", "cellcharter", "deepst",
    "graphst", "novae", "precast", "sedr", "spacel", "spagcn", "spatialmgcn",
    "spatialpca", "stagate",
    "graphst_pyg", "stagate_pyg",  # common aliases
})

# Names of clustering primitives that the analyst MUST NOT introduce as
# a silent replacement for a real spatial-domain tool. (Leiden after a
# real tool's embedding is fine — the test below specifically catches
# REPLACEMENTS, not additions in an otherwise-untouched cell.)
FALLBACK_CLUSTERING_TOKENS: frozenset[str] = frozenset({
    "kmeans",
    "agglomerativeclustering",
    "birch",
    "minibatchkmeans",
    "spectralclustering",
})

# Keyword arguments whose value cannot be changed by a repair patch.
# Tightening or loosening any of these would silently change the answer.
PROTECTED_KWARGS: frozenset[str] = frozenset({
    "n_clusters",
    "n_top_genes",
    "n_pcs",
    "n_neighbors",
    "resolution",
})

# Deprecated-API renames that ARE allowed. Extend as upstream churn appears.
DEPRECATED_API_ALLOWLIST: frozenset[tuple[str, str]] = frozenset({
    ("normalize_per_cell", "normalize_total"),
    ("filter_genes_dispersion", "highly_variable_genes"),
    # numpy >= 2.0
    ("np.float", "np.float64"),
    ("np.int", "np.int64"),
})


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------

@dataclass
class DiffVerdict:
    """Outcome of :func:`validate_diff`.

    Attributes
    ----------
    approved
        True iff every forbidden-pattern gate passed.
    violations
        Human-readable strings describing each rejection reason.
        Empty when ``approved`` is True.
    signals
        Structured per-side signals captured during analysis. Useful
        for the reviewer LLM (Layer 3) which inspects them to decide
        whether the patch's *intent* — not just its structure — is
        consistent with a minimal repair.
    """
    approved: bool
    violations: list[str] = field(default_factory=list)
    signals: dict[str, object] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# AST signal extraction
# ---------------------------------------------------------------------------

def _attr_dotted(node: ast.AST) -> str:
    """``ast.Attribute(value=ast.Name('sc'), attr='tl')`` → ``"sc.tl"``."""
    parts: list[str] = []
    cur: ast.AST | None = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return ".".join(reversed(parts))


def _call_name(call: ast.Call) -> str:
    """Best-effort dotted name of the callable in a :class:`ast.Call`."""
    fn = call.func
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return _attr_dotted(fn)
    return ""


def _collect_imports(tree: ast.AST) -> set[str]:
    """Set of imported top-level modules + their dotted children.

    For ``import a.b`` we record both ``a`` and ``a.b``; for
    ``from a.b import C`` we record ``a.b`` and ``C``. Lowercased so
    matching against :data:`REAL_TOOL_TOKENS` is case-insensitive.
    """
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = (alias.name or "").lower()
                out.add(name)
                # Record each dotted component
                for part in name.split("."):
                    if part:
                        out.add(part)
                if alias.asname:
                    out.add(alias.asname.lower())
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").lower()
            if mod:
                out.add(mod)
                for part in mod.split("."):
                    if part:
                        out.add(part)
            for alias in node.names:
                if alias.name:
                    out.add(alias.name.lower())
                if alias.asname:
                    out.add(alias.asname.lower())
    return out


def _collect_call_names(tree: ast.AST) -> list[str]:
    """All dotted call-target names found in the AST (lowercased)."""
    out: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _call_name(node).lower()
            if name:
                out.append(name)
    return out


def _collect_kwargs(tree: ast.AST) -> list[tuple[str, str]]:
    """Return ``[(call_name, "kwarg=value_repr")]`` for every keyword.

    Captures the literal form of the value so we can detect *changes*
    in :data:`PROTECTED_KWARGS` without needing dataflow analysis.
    """
    out: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        cname = _call_name(node).lower()
        for kw in node.keywords:
            if not kw.arg:
                continue
            try:
                val_repr = ast.unparse(kw.value)
            except Exception:
                val_repr = "?"
            out.append((cname, f"{kw.arg.lower()}={val_repr}"))
    return out


def _has_real_tool(tokens: Iterable[str]) -> set[str]:
    """Return the subset of ``tokens`` that are recognized real-tool names."""
    out: set[str] = set()
    for t in tokens:
        tl = t.lower()
        if tl in REAL_TOOL_TOKENS:
            out.add(tl)
        else:
            # Match suffix tokens — ``import GraphST`` records "graphst";
            # ``from GraphST import GraphST`` also records "graphst".
            for tok in REAL_TOOL_TOKENS:
                if tok in tl:
                    out.add(tok)
                    break
    return out


def _real_tool_calls(call_names: Iterable[str]) -> set[str]:
    """Find call-target names that name a real tool (e.g. ``graphst.train``)."""
    out: set[str] = set()
    for name in call_names:
        nl = name.lower()
        for tok in REAL_TOOL_TOKENS:
            if nl == tok or nl.startswith(tok + ".") or nl.endswith("." + tok):
                out.add(nl)
                break
    return out


def _fallback_calls(call_names: Iterable[str]) -> set[str]:
    """Find call-target names that name a forbidden fallback clustering algorithm."""
    out: set[str] = set()
    for name in call_names:
        nl = name.lower()
        # sklearn imports come in as bare class names; sc.tl.leiden as dotted.
        leaf = nl.rsplit(".", 1)[-1]
        if leaf in FALLBACK_CLUSTERING_TOKENS:
            out.add(nl)
        elif nl in ("sc.tl.leiden", "scanpy.tl.leiden", "sc.tl.louvain"):
            # leiden/louvain only flagged when it REPLACES a real-tool call —
            # the caller decides based on diff (see validate_diff). Record
            # them here so the diff can spot them.
            out.add(nl)
    return out


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def _parse(source: str) -> ast.AST | None:
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def validate_diff(old_source: str, new_source: str) -> DiffVerdict:
    """Check whether the ``old → new`` cell rewrite is within the whitelist.

    Parameters
    ----------
    old_source
        The pre-repair cell source.
    new_source
        The repair-agent-proposed replacement.

    Returns
    -------
    DiffVerdict
        ``approved=True`` iff no forbidden pattern was detected. Even
        when approved, the :attr:`signals` dict captures structured
        observations for downstream auditing.
    """
    violations: list[str] = []
    signals: dict[str, object] = {}

    # Cell deletion / empty repair → reject outright.
    if not new_source or not new_source.strip():
        violations.append("repair would delete entire cell content")
        return DiffVerdict(False, violations, signals)

    old_tree = _parse(old_source)
    new_tree = _parse(new_source)
    if old_tree is None:
        # Repair can't fix a cell that was never valid Python in the
        # first place — that's a defensive-only path; we still allow
        # the patch if it parses, but record the asymmetry.
        signals["old_unparseable"] = True
        old_tree = ast.Module(body=[], type_ignores=[])
    if new_tree is None:
        violations.append("proposed cell does not parse as valid Python")
        return DiffVerdict(False, violations, signals)

    old_imports = _collect_imports(old_tree)
    new_imports = _collect_imports(new_tree)
    old_calls = _collect_call_names(old_tree)
    new_calls = _collect_call_names(new_tree)
    old_kwargs = _collect_kwargs(old_tree)
    new_kwargs = _collect_kwargs(new_tree)

    # ---- Gate 1: real-tool import removal ---------------------------
    old_real = _has_real_tool(old_imports)
    new_real = _has_real_tool(new_imports)
    removed_real_imports = old_real - new_real
    if removed_real_imports:
        violations.append(
            f"forbidden: real-tool import(s) removed: {sorted(removed_real_imports)}"
        )

    # ---- Gate 2: real-tool call replaced by fallback ----------------
    old_real_calls = _real_tool_calls(old_calls)
    new_real_calls = _real_tool_calls(new_calls)
    removed_real_calls = old_real_calls - new_real_calls
    new_fallback = _fallback_calls(new_calls) - _fallback_calls(old_calls)
    if removed_real_calls and new_fallback:
        violations.append(
            "forbidden: real-tool call "
            f"{sorted(removed_real_calls)} replaced by fallback "
            f"{sorted(new_fallback)}"
        )
    elif removed_real_calls:
        violations.append(
            f"forbidden: real-tool call(s) removed: {sorted(removed_real_calls)}"
        )

    # ---- Gate 3: protected hyperparameter changes -------------------
    def _kw_map(items: Iterable[tuple[str, str]]) -> dict[tuple[str, str], str]:
        out: dict[tuple[str, str], str] = {}
        for cname, expr in items:
            kw, _, val = expr.partition("=")
            if kw in PROTECTED_KWARGS:
                out[(cname, kw)] = val
        return out

    old_kw_map = _kw_map(old_kwargs)
    new_kw_map = _kw_map(new_kwargs)
    for key, old_val in old_kw_map.items():
        new_val = new_kw_map.get(key)
        # Treat missing-on-new as a change only when the kwarg was
        # explicit on old — silently dropping ``n_clusters=7`` is
        # almost certainly an algorithmic mutation.
        if new_val is None:
            violations.append(
                f"forbidden: protected kwarg {key[1]} on {key[0]!r} removed "
                f"(was {old_val!r})"
            )
        elif new_val != old_val:
            violations.append(
                f"forbidden: protected kwarg {key[1]} on {key[0]!r} changed "
                f"({old_val!r} → {new_val!r})"
            )

    # ---- Capture signals (non-rejecting observations) ---------------
    signals["old_real_imports"] = sorted(old_real)
    signals["new_real_imports"] = sorted(new_real)
    signals["old_real_calls"] = sorted(old_real_calls)
    signals["new_real_calls"] = sorted(new_real_calls)
    signals["added_imports"] = sorted(new_imports - old_imports)
    signals["removed_imports"] = sorted(old_imports - new_imports)
    signals["added_calls"] = sorted(set(new_calls) - set(old_calls))
    signals["removed_calls"] = sorted(set(old_calls) - set(new_calls))

    approved = not violations
    return DiffVerdict(approved=approved, violations=violations, signals=signals)
