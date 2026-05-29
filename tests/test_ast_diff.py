"""Unit tests for the Repair-Agent Layer-2 AST whitelist validator.

Tests are grouped into ALLOWED patches (whitelist passes) and FORBIDDEN
patches (whitelist rejects). Every test exercises a single rule so a
regression points directly at the rule that broke.
"""
from __future__ import annotations

import pytest

from spatial_explorer.reproducibility.ast_diff import (
    DiffVerdict,
    FALLBACK_CLUSTERING_TOKENS,
    PROTECTED_KWARGS,
    REAL_TOOL_TOKENS,
    validate_diff,
)


def _approve(v: DiffVerdict) -> None:
    assert v.approved, f"expected approved, got violations: {v.violations}"


def _reject(v: DiffVerdict, *needles: str) -> None:
    assert not v.approved
    assert v.violations, "expected at least one violation"
    if needles:
        text = " | ".join(v.violations).lower()
        for n in needles:
            assert n.lower() in text, f"expected {n!r} in {text!r}"


# ---------------------------------------------------------------------------
# ALLOWED patches
# ---------------------------------------------------------------------------

def test_allowed_path_literal_fix() -> None:
    old = "adata = sc.read_h5ad('/data/wrong/path.h5ad')"
    new = "adata = sc.read_h5ad('/data/correct/path.h5ad')"
    _approve(validate_diff(old, new))


def test_allowed_env_var_addition() -> None:
    old = "import os\nx = sc.read_h5ad('a.h5ad')"
    new = ("import os\nos.environ['CUDA_VISIBLE_DEVICES'] = '0'\n"
           "x = sc.read_h5ad('a.h5ad')")
    _approve(validate_diff(old, new))


def test_allowed_device_fallback() -> None:
    old = "model = GraphST.GraphST(adata, device='cuda')"
    new = "model = GraphST.GraphST(adata, device='cpu')"
    _approve(validate_diff(old, new))


def test_allowed_deprecated_api_rename() -> None:
    old = "sc.pp.normalize_per_cell(adata)"
    new = "sc.pp.normalize_total(adata)"
    _approve(validate_diff(old, new))


def test_allowed_import_path_adjustment() -> None:
    """``from a.b_old import X`` → ``from a.b_new import X`` still keeps X."""
    old = "from GraphST.utils import preprocess\npreprocess(adata)"
    new = "from GraphST.helpers import preprocess\npreprocess(adata)"
    _approve(validate_diff(old, new))


def test_allowed_adding_leiden_for_clustering_step() -> None:
    """When the original cell did NOT use a real tool, adding leiden is fine."""
    old = "sc.pp.neighbors(adata)"
    new = "sc.pp.neighbors(adata)\nsc.tl.leiden(adata, resolution=0.5)"
    _approve(validate_diff(old, new))


def test_allowed_post_real_tool_leiden() -> None:
    """Real tool present in BOTH old and new + leiden added → still fine."""
    old = (
        "from GraphST import GraphST\n"
        "model = GraphST.GraphST(adata, device='cpu')\n"
        "model.train()"
    )
    new = (
        "from GraphST import GraphST\n"
        "model = GraphST.GraphST(adata, device='cpu')\n"
        "model.train()\n"
        "sc.tl.leiden(adata, resolution=0.5, key_added='graphst_domains')"
    )
    _approve(validate_diff(old, new))


# ---------------------------------------------------------------------------
# FORBIDDEN: real-tool import removal
# ---------------------------------------------------------------------------

def test_forbidden_drop_graphst_import() -> None:
    old = "from GraphST import GraphST\nmodel = GraphST.GraphST(adata)"
    new = "model = None  # silently dropped\n"
    _reject(validate_diff(old, new), "real-tool import")


def test_forbidden_drop_stagate_import() -> None:
    old = "import STAGATE_pyG as STAGATE\nSTAGATE.train_STAGATE(adata)"
    new = "pass  # noop"
    _reject(validate_diff(old, new))


def test_forbidden_drop_banksy_import() -> None:
    old = "from banksy import banksy_main\nbanksy_main.run(adata)"
    new = "adata.obs['banksy_domains'] = 0\n"
    _reject(validate_diff(old, new))


# ---------------------------------------------------------------------------
# FORBIDDEN: algorithm substitution
# ---------------------------------------------------------------------------

