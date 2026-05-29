"""Integration tests for the three-layer Repair Agent.

The LLM is mocked with a deterministic stub so tests run offline. Each
test exercises one path through the three layers (L1 generate → L2
AST whitelist → L3 reviewer):

- L1 approves + L2 approves + L3 approves → patch applied
- L1 returns ``patched_source: null`` → no patch attempted
- L1 returns a forbidden patch (drops GraphST import) → L2 rejects
- L1 returns a forbidden patch (changes ``n_clusters``) → L2 rejects
- L1 approved + L2 approved + L3 rejects → patch NOT applied
- L1 returns malformed JSON → graceful failure
- failing_cell_index out of range → graceful failure
- non-code cell → graceful failure
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import nbformat

from spatial_explorer.reproducibility.repair_agent import repair_notebook


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_nb(path: Path, cells: list[str]) -> None:
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_code_cell(c) for c in cells]
    with open(path, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)


def _read_nb(path: Path):
    return nbformat.read(str(path), as_version=4)


def _make_stub_llm(*, l1_response: dict, l3_response: dict | None = None):
    """Return a callable that mocks llm_call_json.

    The first invocation returns ``l1_response`` (patch generation).
    The second invocation (reviewer) returns ``l3_response`` if
    provided, else ``{"verdict": "approve", "reason": "ok"}``.
    """
    calls = {"n": 0}
    def _stub(messages, max_tokens=2000, temperature=0):  # noqa: ARG001
        calls["n"] += 1
        if calls["n"] == 1:
            return dict(l1_response)
        return dict(l3_response or {"verdict": "approve", "reason": "ok"})
    _stub.calls = calls  # type: ignore[attr-defined]
    return _stub


# ---------------------------------------------------------------------------
# Happy path: all three layers approve
# ---------------------------------------------------------------------------

def test_all_three_layers_approve_applies_patch(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    _write_nb(nb_path, ["adata = sc.read_h5ad('/old/path.h5ad')"])

    stub = _make_stub_llm(l1_response={
        "patched_source": "adata = sc.read_h5ad('/new/path.h5ad')",
        "rationale": "moved the data file",
        "category": "path_fix",
        "confidence": 0.95,
    })
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="FileNotFoundError",
        llm_call_json=stub,
    )
    assert out["applied"] is True
    assert out["category"] == "path_fix"

    nb_after = _read_nb(nb_path)
    assert "/new/path.h5ad" in nb_after.cells[0].source
    assert "/old/path.h5ad" not in nb_after.cells[0].source
    assert stub.calls["n"] == 2  # both L1 + L3 ran


# ---------------------------------------------------------------------------
# L1 declines
# ---------------------------------------------------------------------------

def test_l1_declines_no_patch_attempted(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    _write_nb(nb_path, ["x = 1 / 0"])
    stub = _make_stub_llm(l1_response={
        "patched_source": None,
        "rationale": "cannot fix a deliberate ZeroDivision",
        "category": "unrepairable",
        "confidence": 0.0,
    })
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="ZeroDivisionError",
        llm_call_json=stub,
    )
    assert out["applied"] is False
    assert "L1 declined" in out["reason"]
    # L3 should NOT have run.
    assert stub.calls["n"] == 1


# ---------------------------------------------------------------------------
# L2 rejects: forbidden algorithm substitution
# ---------------------------------------------------------------------------

def test_l2_rejects_real_tool_removal(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    original = (
        "from GraphST import GraphST\n"
        "model = GraphST.GraphST(adata, device='cuda')\n"
        "model.train()"
    )
    _write_nb(nb_path, [original])
    # L1 returns a forbidden patch (drops the real tool entirely).
    stub = _make_stub_llm(l1_response={
        "patched_source": (
            "from sklearn.cluster import KMeans\n"
            "adata.obs['graphst_domains'] = KMeans(n_clusters=7).fit_predict(adata.X)"
        ),
        "rationale": "Fall back to KMeans",
        "category": "device_fallback",   # mis-labeled — but L2 doesn't trust the label
        "confidence": 0.8,
    })
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="CUDA out of memory",
        llm_call_json=stub,
    )
    assert out["applied"] is False
    assert "L2" in out["reason"]
    # Notebook source must be UNCHANGED.
    nb_after = _read_nb(nb_path)
    assert nb_after.cells[0].source == original
    # L3 never invoked.
    assert stub.calls["n"] == 1


def test_l2_rejects_n_clusters_change(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    original = "KMeans(n_clusters=7).fit(X)"
    _write_nb(nb_path, [original])
    stub = _make_stub_llm(l1_response={
        "patched_source": "KMeans(n_clusters=5).fit(X)",
        "rationale": "Reduce n_clusters to fit memory",
        "category": "device_fallback",
        "confidence": 0.7,
    })
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="OOM",
        llm_call_json=stub,
    )
    assert out["applied"] is False
    assert "L2" in out["reason"]
    assert _read_nb(nb_path).cells[0].source == original


# ---------------------------------------------------------------------------
# L3 rejects (L2 passes but reviewer says no)
# ---------------------------------------------------------------------------

def test_l3_rejects_blocks_apply(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    original = "adata = sc.read_h5ad('/old/path.h5ad')"
    _write_nb(nb_path, [original])
    stub = _make_stub_llm(
        l1_response={
            "patched_source": "adata = sc.read_h5ad('/wildly/different/path.h5ad')",
            "rationale": "Just swap the path",
            "category": "path_fix",
            "confidence": 0.5,
        },
        l3_response={
            "verdict": "reject",
            "reason": "new path is suspicious — possibly different dataset",
        },
    )
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="FileNotFoundError",
        llm_call_json=stub,
    )
    assert out["applied"] is False
    assert "L3" in out["reason"]
    assert _read_nb(nb_path).cells[0].source == original
    # Both L1 + L3 ran.
    assert stub.calls["n"] == 2


# ---------------------------------------------------------------------------
# Defensive: malformed L1 output
# ---------------------------------------------------------------------------

def test_l1_returns_non_string_patched_source(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    _write_nb(nb_path, ["x = 1"])
    stub = _make_stub_llm(l1_response={
        "patched_source": 42,  # invalid type
        "rationale": "nope",
        "category": "path_fix",
        "confidence": 0.1,
    })
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="ValueError",
        llm_call_json=stub,
    )
    assert out["applied"] is False
    assert "non-string" in out["reason"]


def test_l1_call_raises(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    _write_nb(nb_path, ["x = 1"])
    def _boom(*_a, **_k):
        raise RuntimeError("api down")
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="ValueError",
        llm_call_json=_boom,
    )
    assert out["applied"] is False
    assert "L1 LLM call failed" in out["reason"]


# ---------------------------------------------------------------------------
# Defensive: indexing / cell-type
# ---------------------------------------------------------------------------

def test_failing_cell_index_out_of_range(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    _write_nb(nb_path, ["x = 1"])
    stub = _make_stub_llm(l1_response={"patched_source": "x=1"})
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=99,
        error="x",
        llm_call_json=stub,
    )
    assert out["applied"] is False
    assert "out of range" in out["reason"]


def test_non_code_cell_skipped(tmp_path: Path) -> None:
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_markdown_cell("# title"),
                nbformat.v4.new_code_cell("x = 1")]
    nb_path = tmp_path / "n.ipynb"
    with open(nb_path, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)
    stub = _make_stub_llm(l1_response={"patched_source": "x=1"})
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,    # the markdown cell
        error="x",
        llm_call_json=stub,
    )
    assert out["applied"] is False
    assert "code cell" in out["reason"]


# ---------------------------------------------------------------------------
# golden_meta_excerpt is passed through
# ---------------------------------------------------------------------------

def test_meta_excerpt_visible_to_l1(tmp_path: Path) -> None:
    nb_path = tmp_path / "n.ipynb"
    _write_nb(nb_path, ["adata = sc.read_h5ad('/x.h5ad')"])
    golden_dir = tmp_path / "golden"
    golden_dir.mkdir()
    meta = {
        "dataset": "dlpfc",
        "created_at": "2026-05-01T00:00:00+00:00",
        "golden_version": "1.0.0",
        "environment_snapshot": {"key_packages": {"GraphST": "1.1.0"}},
        "cli_args": {"max_steps": 4},
    }
    (golden_dir / "golden_meta.json").write_text(json.dumps(meta), encoding="utf-8")

    calls: list[list[dict]] = []
    def _capture(messages, max_tokens=2000, temperature=0):  # noqa: ARG001
        calls.append(messages)
        if len(calls) == 1:
            return {
                "patched_source": "adata = sc.read_h5ad('/x.h5ad')",
                "rationale": "noop",
                "category": "path_fix",
                "confidence": 0.5,
            }
        return {"verdict": "approve", "reason": "ok"}
    out = repair_notebook(
        notebook_path=nb_path,
        failing_cell_index=0,
        error="x",
        golden_dir=golden_dir,
        llm_call_json=_capture,
    )
    assert out["applied"] is True
    # The L1 call (first invocation) should have included the meta excerpt.
    l1_user_msg = next(m["content"] for m in calls[0] if m["role"] == "user")
    assert "GraphST" in l1_user_msg