def test_forbidden_graphst_replaced_by_kmeans() -> None:
    old = (
        "from GraphST import GraphST\n"
        "model = GraphST.GraphST(adata, device='cpu')\n"
        "model.train()"
    )
    new = (
        "from sklearn.cluster import KMeans\n"
        "adata.obs['graphst_domains'] = KMeans(n_clusters=7).fit_predict(adata.X)"
    )
    _reject(validate_diff(old, new))


def test_forbidden_stagate_replaced_by_leiden() -> None:
    old = (
        "import STAGATE_pyG as STAGATE\n"
        "STAGATE.train_STAGATE(adata)"
    )
    new = (
        "sc.pp.neighbors(adata)\n"
        "sc.tl.leiden(adata, key_added='stagate_domains')"
    )
    _reject(validate_diff(old, new))


def test_forbidden_real_tool_call_replaced_by_agglomerative() -> None:
    old = (
        "from GraphST import GraphST\n"
        "GraphST.GraphST(adata).train()"
    )
    new = (
        "from sklearn.cluster import AgglomerativeClustering\n"
        "AgglomerativeClustering(n_clusters=7).fit(adata.X)"
    )
    _reject(validate_diff(old, new))


# ---------------------------------------------------------------------------
# FORBIDDEN: protected hyperparameter changes
# ---------------------------------------------------------------------------

def test_forbidden_n_clusters_change() -> None:
    old = "KMeans(n_clusters=7).fit(X)"
    new = "KMeans(n_clusters=5).fit(X)"
    _reject(validate_diff(old, new), "n_clusters")


def test_forbidden_n_top_genes_change() -> None:
    old = "sc.pp.highly_variable_genes(adata, n_top_genes=3000)"
    new = "sc.pp.highly_variable_genes(adata, n_top_genes=500)"
    _reject(validate_diff(old, new), "n_top_genes")


def test_forbidden_n_clusters_removal() -> None:
    """Silently dropping ``n_clusters=7`` is forbidden — defaults aren't safe."""
    old = "KMeans(n_clusters=7).fit(X)"
    new = "KMeans().fit(X)"
    _reject(validate_diff(old, new), "n_clusters")


def test_protected_kwargs_set_is_locked() -> None:
    """Stage 8 wiring depends on these names — guard against silent edits."""
    for required in ("n_clusters", "n_top_genes", "resolution"):
        assert required in PROTECTED_KWARGS


# ---------------------------------------------------------------------------
# FORBIDDEN: cell deletion / parse failures
# ---------------------------------------------------------------------------

def test_forbidden_empty_repair() -> None:
    _reject(validate_diff("x = 1", ""), "delete")


def test_forbidden_whitespace_only_repair() -> None:
    _reject(validate_diff("x = 1", "   \n   "), "delete")


def test_forbidden_syntax_error_in_new() -> None:
    _reject(validate_diff("x = 1", "def )))"), "valid python")


def test_handles_syntax_error_in_old_gracefully() -> None:
    """When the original cell didn't parse, validator still gates new source."""
    out = validate_diff("def )))", "x = 1")
    # No forbidden patterns in 'x = 1' → approved, but flag asymmetry in signals.
    _approve(out)
    assert out.signals.get("old_unparseable") is True


# ---------------------------------------------------------------------------
# Signals (non-rejecting observations exposed to the reviewer LLM)
# ---------------------------------------------------------------------------

def test_signals_record_added_imports() -> None:
    old = "x = 1"
    new = "import os\nx = 1"
    out = validate_diff(old, new)
    assert "os" in out.signals["added_imports"]


def test_signals_record_real_tools_preserved() -> None:
    old = "from GraphST import GraphST\nGraphST.GraphST(adata).train()"
    new = "from GraphST import GraphST\nGraphST.GraphST(adata, device='cpu').train()"
    out = validate_diff(old, new)
    _approve(out)
    assert "graphst" in out.signals["new_real_imports"]


# ---------------------------------------------------------------------------
# REAL_TOOL_TOKENS coverage guard
# ---------------------------------------------------------------------------

def test_real_tool_tokens_complete() -> None:
    """Pre-registration: any change to this set MUST be disclosed in Methods."""
    expected_min = {"graphst", "stagate", "banksy", "novae", "spagcn", "bayesspace"}
    assert expected_min <= REAL_TOOL_TOKENS


def test_fallback_clustering_tokens_complete() -> None:
    for required in ("kmeans", "agglomerativeclustering", "birch"):
        assert required in FALLBACK_CLUSTERING_TOKENS
